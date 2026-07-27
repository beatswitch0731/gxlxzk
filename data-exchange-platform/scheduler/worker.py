"""Standalone, restart-friendly scheduler worker.

The web process deliberately does not own collection jobs in production.  This
worker keeps APScheduler alive, writes a heartbeat that the API can inspect,
and exits cleanly when Windows or Docker stops it.
"""

from __future__ import annotations

import os
import signal
import sqlite3
import threading
import time
from datetime import datetime, timezone

from scheduler import get_scheduler


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(PROJECT_ROOT, "storage", "data_exchange.db"),
)
STOP = threading.Event()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _heartbeat(status: str = "running") -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH, timeout=30) as conn:
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS service_heartbeats (
                   service_name TEXT PRIMARY KEY,
                   process_id INTEGER,
                   status TEXT NOT NULL,
                   started_at TEXT NOT NULL,
                   last_seen_at TEXT NOT NULL,
                   details_json TEXT NOT NULL DEFAULT '{}'
               )"""
        )
        now = _utc_now()
        conn.execute(
            """INSERT INTO service_heartbeats
               (service_name, process_id, status, started_at, last_seen_at, details_json)
               VALUES ('scheduler', ?, ?, ?, ?, '{}')
               ON CONFLICT(service_name) DO UPDATE SET
                   process_id=excluded.process_id,
                   status=excluded.status,
                   started_at=CASE WHEN service_heartbeats.process_id<>excluded.process_id THEN excluded.started_at ELSE service_heartbeats.started_at END,
                   last_seen_at=excluded.last_seen_at""",
            (os.getpid(), status, now, now),
        )
        conn.commit()


def _stop(*_args) -> None:
    STOP.set()


def main() -> None:
    signal.signal(signal.SIGINT, _stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _stop)
    scheduler = get_scheduler()
    _heartbeat("running")
    print(f"[SchedulerWorker] running pid={os.getpid()}", flush=True)
    try:
        while not STOP.wait(20):
            _heartbeat("running")
    finally:
        if scheduler.scheduler.running:
            scheduler.shutdown()
        _heartbeat("stopped")
        print("[SchedulerWorker] stopped", flush=True)


if __name__ == "__main__":
    main()
