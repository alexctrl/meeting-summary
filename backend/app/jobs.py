"""Single worker thread running the resumable pipeline (FR-02..04, FR-08, FR-09)."""
from __future__ import annotations

import logging
import queue
import threading
import time

from . import media, storage, summarize, transcribe
from .config import settings

log = logging.getLogger("meeting_summary.jobs")

_queue: "queue.Queue[tuple[str, str]]" = queue.Queue()
_started = False
_current: str | None = None


def current() -> str | None:
    return _current


def enqueue_process(meeting_id: str) -> dict:
    meta = storage.update_meeting(meeting_id, status="queued", stage=None, progress=0.0, error=None)
    _queue.put(("process", meeting_id))
    return meta


def enqueue_summary(meeting_id: str) -> dict:
    meta = storage.update_meeting(meeting_id, summary_status="pending", summary_error=None)
    _queue.put(("summarize", meeting_id))
    return meta


def recover_interrupted() -> None:
    """FR-08 AC3: meetings left mid-processing by a previous run become retryable errors."""
    for m in storage.list_meetings():
        changes = {}
        if m["status"] in ("queued", "processing"):
            changes.update(status="error", stage=None, error="Interrupted: the app was closed during processing. Click Retry.")
        if m["summary_status"] in ("pending", "running"):
            changes.update(summary_status="error", summary_error="Interrupted: the app was closed. Regenerate the summary.")
        if changes:
            storage.update_meeting(m["id"], **changes)


def _process(meeting_id: str) -> None:
    folder = storage.meeting_dir(meeting_id)
    meta = storage.get_meeting(meeting_id)
    source = folder / meta["source_file"]
    upd = lambda **kw: storage.update_meeting(meeting_id, **kw)  # noqa: E731

    upd(status="processing", error=None)

    # 1. audio extraction (FR-02)
    audio = folder / "audio.wav"
    if not audio.exists():
        upd(stage="extracting_audio", progress=0.0)
        media.extract_audio(source, audio)

    # 2. browser-playable copy (FR-01 AC3)
    if media.needs_playback_copy(source):
        playback = folder / "playback.mp4"
        if not playback.exists():
            upd(stage="preparing_video", progress=0.0)
            media.make_playback_copy(source, playback)
        upd(playback_file=playback.name)
    else:
        upd(playback_file=source.name)

    # 3. transcription (FR-03)
    tpath = folder / "transcript.json"
    if tpath.exists():
        transcript = storage.read_json(tpath)
    else:
        upd(stage="transcribing", progress=0.0)
        last = [0.0]

        def on_progress(p: float) -> None:
            if p - last[0] >= 0.01 or p >= 1.0:
                last[0] = p
                upd(progress=round(p, 3))

        transcript = transcribe.transcribe(audio, on_progress)
        transcribe.save(transcript, folder)
    upd(duration=transcript["duration"], language=transcript["language"])

    # 4. summary (FR-04) — failure here does not fail the meeting
    if not (folder / "summary.json").exists():
        if settings.gemini_api_key:
            upd(stage="summarizing", progress=0.0)
            _summarize(meeting_id, transcript)
        else:
            upd(summary_status="skipped",
                summary_error="No GEMINI_API_KEY configured. Add a free key to .env and restart, then click Generate summary.")

    upd(status="done", stage=None, progress=1.0)


def _summarize(meeting_id: str, transcript: dict | None = None) -> None:
    folder = storage.meeting_dir(meeting_id)
    if transcript is None:
        transcript = storage.read_json(folder / "transcript.json")
    storage.update_meeting(meeting_id, summary_status="running", summary_error=None)
    try:
        summary = summarize.summarize(transcript)
        summarize.save(summary, transcript, folder)
        storage.update_meeting(meeting_id, summary_status="done")
    except Exception as exc:
        log.exception("Summary failed for %s", meeting_id)
        storage.update_meeting(meeting_id, summary_status="error", summary_error=str(exc)[:1000])


def _loop() -> None:
    global _current
    while True:
        kind, meeting_id = _queue.get()
        _current = meeting_id
        try:
            if kind == "process":
                _process(meeting_id)
            else:
                _summarize(meeting_id)
        except storage.NotFound:
            pass  # deleted while queued
        except Exception as exc:
            log.exception("Processing failed for %s", meeting_id)
            try:
                storage.update_meeting(meeting_id, status="error", stage=None, error=str(exc)[:1000])
            except storage.NotFound:
                pass
        finally:
            _current = None
            _queue.task_done()
            time.sleep(0.05)


def start() -> None:
    global _started
    if _started:
        return
    _started = True
    recover_interrupted()
    threading.Thread(target=_loop, name="worker", daemon=True).start()
