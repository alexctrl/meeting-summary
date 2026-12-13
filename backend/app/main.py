"""FastAPI app: REST API (specs/contracts.md) + static frontend (ADR-004)."""
from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.requests import ClientDisconnect

from . import jobs, storage
from .config import FRONTEND_DIST, settings
from .lifecycle import Watchdog


class TitleBody(BaseModel):
    title: str


def _meeting_or_404(meeting_id: str) -> dict:
    try:
        return storage.get_meeting(meeting_id)
    except storage.NotFound:
        raise HTTPException(404, "Meeting not found")


def create_app(watchdog: Watchdog | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        jobs.start()
        yield

    app = FastAPI(title="Meeting Summary", version="0.1.0", lifespan=lifespan)
    app.state.watchdog = watchdog

    # ---- meta -------------------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        return {"ok": True}

    @app.get("/api/settings")
    def get_settings():
        return {
            "gemini_configured": bool(settings.gemini_api_key),
            "gemini_model": settings.gemini_model,
            "whisper_model": settings.whisper_model,
            "whisper_device": settings.whisper_device,
            "language": settings.whisper_language,
        }

    # ---- meetings ---------------------------------------------------------------------------
    @app.get("/api/meetings")
    def list_meetings():
        return storage.list_meetings()

    @app.post("/api/meetings", status_code=201)
    async def upload(request: Request, filename: str, title: str | None = None):
        meta, dest = storage.create_meeting(Path(filename).name or "video", title)
        try:
            with open(dest, "wb") as f:
                async for chunk in request.stream():
                    f.write(chunk)
        except (ClientDisconnect, OSError) as exc:
            storage.delete_meeting(meta["id"])
            raise HTTPException(400, f"Upload failed: {exc}")
        if dest.stat().st_size == 0:
            storage.delete_meeting(meta["id"])
            raise HTTPException(400, "Empty file")
        return jobs.enqueue_process(meta["id"])

    @app.get("/api/meetings/{meeting_id}")
    def get_meeting(meeting_id: str):
        return _meeting_or_404(meeting_id)

    @app.patch("/api/meetings/{meeting_id}")
    def rename(meeting_id: str, body: TitleBody):
        _meeting_or_404(meeting_id)
        title = body.title.strip()[:200]
        if not title:
            raise HTTPException(400, "Title cannot be empty")
        return storage.update_meeting(meeting_id, title=title)

    @app.delete("/api/meetings/{meeting_id}", status_code=204)
    def delete(meeting_id: str):
        _meeting_or_404(meeting_id)
        if jobs.current() == meeting_id:
            raise HTTPException(409, "This meeting is being processed; wait for it to finish.")
        storage.delete_meeting(meeting_id)
        return Response(status_code=204)

    @app.post("/api/meetings/{meeting_id}/retry")
    def retry(meeting_id: str):
        meta = _meeting_or_404(meeting_id)
        if meta["status"] in ("queued", "processing"):
            raise HTTPException(409, "Already queued or processing")
        return jobs.enqueue_process(meeting_id)

    @app.post("/api/meetings/{meeting_id}/summarize")
    def resummarize(meeting_id: str):
        meta = _meeting_or_404(meeting_id)
        if not settings.gemini_api_key:
            raise HTTPException(400, "No GEMINI_API_KEY configured. Add it to .env and restart the app.")
        if "transcript.json" not in meta["files"]:
            raise HTTPException(400, "Transcript is not ready yet")
        if meta["summary_status"] in ("pending", "running"):
            raise HTTPException(409, "Summary already in progress")
        return jobs.enqueue_summary(meeting_id)

    def _file(meeting_id: str, name: str) -> Path:
        _meeting_or_404(meeting_id)
        path = storage.meeting_dir(meeting_id) / name
        if not path.exists():
            raise HTTPException(404, f"{name} is not available yet")
        return path

    @app.get("/api/meetings/{meeting_id}/transcript")
    def transcript(meeting_id: str):
        return FileResponse(_file(meeting_id, "transcript.json"), media_type="application/json")

    @app.get("/api/meetings/{meeting_id}/summary")
    def summary(meeting_id: str):
        return FileResponse(_file(meeting_id, "summary.json"), media_type="application/json")

    @app.get("/api/meetings/{meeting_id}/media")
    def media(meeting_id: str):
        meta = _meeting_or_404(meeting_id)
        if not meta["playback_file"]:
            raise HTTPException(404, "Video is not ready yet")
        return FileResponse(_file(meeting_id, meta["playback_file"]))  # supports Range (NFR-06)

    @app.get("/api/meetings/{meeting_id}/files/{name}")
    def download(meeting_id: str, name: str):
        if name not in storage.DOWNLOADABLE:
            raise HTTPException(404, "Unknown file")
        meta = _meeting_or_404(meeting_id)
        safe_title = re.sub(r'[\\/:*?"<>|]+', "_", meta["title"]).strip() or meeting_id
        return FileResponse(_file(meeting_id, name), filename=f"{safe_title} - {name}")

    # ---- session / lifecycle (FR-12) ----------------------------------------------------------
    @app.get("/api/session/stream")
    async def session_stream(client_id: str):
        """One SSE connection per open page; closing the page closes it (ADR-005)."""
        wd: Watchdog | None = app.state.watchdog

        async def events():
            if wd:
                wd.connect(client_id)
            try:
                yield "retry: 1000\nevent: hello\ndata: {}\n\n"
                while True:
                    await asyncio.sleep(10)
                    yield ": ping\n\n"
            finally:
                if wd:
                    wd.disconnect(client_id)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.exception_handler(storage.NotFound)
    def _not_found(_: Request, __: storage.NotFound):
        return JSONResponse({"detail": "Meeting not found"}, status_code=404)

    # ---- frontend ---------------------------------------------------------------------------
    if (FRONTEND_DIST / "index.html").exists():
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    else:
        @app.get("/")
        def no_frontend():
            return HTMLResponse("<h3>Frontend not built.</h3><p>Run <code>python launch.py</code> "
                                "or <code>cd frontend &amp;&amp; npm run build</code>.</p>")

    return app
