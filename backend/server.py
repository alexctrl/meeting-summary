"""Backend entry point: uvicorn + auto-shutdown wiring (FR-12). Usually started by ../launch.py."""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402

from app import media  # noqa: E402
from app.config import settings  # noqa: E402
from app.lifecycle import Watchdog  # noqa: E402
from app.main import create_app  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Meeting Summary backend")
    parser.add_argument("--port", type=int, default=settings.port)
    parser.add_argument("--no-auto-shutdown", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    # Windows' Proactor loop logs a harmless ConnectionResetError whenever a browser drops a
    # connection (closing a tab, video seeks). Hide that noise.
    logging.getLogger("asyncio").addFilter(
        lambda r: not (r.exc_info and isinstance(r.exc_info[1], ConnectionResetError)))
    for noisy in ("httpx", "httpx2", "huggingface_hub.utils._http"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    server: uvicorn.Server | None = None

    def stop() -> None:
        media.kill_children()
        if server:
            server.should_exit = True

    watchdog = Watchdog(settings.shutdown_grace, on_idle=stop)
    app = create_app(watchdog)
    config = uvicorn.Config(app, host="127.0.0.1", port=args.port, log_level="warning",
                            timeout_graceful_shutdown=3)
    server = uvicorn.Server(config)
    if settings.auto_shutdown and not args.no_auto_shutdown:
        watchdog.start()

    logging.getLogger("meeting_summary").info("Serving on http://127.0.0.1:%s", args.port)
    server.run()
    media.kill_children()
    logging.getLogger("meeting_summary").info("Backend stopped.")
    # A Whisper run may still be busy in the daemon worker thread; exit hard so it can't block shutdown.
    os._exit(0)


if __name__ == "__main__":
    main()
