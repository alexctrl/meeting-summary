# Architecture Decision Records

Format: **Context → Decision → Consequences**. Append new ADRs; never rewrite
accepted ones — supersede them.

## ADR-001 Local faster-whisper for transcription
- **Context:** Need free, accurate, timestamped speech-to-text in any language. Options: local Whisper (openai-whisper, faster-whisper, whisper.cpp), cloud free tiers (Groq).
- **Decision:** `faster-whisper` (CTranslate2) with `large-v3-turbo` by default, `word_timestamps=True`, VAD filter on.
- **Consequences:** Fully offline and unlimited. Up to 4× faster than openai-whisper and int8 on CPU keeps memory low. First run downloads the model (~1.6 GB). On CPU-only machines a 1-hour meeting can take tens of minutes; users can pick `small`/`medium` in `.env` for speed.

## ADR-002 Google Gemini free tier for summaries
- **Context:** Need a free, popular LLM with enough context for multi-hour transcripts and reliable JSON output.
- **Decision:** Gemini Flash via the `google-genai` SDK with `response_schema` (structured output). Model configurable; automatic fallback to the newest available flash model.
- **Consequences:** ~1M-token context means no chunking. Transcript text leaves the machine (documented in privacy NFR). Free-tier rate limits handled with retry/backoff. Requires a free API key; without it the app still transcribes.

## ADR-003 Segment IDs as the citation key
- **Context:** Summary must link to transcript, transcript to video.
- **Decision:** The LLM cites integer segment IDs (shown to it as `[id | time]`), never raw timestamps.
- **Consequences:** IDs are trivially validated; timestamps come from Whisper (ground truth), not from the LLM (which may hallucinate times).

## ADR-004 One process, one port in production
- **Context:** "Single launcher that runs both" and "closing the page ends the backend".
- **Decision:** FastAPI serves the built React app as static files; Vite dev server only in `--dev` mode.
- **Consequences:** No CORS, one thing to start and stop. Requires `npm run build` (launcher does it automatically when sources change).

## ADR-005 One SSE connection per page for auto-shutdown
- **Context:** Browsers give no reliable "tab closed" event (`beforeunload`/`pagehide` also fire on reload). Timer heartbeats were considered and rejected: Chrome throttles timers in hidden tabs down to once per minute, so a backgrounded tab would look "closed".
- **Decision:** Each page holds a Server-Sent-Events connection (`/api/session/stream`). The server counts open connections and exits after 5 s with none (only after at least one page has connected).
- **Consequences:** Closing is detected immediately, reloads survive the grace period, hidden tabs keep the backend alive, browser crashes close the socket too. No extra dependency (plain `StreamingResponse`). Uses one of the browser's ~6 per-host connections per tab. Closing the page during processing cancels it — the UI warns, and interrupted meetings can be retried.

## ADR-006 Raw-body streaming upload
- **Context:** Meeting videos can be several GB.
- **Decision:** `POST /api/meetings` takes the raw file as the request body and streams it to disk in chunks (no multipart).
- **Consequences:** Constant memory, single disk write, upload progress via XHR. Filename passed as query parameter.

## ADR-007 Feed Whisper a NumPy array instead of a file path
- **Context:** faster-whisper 1.2.1 decodes files with PyAV using an argument (`metadata_errors`) that PyAV 16+ removed, so passing a path crashes with current PyAV.
- **Decision:** ffmpeg already produces `audio.wav` as 16 kHz mono s16le; read it with the stdlib `wave` module into a float32 NumPy array and pass that to `transcribe()`.
- **Consequences:** No dependency on PyAV's API. Memory ≈ 230 MB per hour of audio (same as faster-whisper's own decoding).

## ADR-008 Resilient model download
- **Context:** Hugging Face rate-limits the anonymous *tree/listing* API (HTTP 429) that `snapshot_download` needs, while direct file downloads (`/resolve/`) keep working. Even with a cached model, every start hit the network first.
- **Decision:** Load from the local cache first (`local_files_only`); else try the normal snapshot download; on failure download the known model files one by one with `hf_hub_download`.
- **Consequences:** Offline starts once the model is cached; first-run download survives API rate limiting.
