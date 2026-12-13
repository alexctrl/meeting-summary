import type { Segment } from "./types";

export function fmtTime(seconds: number | null | undefined): string {
  if (seconds == null || !isFinite(seconds)) return "--:--";
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(sec).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
}

export function fmtDuration(seconds: number | null): string {
  if (!seconds) return "";
  const m = Math.round(seconds / 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${Math.max(m, 1)} min`;
}

/** Index of the segment being spoken at time t (last segment with start <= t), or -1. */
export function activeSegmentIndex(segments: Segment[], t: number): number {
  let lo = 0;
  let hi = segments.length - 1;
  let ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (segments[mid].start <= t) {
      ans = mid;
      lo = mid + 1;
    } else hi = mid - 1;
  }
  // Between segments (silence) keep the previous one only if we're still inside it or close to it.
  if (ans >= 0 && t > segments[ans].end + 1.5) return -1;
  return ans;
}

export const STAGE_LABEL: Record<string, string> = {
  extracting_audio: "Extracting audio",
  preparing_video: "Preparing video for playback",
  transcribing: "Transcribing",
  summarizing: "Summarising with Gemini",
};
