"""Close-the-page ⇒ stop-the-backend watchdog (FR-12, ADR-005).

Each open page holds one Server-Sent-Events connection (/api/session/stream). A connection
closes immediately when its page is closed, and — unlike timer-based heartbeats — it is not
affected by background-tab timer throttling. When no connection has been open for `grace`
seconds (after at least one page connected), `on_idle` is called.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Callable

log = logging.getLogger("meeting_summary.lifecycle")


class Watchdog:
    def __init__(self, grace: float, on_idle: Callable[[], None]):
        self.grace = grace
        self.on_idle = on_idle
        self._clients: dict[str, int] = {}
        self._lock = threading.Lock()
        self._seen_any = False
        self._empty_since: float | None = None
        self._fired = False

    def connect(self, client_id: str) -> None:
        with self._lock:
            self._clients[client_id] = self._clients.get(client_id, 0) + 1
            self._seen_any = True
            self._empty_since = None
        log.info("Page connected (%s), open pages: %d", client_id[:8], self.client_count)

    def disconnect(self, client_id: str) -> None:
        with self._lock:
            n = self._clients.get(client_id, 0) - 1
            if n > 0:
                self._clients[client_id] = n
            else:
                self._clients.pop(client_id, None)
        log.info("Page disconnected (%s), open pages: %d", client_id[:8], self.client_count)

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    def tick(self) -> bool:
        """Returns True when the backend should shut down."""
        now = time.monotonic()
        with self._lock:
            if not self._seen_any or self._clients:
                self._empty_since = None
                return False
            if self._empty_since is None:
                self._empty_since = now
            return now - self._empty_since >= self.grace

    def start(self) -> None:
        def run() -> None:
            while not self._fired:
                time.sleep(0.5)
                if self.tick():
                    self._fired = True
                    log.info("No open pages for %.0fs — shutting down.", self.grace)
                    self.on_idle()

        threading.Thread(target=run, name="watchdog", daemon=True).start()
