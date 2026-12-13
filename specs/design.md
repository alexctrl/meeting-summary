# Design

## Architecture

```
            start.bat / start.sh
                    │
                launch.py  (stdlib only: venv, pip, npm build, .env, open browser)
                    │ spawns
                    ▼
   backend/server.py ── uvicorn ── FastAPI app (127.0.0.1:8765)
        │                 ├── /api/*            REST API (contracts.md)
        │                 └── /*                built React app (frontend/dist)
        │
        ├── jobs.Worker (1 thread, FIFO queue)
        │       extract audio (ffmpeg) → playback copy (ffmpeg) →
        │       transcribe (faster-whisper) → summarise (Gemini)
        │
        └── lifecycle.Watchdog (1 thread)
                one SSE connection per open page; none for 5 s ⇒ server.should_exit

   data/meetings/<id>/   one folder per meeting (contracts.md → "Files on disk")
```

In production mode there is **one process and one port**: FastAPI serves the API
and the static frontend. `launch.py --dev` additionally runs the Vite dev server
(hot reload) which proxies `/api` to the backend.

## Backend modules (`backend/app/`)

| Module | Responsibility |
|---|---|
| `config.py` | Reads `.env` / environment into a `Settings` object. Paths. |
| `storage.py` | Meeting folders, `meta.json` read/write (atomic, locked), listing, delete. |
| `media.py` | ffmpeg discovery (PATH, then `imageio-ffmpeg`), audio extraction, playback copy. Kills child processes on shutdown. |
| `transcribe.py` | Lazy-loads one cached `WhisperModel`; device auto-select (CUDA → CPU int8 fallback); streams segments, reports progress; writes json/txt/srt. |
| `summarize.py` | Builds the prompt, calls Gemini with a JSON response schema, validates citations, model fallback & retry; writes json/md. |
| `jobs.py` | Single worker thread + queue. Pipeline with resumable steps. Marks interrupted jobs at startup. |
| `lifecycle.py` | Open-page (SSE connection) tracking and auto-shutdown watchdog. |
| `main.py` | FastAPI app factory and routes; static file serving with SPA fallback. |
| `../server.py` | Entry point: builds the app, runs uvicorn, wires the watchdog to `server.should_exit`. |

## Processing pipeline (resumable)

```
queued → processing{extracting_audio → preparing_video → transcribing → summarizing} → done
                                                                  └─ any exception → error
```

Each step is skipped if its output file already exists, so **Retry** resumes
from the failed step. Summary failure does **not** fail the meeting: the meeting
is `done` with `summary_status = error`, because the transcript is still useful.

## Citation model

- Whisper segments get `id = 0..n-1` in time order; the id is the join key.
- The prompt shows the transcript as lines `[<id> | <hh:mm:ss>] <text>`.
- Gemini returns structured JSON (response schema) where each item has
  `segment_ids: int[]`. The backend drops unknown IDs, de-duplicates and sorts.
- The UI resolves an id → segment → `start` seconds for timestamps and seeking.

## Frontend (`frontend/src/`)

| File | Responsibility |
|---|---|
| `api.ts` | Typed fetch wrappers; upload via XHR for progress. |
| `types.ts` | Mirrors `contracts.md`. |
| `session.ts` | Session SSE connection (FR-12) + close-while-busy confirmation. |
| `App.tsx` | Routing between Library and Meeting view (hash `#/m/<id>`). |
| `components/Library.tsx` | Upload drop zone, meeting list, rename/delete/retry. |
| `components/MeetingView.tsx` | Split layout, resizable divider, tabs, polling while processing. |
| `components/VideoPanel.tsx` | `<video>` element; exposes seek via ref. |
| `components/TranscriptView.tsx` | Segments, active highlight, follow, search, flash target. |
| `components/SummaryView.tsx` | Summary sections, citation chips, regenerate. |
| `util.ts` | Time formatting, binary search for the active segment. |

State lives in `MeetingView`: `currentTime` (from `timeupdate`), `activeTab`,
`focusSegmentId` (set by citation clicks; TranscriptView scrolls & flashes it).

## Lifecycle: "close the page ⇒ stop the backend"

- Each page load generates a `clientId` and opens one Server-Sent-Events
  connection: `GET /api/session/stream?client_id=…` (server pings every 10 s).
- Closing the page closes the connection; the server sees the disconnect at once.
- Once at least one page has ever connected, the watchdog shuts down when there
  have been **zero open connections for `SHUTDOWN_GRACE`** (5 s). A reload
  closes the old connection and opens a new one well within the grace period.
- Crashed/killed browser ⇒ the OS closes the TCP socket ⇒ same path.
- Why not timer heartbeats: browsers throttle timers in background tabs (down to
  once a minute), which would kill the backend while a tab is merely hidden.
- On shutdown: running ffmpeg children are killed; the worker thread is a daemon.
  Interrupted meetings are flagged on next start (FR-08 AC3).
- `MS_NO_AUTO_SHUTDOWN=1` disables the watchdog (useful when developing the API).

## Launcher (`launch.py`)

1. Check Python ≥ 3.10, Node/npm, ffmpeg (warn if missing — `imageio-ffmpeg` is the fallback).
2. Create `backend/.venv` if missing; `pip install -r backend/requirements.txt`
   when the requirements file hash changed (stamp file in the venv).
3. `npm install` when `package-lock.json`/`package.json` changed; `npm run build`
   when any file under `frontend/src` (or config) is newer than `frontend/dist`.
4. Create `.env` from `.env.example`; offer to paste the Gemini key.
5. Pick a free port (preferring 8765), spawn the backend with the venv Python,
   wait for `/api/health`, open the browser, then wait for the backend to exit.
6. Ctrl+C ⇒ terminate the backend.
