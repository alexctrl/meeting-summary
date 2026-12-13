import type { Meeting, Segment, Settings, Summary, SummaryItem } from "../types";
import { fmtTime } from "../util";

interface Props {
  meeting: Meeting;
  summary: Summary | null;
  segments: Segment[];
  settings: Settings | null;
  onCite: (segmentId: number) => void;
  onSeek: (t: number, play: boolean) => void;
  onRegenerate: () => void;
}

function Cites({ ids, segments, onCite }: { ids: number[]; segments: Segment[]; onCite: (id: number) => void }) {
  return (
    <span className="cites">
      {ids.map((id) =>
        segments[id] ? (
          <button
            key={id}
            className="cite"
            onClick={() => onCite(id)}
            title={`#${id}: “${segments[id].text}” — click to show in transcript`}
          >
            {fmtTime(segments[id].start)}
          </button>
        ) : null,
      )}
    </span>
  );
}

function Section({
  title,
  items,
  segments,
  onCite,
}: {
  title: string;
  items: SummaryItem[];
  segments: Segment[];
  onCite: (id: number) => void;
}) {
  if (!items.length) return null;
  return (
    <section className="sum-section">
      <h3>{title}</h3>
      <ul>
        {items.map((it, i) => (
          <li key={i}>
            {it.text} <Cites ids={it.segment_ids} segments={segments} onCite={onCite} />
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function SummaryView({ meeting, summary, segments, settings, onCite, onSeek, onRegenerate }: Props) {
  const st = meeting.summary_status;
  const hasTranscript = meeting.files.includes("transcript.json");
  const canGenerate = hasTranscript && settings?.gemini_configured && st !== "pending" && st !== "running";

  if (st === "pending" || st === "running") {
    return (
      <div className="empty">
        <span className="spinner big" />
        <p>Generating the summary with Gemini…</p>
      </div>
    );
  }

  if (!summary) {
    return (
      <div className="empty">
        {st === "error" && (
          <p className="error-text">
            <b>Summary failed:</b> {meeting.summary_error}
          </p>
        )}
        {(st === "skipped" || settings?.gemini_configured === false) && (
          <div className="howto">
            <p>
              <b>Summaries need a free Google Gemini API key.</b>
            </p>
            <ol>
              <li>
                Get one at{" "}
                <a href="https://aistudio.google.com/apikey" target="_blank" rel="noreferrer">
                  aistudio.google.com/apikey
                </a>
              </li>
              <li>
                Put it in the <code>.env</code> file next to <code>launch.py</code>: <code>GEMINI_API_KEY=…</code>
              </li>
              <li>Close this page (the app stops) and start it again, then click “Generate summary”.</li>
            </ol>
          </div>
        )}
        {st === "none" && !hasTranscript && <p>The summary is generated after the transcript is ready.</p>}
        {hasTranscript && (
          <button className="primary" disabled={!canGenerate} onClick={onRegenerate}>
            Generate summary
          </button>
        )}
      </div>
    );
  }

  const seg = (id: number) => segments[id];

  return (
    <div className="summary">
      <h2 className="sum-title">{summary.title}</h2>
      <p className="tldr">{summary.tldr}</p>

      <Section title="Key points" items={summary.key_points} segments={segments} onCite={onCite} />
      <Section title="Decisions" items={summary.decisions} segments={segments} onCite={onCite} />

      {summary.action_items.length > 0 && (
        <section className="sum-section">
          <h3>Action items</h3>
          <ul className="actions">
            {summary.action_items.map((a, i) => (
              <li key={i}>
                <span>☐ {a.task}</span>
                {a.owner && <span className="tag">👤 {a.owner}</span>}
                {a.due && <span className="tag">📅 {a.due}</span>}
                <Cites ids={a.segment_ids} segments={segments} onCite={onCite} />
              </li>
            ))}
          </ul>
        </section>
      )}

      <Section title="Open questions" items={summary.open_questions} segments={segments} onCite={onCite} />

      {summary.chapters.length > 0 && (
        <section className="sum-section">
          <h3>Chapters</h3>
          <ol className="chapters">
            {summary.chapters.map((c, i) => (
              <li key={i}>
                <button
                  className="chapter-time"
                  onClick={() => seg(c.start_segment_id) && onSeek(seg(c.start_segment_id).start, true)}
                  title="Play this chapter"
                >
                  {fmtTime(seg(c.start_segment_id)?.start)}–{fmtTime(seg(c.end_segment_id)?.end)}
                </button>
                <div>
                  <b>{c.title}</b>
                  <div className="muted">{c.summary}</div>
                </div>
                <Cites ids={[c.start_segment_id]} segments={segments} onCite={onCite} />
              </li>
            ))}
          </ol>
        </section>
      )}

      <footer className="sum-footer">
        <span className="muted">
          Generated by {summary.model} · {new Date(summary.created_at).toLocaleString()} · click a time chip to see the
          quoted transcript line
        </span>
        <button disabled={!canGenerate} onClick={onRegenerate}>
          Regenerate
        </button>
      </footer>
    </div>
  );
}
