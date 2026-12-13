import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import type { Segment } from "../types";
import { fmtTime } from "../util";
import type { Focus } from "./MeetingView";

function highlight(text: string, q: string): ReactNode {
  if (!q) return text;
  const parts: ReactNode[] = [];
  const lower = text.toLowerCase();
  let i = 0;
  let k = 0;
  for (let j = lower.indexOf(q, i); j !== -1; j = lower.indexOf(q, i)) {
    parts.push(text.slice(i, j), <mark key={k++}>{text.slice(j, j + q.length)}</mark>);
    i = j + q.length;
  }
  parts.push(text.slice(i));
  return parts;
}

const Row = memo(function Row({
  seg,
  active,
  flash,
  current,
  query,
  onSeek,
}: {
  seg: Segment;
  active: boolean;
  flash: boolean;
  current: boolean;
  query: string;
  onSeek: (t: number, play: boolean) => void;
}) {
  return (
    <div
      id={`seg-${seg.id}`}
      className={`seg${active ? " active" : ""}${flash ? " flash" : ""}${current ? " current-match" : ""}`}
      onClick={() => onSeek(seg.start, true)}
      title="Play from here"
    >
      <span className="seg-time">{fmtTime(seg.start)}</span>
      <span className="seg-text">{highlight(seg.text, query)}</span>
      <span className="seg-id">#{seg.id}</span>
    </div>
  );
});

export default function TranscriptView({
  segments,
  activeIdx,
  focus,
  onSeek,
}: {
  segments: Segment[];
  activeIdx: number;
  focus: Focus | null;
  onSeek: (t: number, play: boolean) => void;
}) {
  const [query, setQuery] = useState("");
  const [follow, setFollow] = useState(true);
  const [flashId, setFlashId] = useState<number | null>(null);
  const [matchPos, setMatchPos] = useState(0);
  const listRef = useRef<HTMLDivElement>(null);

  const q = query.trim().toLowerCase();
  const matches = useMemo(
    () => (q ? segments.filter((s) => s.text.toLowerCase().includes(q)).map((s) => s.id) : []),
    [segments, q],
  );

  const scrollTo = (id: number, smooth = true) =>
    document.getElementById(`seg-${id}`)?.scrollIntoView({ block: "center", behavior: smooth ? "smooth" : "auto" });

  // FR-06 AC2: follow playback
  useEffect(() => {
    if (follow && activeIdx >= 0) scrollTo(segments[activeIdx].id);
  }, [activeIdx, follow, segments]);

  // FR-07 AC2: citation focus → scroll + flash
  useEffect(() => {
    if (!focus) return;
    setFollow(false);
    setFlashId(focus.id);
    requestAnimationFrame(() => scrollTo(focus.id));
    const t = setTimeout(() => setFlashId(null), 2200);
    return () => clearTimeout(t);
  }, [focus]);

  useEffect(() => {
    setMatchPos(0);
    if (matches.length) scrollTo(matches[0]);
  }, [matches]);

  function step(dir: 1 | -1) {
    if (!matches.length) return;
    const next = (matchPos + dir + matches.length) % matches.length;
    setMatchPos(next);
    setFollow(false);
    scrollTo(matches[next]);
  }

  const currentMatch = matches.length ? matches[matchPos] : -1;

  return (
    <div className="transcript">
      <div className="toolbar">
        <input
          type="search"
          placeholder="Search transcript…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && step(e.shiftKey ? -1 : 1)}
        />
        {q && (
          <>
            <span className="muted">
              {matches.length ? `${matchPos + 1}/${matches.length}` : "0 matches"}
            </span>
            <button onClick={() => step(-1)} disabled={!matches.length} title="Previous (Shift+Enter)">
              ↑
            </button>
            <button onClick={() => step(1)} disabled={!matches.length} title="Next (Enter)">
              ↓
            </button>
          </>
        )}
        <span className="spacer" />
        <label className="follow" title="Keep the spoken line in view while the video plays">
          <input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> Follow video
        </label>
      </div>
      <div className="seg-list" ref={listRef} onWheel={() => follow && setFollow(false)}>
        {segments.length === 0 && <div className="empty">No speech was detected.</div>}
        {segments.map((s, i) => (
          <Row
            key={s.id}
            seg={s}
            active={i === activeIdx}
            flash={s.id === flashId}
            current={s.id === currentMatch}
            query={q}
            onSeek={onSeek}
          />
        ))}
      </div>
    </div>
  );
}
