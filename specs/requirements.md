# Requirements

IDs are stable. `FR` = functional, `NFR` = non-functional.
Acceptance criteria (AC) use *WHEN … THE SYSTEM SHALL …*.

## Ingest

### FR-01 Video input
The user can add a meeting recording (video file) to the app.
- AC1: WHEN the user picks or drops a video file THE SYSTEM SHALL upload it with a visible progress bar and create a new meeting in the library.
- AC2: THE SYSTEM SHALL accept any container/codec ffmpeg can read (mp4, mkv, mov, webm, avi, …). Audio-only files (mp3, wav, m4a) are also accepted.
- AC3: WHEN the file is not natively playable in the browser (anything other than mp4/webm/m4v/mov/mp3/wav/m4a/ogg) THE SYSTEM SHALL create an MP4 playback copy (remux, falling back to transcode).

### FR-02 Audio extraction
- AC1: WHEN a meeting is processed THE SYSTEM SHALL extract its audio track to a separate file `audio.wav` (16 kHz, mono, PCM 16-bit) in the meeting folder.
- AC2: WHEN the video has no audio track THE SYSTEM SHALL mark the meeting as failed with a clear error.

## Transcription

### FR-03 Timestamped transcription
- AC1: THE SYSTEM SHALL transcribe `audio.wav` locally with faster-whisper, auto-detecting the spoken language (overridable in config).
- AC2: THE SYSTEM SHALL save `transcript.json` containing segments with a stable integer `id`, `start`/`end` in seconds, `text`, and word-level timestamps.
- AC3: THE SYSTEM SHALL also save `transcript.txt` (one line per segment, `[HH:MM:SS.mmm --> HH:MM:SS.mmm] text`) and `transcript.srt`.
- AC4: WHILE transcribing THE SYSTEM SHALL report progress as a fraction of audio duration processed.

## Summary

### FR-04 AI summary with citations
- AC1: WHEN transcription finishes and a Gemini API key is configured THE SYSTEM SHALL generate a summary with Google Gemini (free tier).
- AC2: The summary SHALL contain: title, TL;DR, key points, decisions, action items (task/owner/due), open questions and chapters.
- AC3: Every summary item SHALL cite one or more transcript segment IDs; chapters SHALL cite a start and end segment. Citations to non-existent IDs SHALL be dropped.
- AC4: The summary SHALL be written in the transcript's language.
- AC5: THE SYSTEM SHALL save `summary.json` (structured) and `summary.md` (human readable, citations rendered as `[#id hh:mm:ss]`).
- AC6: WHEN no API key is configured THE SYSTEM SHALL finish the transcript, set the summary state to `skipped`, and tell the user how to enable it.
- AC7: THE USER SHALL be able to (re)generate the summary for any transcribed meeting.
- AC8: WHEN the configured Gemini model is not available THE SYSTEM SHALL fall back to the newest available "flash" model; WHEN rate limited it SHALL retry with backoff.

## User interface

### FR-05 Split layout
- AC1: The meeting view SHALL be split in two: video player on the **left**, text panel on the **right**. The divider is draggable.
- AC2: The text panel SHALL have two tabs: **Transcript** and **Summary**.

### FR-06 Transcript ↔ video linking
- AC1: WHEN the user clicks a transcript segment THE SYSTEM SHALL seek the video to the segment's start and play.
- AC2: WHILE the video plays THE SYSTEM SHALL highlight the current segment and (if "follow" is on) keep it scrolled into view.
- AC3: The transcript tab SHALL have a text search that highlights matches and shows the match count.

### FR-07 Summary ↔ transcript linking
- AC1: Each summary item SHALL show its citations as clickable chips labelled with the timestamp.
- AC2: WHEN the user clicks a citation THE SYSTEM SHALL switch to the Transcript tab, scroll to and flash-highlight the cited segment, and seek the video to it (paused).
- AC3: Clicking a chapter SHALL seek the video to the chapter start.

### FR-08 Meeting library
- AC1: THE SYSTEM SHALL keep every processed meeting on disk and list them (title, date, duration, status) on the home screen.
- AC2: The user SHALL be able to open, rename and delete meetings, and retry failed ones (resuming from the failed step).
- AC3: WHEN the app is restarted THE SYSTEM SHALL mark meetings that were mid-processing as failed ("interrupted") so they can be retried.

### FR-09 Processing feedback
- AC1: WHILE a meeting is processing THE SYSTEM SHALL show the current stage (extracting audio, preparing video, transcribing, summarising) and progress.
- AC2: Multiple uploads SHALL be queued and processed one at a time.

### FR-10 Downloads
- AC1: The user SHALL be able to download `audio.wav`, `transcript.txt`, `transcript.srt`, `transcript.json`, `summary.md` and `summary.json`.

## Lifecycle

### FR-11 Single launcher
- AC1: ONE command (`start.bat` on Windows, `start.sh` elsewhere, both wrapping `python launch.py`) SHALL install missing dependencies, build the frontend if needed, start the backend, and open the browser.
- AC2: WHEN the Gemini key is missing and the console is interactive THE SYSTEM SHALL offer to paste it and save it to `.env`.

### FR-12 Close page ⇒ stop backend
- AC1: WHEN the last open app page is closed THE SYSTEM SHALL shut the backend down within ~10 s.
- AC2: A page reload SHALL NOT shut the backend down.
- AC3: WHEN a meeting is processing and the user tries to close the page THE SYSTEM SHALL ask for confirmation (closing cancels processing).

## Non-functional

- **NFR-01 Free:** no paid service is required. Gemini is optional.
- **NFR-02 Privacy:** media files never leave the machine; only transcript text is sent to Gemini. Server binds to `127.0.0.1` only.
- **NFR-03 Hardware:** works on CPU-only machines (int8 quantisation); uses an NVIDIA GPU automatically when CUDA is available.
- **NFR-04 Long meetings:** a 2-hour recording must process without exhausting memory (streamed upload, streamed transcription).
- **NFR-05 Portability:** Windows first; macOS/Linux supported by the same code.
- **NFR-06 Seekable playback:** video is served with HTTP Range support.
