import { useCallback, useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import { api } from "../api";
import type { Meeting, Settings, Summary, Transcript } from "../types";
import { activeSegmentIndex, fmtDuration, STAGE_LABEL } from "../util";
import SummaryView from "./SummaryView";
import TranscriptView from "./TranscriptView";

type Tab = "transcript" | "summary";

export interface Focus {
  id: number;
  nonce: number;
}

const FILE_LABELS: Record<string, string> = {
  "audio.wav": "Audio (WAV)",
  "transcript.txt": "Transcript (TXT)",
  "transcript.srt": "Subtitles (SRT)",
  "transcript.json": "Transcript + metadata (JSON)",
  "summary.md": "Summary (Markdown)",
  "summary.json": "Summary (JSON)",
};

export default function MeetingView({
  meeting,
  settings,
  refresh,
}: {
  meeting: Meeting;
  settings: Settings | null;
  refresh: () => Promise<void>;
}) {
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [tab, setTab] = useState<Tab>("transcript");
  const [activeIdx, setActiveIdx] = useState(-1);
  const [focus, setFocus] = useState<Focus | null>(null);
  const [split, setSplit] = useState(() => Number(localStorage.getItem("ms.split")) || 55);
  const videoRef = useRef<HTMLVideoElement>(null);
  const splitRef = useRef<HTMLDivElement>(null);

  const hasTranscript = meeting.files.includes("transcript.json");
  const summaryDone = meeting.summary_status === "done";

  useEffect(() => {
    if (hasTranscript) api.transcript(meeting.id).then(setTranscript).catch(() => {});
  }, [meeting.id, hasTranscript]);

  useEffect(() => {
    if (summaryDone) api.summary(meeting.id).then(setSummary).catch(() => {});
  }, [meeting.id, summaryDone]);

  const segments = transcript?.segments ?? [];

  const onTimeUpdate = useCallback(() => {
    const v = videoRef.current;
    if (v) setActiveIdx(activeSegmentIndex(segments, v.currentTime));
  }, [segments]);

  const seek = useCallback((t: number, play: boolean) => {
    const v = videoRef.current;
    if (!v) return;
    v.currentTime = t;
    if (play) v.play().catch(() => {});
    else v.pause();
  }, []);

  /** FR-07 AC2: citation → transcript tab, scroll + flash, seek (paused). */
  const cite = useCallback(
    (id: number) => {
      setTab("transcript");
      setFocus((f) => ({ id, nonce: (f?.nonce ?? 0) + 1 }));
      const seg = segments[id];
      if (seg) seek(seg.start, false);
    },
    [segments, seek],
  );

  function startDrag(e: ReactPointerEvent) {
    e.preventDefault();
    const el = splitRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const move = (ev: PointerEvent) => {
      const pct = Math.min(80, Math.max(20, ((ev.clientX - rect.left) / rect.width) * 100));
      setSplit(pct);
      localStorage.setItem("ms.split", String(pct));
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      document.body.classList.remove("resizing");
    };
    document.body.classList.add("resizing");
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  }

  async function act(fn: () => Promise<unknown>) {
    try {
      await fn();
    } catch (e) {
      alert((e as Error).message);
    }
    await refresh();
  }

  const processing = meeting.status === "queued" || meeting.status === "processing";

  return (
    <div className="meeting">
      <div className="meeting-header">
        <a href="#/" className="back" title="Back to library">
          ←
        </a>
        <h1
          className="meeting-h1"
          title="Click to rename"
          onClick={() => {
            const t = prompt("Rename meeting", meeting.title);
            if (t && t.trim()) act(() => api.rename(meeting.id, t));
          }}
        >
          {meeting.title}
        </h1>
        <span className="muted">
          {fmtDuration(meeting.duration)}
          {meeting.language ? ` · ${meeting.language.toUpperCase()}` : ""}
        </span>
        <span className="spacer" />
        {meeting.files.length > 0 && (
          <details className="downloads">
            <summary>Downloads ▾</summary>
            <div className="downloads-menu">
              {meeting.files.map((f) => (
                <a key={f} href={api.fileUrl(meeting.id, f)} download>
                  {FILE_LABELS[f] ?? f}
                </a>
              ))}
            </div>
          </details>
        )}
      </div>

      {processing && (
        <div className="banner info">
          <b>{meeting.status === "queued" ? "Queued…" : (STAGE_LABEL[meeting.stage ?? ""] ?? "Processing") + "…"}</b>
          {meeting.stage === "transcribing" && (
            <>
              <div className="progress wide">
                <div style={{ width: `${meeting.progress * 100}%` }} />
              </div>
              <span>{Math.round(meeting.progress * 100)}%</span>
            </>
          )}
          <span className="muted">Keep this page open — closing it stops processing.</span>
        </div>
      )}
      {meeting.status === "error" && (
        <div className="banner error">
          <b>Processing failed:</b> {meeting.error}
          <button onClick={() => act(() => api.retry(meeting.id))}>Retry</button>
        </div>
      )}

      <div className="split" ref={splitRef}>
        <section className="pane video-pane" style={{ width: `${split}%` }}>
          {meeting.playback_file ? (
            <video
              ref={videoRef}
              className="video"
              src={api.mediaUrl(meeting.id)}
              controls
              preload="metadata"
              onTimeUpdate={onTimeUpdate}
              onSeeked={onTimeUpdate}
            />
          ) : (
            <div className="video-placeholder">{processing ? "Preparing video…" : "No video available"}</div>
          )}
          {activeIdx >= 0 && segments[activeIdx] && <div className="caption">{segments[activeIdx].text}</div>}
        </section>

        <div className="divider" onPointerDown={startDrag} title="Drag to resize" />

        <section className="pane text-pane">
          <div className="tabs" role="tablist">
            <button role="tab" className={tab === "transcript" ? "active" : ""} onClick={() => setTab("transcript")}>
              Transcript {segments.length ? <span className="count">{segments.length}</span> : null}
            </button>
            <button role="tab" className={tab === "summary" ? "active" : ""} onClick={() => setTab("summary")}>
              Summary
              {(meeting.summary_status === "pending" || meeting.summary_status === "running") && (
                <span className="spinner" />
              )}
            </button>
          </div>
          <div className="tab-body" hidden={tab !== "transcript"}>
            {transcript ? (
              <TranscriptView segments={segments} activeIdx={activeIdx} focus={focus} onSeek={seek} />
            ) : (
              <div className="empty">
                {hasTranscript
                  ? "Loading transcript…"
                  : processing
                    ? "The transcript will appear here when ready."
                    : "No transcript."}
              </div>
            )}
          </div>
          <div className="tab-body" hidden={tab !== "summary"}>
            <SummaryView
              meeting={meeting}
              summary={summaryDone ? summary : null}
              segments={segments}
              settings={settings}
              onCite={cite}
              onSeek={seek}
              onRegenerate={() => act(() => api.summarize(meeting.id))}
            />
          </div>
        </section>
      </div>
    </div>
  );
}
