# Tasks

Legend: `[x]` done · `[ ]` todo · `[~]` in progress. Each task cites requirement IDs.

## Milestone 1 — MVP (v0.1)

### Specs & repo
- [x] Specs: product, requirements, design, contracts, decisions, tasks
- [x] Agent guide (`AGENTS.md`, `CLAUDE.md`), README, `.env.example`, `.gitignore`
- [x] GitHub repository `meeting-summary`

### Backend
- [x] Config & settings from `.env` — contracts/Configuration
- [x] Storage: meeting folders, atomic `meta.json`, list/rename/delete — FR-08
- [x] Streaming upload endpoint — FR-01 AC1, NFR-04
- [x] ffmpeg audio extraction — FR-02
- [x] Playback copy for non-browser formats — FR-01 AC3
- [x] faster-whisper transcription with progress, json/txt/srt — FR-03
- [x] Gemini summary with structured output, citation validation, fallback & retry, json/md — FR-04
- [x] Worker queue, resumable pipeline, interrupted-job recovery — FR-08 AC2–3, FR-09
- [x] Range-capable media endpoint, downloads — NFR-06, FR-10
- [x] Session SSE endpoint and shutdown watchdog — FR-12

### Frontend
- [x] Library: drop zone with upload progress, list, rename/delete/retry — FR-01, FR-08
- [x] Meeting view: resizable split, video left, tabs right — FR-05
- [x] Transcript: click-to-seek, active highlight, follow, search — FR-06
- [x] Summary: sections, citation chips → transcript + seek, chapters, regenerate — FR-07, FR-04 AC7
- [x] Processing stage/progress display — FR-09
- [x] Downloads menu — FR-10
- [x] Session SSE connection, close-while-processing warning — FR-12

### Launcher
- [x] `launch.py` + `start.bat` / `start.sh` — FR-11
- [x] Smoke test end-to-end on a sample video (TTS-generated meeting, mkv + mp4): upload → audio → playback copy → transcript → UI linking, retry after interruption, close-page shutdown via launcher
- [ ] Live Gemini summary test with a real API key (the SDK builds the request; it has only been sent with an invalid key, so the live response is untested)

## Backlog (not committed)
- [ ] Speaker diarisation (e.g. pyannote) — out of scope v0.1
- [ ] Settings screen in the UI (edit `.env` values)
- [ ] Export summary to DOCX/PDF
- [ ] Automated tests: backend unit tests for `summarize.validate_citations`, `transcribe` formatters, lifecycle watchdog
- [ ] Cancel button for a running job
- [ ] Ollama provider as offline summary alternative
