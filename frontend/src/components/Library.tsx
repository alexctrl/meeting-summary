import { useRef, useState } from "react";
import { api, uploadMeeting } from "../api";
import type { Meeting } from "../types";
import { fmtDuration, STAGE_LABEL } from "../util";

interface Upload {
  key: string;
  name: string;
  progress: number;
  error?: string;
}

export function StatusBadge({ m }: { m: Meeting }) {
  if (m.status === "error") return <span className="badge error" title={m.error ?? ""}>Failed</span>;
  if (m.status === "queued") return <span className="badge">Queued</span>;
  if (m.status === "processing")
    return (
      <span className="badge busy">
        {STAGE_LABEL[m.stage ?? ""] ?? "Processing"}
        {m.stage === "transcribing" ? ` ${Math.round(m.progress * 100)}%` : "…"}
      </span>
    );
  if (m.summary_status === "pending" || m.summary_status === "running")
    return <span className="badge busy">Summarising…</span>;
  if (m.summary_status === "done") return <span className="badge ok">Transcript + summary</span>;
  return <span className="badge ok">Transcript</span>;
}

export default function Library({ meetings, refresh }: { meetings: Meeting[] | null; refresh: () => Promise<void> }) {
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  async function handleFiles(files: FileList | File[]) {
    const list = Array.from(files);
    if (!list.length) return;
    let lastId: string | null = null;
    for (const file of list) {
      const key = crypto.randomUUID();
      setUploads((u) => [...u, { key, name: file.name, progress: 0 }]);
      const update = (patch: Partial<Upload>) =>
        setUploads((u) => u.map((x) => (x.key === key ? { ...x, ...patch } : x)));
      try {
        const m = await uploadMeeting(file, (p) => update({ progress: p }));
        update({ progress: 1 });
        lastId = m.id;
      } catch (e) {
        update({ error: (e as Error).message });
      }
    }
    await refresh();
    setUploads((u) => u.filter((x) => x.error));
    if (list.length === 1 && lastId) window.location.hash = `#/m/${lastId}`;
  }

  async function act(fn: () => Promise<unknown>) {
    try {
      await fn();
    } catch (e) {
      alert((e as Error).message);
    }
    await refresh();
  }

  return (
    <div className="library">
      <div
        className={`dropzone ${dragging ? "dragging" : ""}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
      >
        <div className="dropzone-icon">🎬</div>
        <div>
          <b>Drop a meeting recording here</b> or click to choose a file
        </div>
        <div className="muted">Video or audio — mp4, mkv, mov, webm, avi, mp3, wav, m4a…</div>
        <input
          ref={inputRef}
          type="file"
          accept="video/*,audio/*,.mkv"
          multiple
          hidden
          onChange={(e) => {
            if (e.target.files) handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {uploads.map((u) => (
        <div key={u.key} className="upload-row">
          <span className="upload-name">{u.name}</span>
          {u.error ? (
            <span className="error-text">{u.error}</span>
          ) : (
            <div className="progress">
              <div style={{ width: `${u.progress * 100}%` }} />
            </div>
          )}
          <span className="muted">{u.error ? "" : `Uploading ${Math.round(u.progress * 100)}%`}</span>
        </div>
      ))}

      <h2>Meetings</h2>
      {meetings === null ? (
        <div className="muted">Loading…</div>
      ) : meetings.length === 0 ? (
        <div className="muted">No meetings yet — add a recording above.</div>
      ) : (
        <ul className="meeting-list">
          {meetings.map((m) => (
            <li key={m.id} className="meeting-row">
              <a className="meeting-main" href={`#/m/${m.id}`}>
                <span className="meeting-title">{m.title}</span>
                <span className="muted">
                  {new Date(m.created_at).toLocaleString()}
                  {m.duration ? ` · ${fmtDuration(m.duration)}` : ""}
                  {m.language ? ` · ${m.language.toUpperCase()}` : ""}
                </span>
              </a>
              <StatusBadge m={m} />
              <div className="row-actions">
                {m.status === "error" && (
                  <button onClick={() => act(() => api.retry(m.id))} title={m.error ?? ""}>
                    Retry
                  </button>
                )}
                <button
                  onClick={() => {
                    const t = prompt("Rename meeting", m.title);
                    if (t && t.trim()) act(() => api.rename(m.id, t));
                  }}
                >
                  Rename
                </button>
                <button
                  className="danger"
                  onClick={() => confirm(`Delete "${m.title}" and all its files?`) && act(() => api.remove(m.id))}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
