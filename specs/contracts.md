# Contracts

Normative shapes. `frontend/src/types.ts` and the backend must match this file.

## Files on disk

```
data/meetings/<meeting_id>/
  meta.json          Meeting (below) — the meeting's state
  source.<ext>       the uploaded file, untouched
  playback.mp4       only when source is not browser-playable (FR-01 AC3)
  audio.wav          16 kHz mono PCM s16le (FR-02)
  transcript.json    Transcript (below)
  transcript.txt     "[HH:MM:SS.mmm --> HH:MM:SS.mmm] text" per line
  transcript.srt     SubRip
  summary.json       Summary (below)
  summary.md         Markdown rendering with "[#id hh:mm:ss]" citations
```

`meeting_id` format: `YYYYMMDD-HHMMSS-xxxxxx` (local time + 6 hex chars).

## JSON schemas (TypeScript notation)

```ts
type MeetingStatus  = "queued" | "processing" | "done" | "error";
type MeetingStage   = "extracting_audio" | "preparing_video" | "transcribing" | "summarizing" | null;
type SummaryStatus  = "none" | "pending" | "running" | "done" | "skipped" | "error";

interface Meeting {            // meta.json, GET /api/meetings/{id}
  id: string;
  title: string;
  original_filename: string;
  source_file: string;         // "source.mp4"
  playback_file: string | null;// file the <video> plays; null until ready
  created_at: string;          // ISO-8601
  status: MeetingStatus;
  stage: MeetingStage;
  progress: number;            // 0..1 within the current stage
  error: string | null;
  duration: number | null;     // seconds
  language: string | null;     // ISO-639-1 detected by Whisper
  summary_status: SummaryStatus;
  summary_error: string | null;
  files: string[];             // downloadable files present (FR-10)
}

interface Word { start: number; end: number; word: string; probability: number }

interface Segment {
  id: number;                  // 0..n-1, time order — the citation key
  start: number;               // seconds
  end: number;
  text: string;
  words: Word[];
}

interface Transcript {         // transcript.json
  language: string;
  language_probability: number;
  duration: number;
  model: string;               // e.g. "large-v3-turbo"
  created_at: string;
  segments: Segment[];
}

interface SummaryItem { text: string; segment_ids: number[] }
interface ActionItem  { task: string; owner: string; due: string; segment_ids: number[] } // "" = unknown
interface Chapter     { title: string; summary: string; start_segment_id: number; end_segment_id: number }

interface Summary {            // summary.json
  model: string;               // Gemini model actually used
  language: string;
  created_at: string;
  title: string;
  tldr: string;
  key_points: SummaryItem[];
  decisions: SummaryItem[];
  action_items: ActionItem[];
  open_questions: SummaryItem[];
  chapters: Chapter[];
}

interface Settings {           // GET /api/settings
  gemini_configured: boolean;
  gemini_model: string;
  whisper_model: string;
  whisper_device: string;      // configured value: "auto" | "cpu" | "cuda"
  language: string | null;     // forced language or null = auto
}
```

## HTTP API (all JSON unless noted; base `http://127.0.0.1:<port>`)

| Method & path | Body / query | Response |
|---|---|---|
| `GET /api/health` | – | `{ "ok": true }` |
| `GET /api/settings` | – | `Settings` |
| `GET /api/meetings` | – | `Meeting[]` newest first |
| `POST /api/meetings?filename=<name>&title=<opt>` | raw file bytes (`application/octet-stream`) | `Meeting` (201). Queued for processing. |
| `GET /api/meetings/{id}` | – | `Meeting` |
| `PATCH /api/meetings/{id}` | `{ "title": string }` | `Meeting` |
| `DELETE /api/meetings/{id}` | – | 204. 409 if currently processing. |
| `POST /api/meetings/{id}/retry` | – | `Meeting` (re-queued, resumes from failed step) |
| `POST /api/meetings/{id}/summarize` | – | `Meeting` (summary re-queued). 400 if no transcript or no API key. |
| `GET /api/meetings/{id}/transcript` | – | `Transcript` (404 until ready) |
| `GET /api/meetings/{id}/summary` | – | `Summary` (404 until ready) |
| `GET /api/meetings/{id}/media` | `Range` header supported | video/audio bytes of `playback_file` |
| `GET /api/meetings/{id}/files/{name}` | name ∈ downloadable files | file as attachment |
| `GET /api/session/stream?client_id=<uuid>` | – | `text/event-stream`, held open while the page is open (FR-12). Sends `event: hello` then a `: ping` comment every 10 s. |

Errors: `{ "detail": string }` with an appropriate 4xx/5xx status.

## Configuration (`.env` at repo root)

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | empty | Free key from https://aistudio.google.com/apikey. Empty ⇒ summary skipped. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Preferred model; falls back to newest available flash. |
| `WHISPER_MODEL` | `large-v3-turbo` | Any faster-whisper model name (`small`, `medium`, `large-v3`, …). |
| `WHISPER_DEVICE` | `auto` | `auto` / `cpu` / `cuda`. |
| `WHISPER_COMPUTE_TYPE` | `auto` | `auto` ⇒ `float16` on CUDA, `int8` on CPU. |
| `WHISPER_LANGUAGE` | empty | Force a language code (e.g. `pt`); empty ⇒ auto-detect. |
| `PORT` | `8765` | Preferred port (next free one is used if taken). |
| `MS_DATA_DIR` | `./data` | Where meetings are stored. |
| `MS_NO_AUTO_SHUTDOWN` | `0` | `1` disables close-page ⇒ shutdown. |
