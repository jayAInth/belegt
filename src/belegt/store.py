"""One SQLite file for runs, their event log and page snapshots.

Full page texts stay in this local file. Reports and saved evaluations only carry
short quotes and links.
"""

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
  id TEXT PRIMARY KEY, created_at TEXT NOT NULL, question TEXT NOT NULL, mode TEXT NOT NULL,
  status TEXT NOT NULL, reason TEXT, input TEXT NOT NULL, report TEXT
);
CREATE TABLE IF NOT EXISTS events (
  run_id TEXT NOT NULL, seq INTEGER NOT NULL, at TEXT NOT NULL, agent TEXT NOT NULL,
  step TEXT NOT NULL, summary TEXT NOT NULL, data TEXT NOT NULL,
  input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL, model_calls INTEGER NOT NULL,
  PRIMARY KEY (run_id, seq)
);
CREATE TABLE IF NOT EXISTS snapshots (
  id TEXT PRIMARY KEY, url TEXT NOT NULL, final_url TEXT NOT NULL, title TEXT NOT NULL,
  publisher TEXT NOT NULL, content_type TEXT NOT NULL, fetched_at TEXT NOT NULL,
  fetched_ts REAL NOT NULL, text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS snapshots_url ON snapshots (url, fetched_ts);
"""


@dataclass(frozen=True)
class Snapshot:
    id: str
    url: str
    final_url: str
    title: str
    publisher: str
    content_type: str
    fetched_at: str
    text: str


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, path: Path | str) -> None:
        self._db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(_SCHEMA)

    def close(self) -> None:
        self._db.close()

    def _rows(self, sql: str, args: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._db.execute(sql, args).fetchall()

    # runs -----------------------------------------------------------------

    def create_run(self, run_id: str, question: str, mode: str, data: dict[str, Any]) -> None:
        self._rows(
            "INSERT INTO runs VALUES (?, ?, ?, ?, 'running', NULL, ?, NULL)",
            (run_id, now(), question, mode, json.dumps(data)),
        )

    def update_run(
        self,
        run_id: str,
        status: str,
        reason: str | None = None,
        report: dict[str, Any] | None = None,
    ) -> None:
        self._rows(
            "UPDATE runs SET status = ?, reason = ?, report = COALESCE(?, report) WHERE id = ?",
            (status, reason, json.dumps(report, ensure_ascii=False) if report else None, run_id),
        )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        rows = self._rows("SELECT * FROM runs WHERE id = ?", (run_id,))
        if not rows:
            return None
        run = dict(rows[0])
        run["input"] = json.loads(run["input"])
        run["report"] = json.loads(run["report"]) if run["report"] else None
        return run

    def list_runs(self) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self._rows(
                "SELECT id, created_at, question, mode, status, reason FROM runs "
                "ORDER BY created_at DESC, id LIMIT 200"
            )
        ]

    # events ---------------------------------------------------------------

    def add_event(
        self,
        run_id: str,
        agent: str,
        step: str,
        summary: str,
        data: dict[str, Any] | None = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        model_calls: int = 0,
    ) -> None:
        self._rows(
            "INSERT INTO events SELECT ?, COALESCE(MAX(seq), 0) + 1, ?, ?, ?, ?, ?, ?, ?, ? "
            "FROM events WHERE run_id = ?",
            (
                run_id,
                now(),
                agent,
                step,
                summary,
                json.dumps(data or {}, ensure_ascii=False),
                input_tokens,
                output_tokens,
                model_calls,
                run_id,
            ),
        )

    def events(self, run_id: str) -> list[dict[str, Any]]:
        out = []
        for row in self._rows("SELECT * FROM events WHERE run_id = ? ORDER BY seq", (run_id,)):
            event = dict(row)
            del event["run_id"]
            event["data"] = json.loads(event["data"])
            out.append(event)
        return out

    def usage(self, run_id: str) -> dict[str, int]:
        row = self._rows(
            "SELECT COALESCE(SUM(input_tokens), 0) AS input_tokens, "
            "COALESCE(SUM(output_tokens), 0) AS output_tokens, "
            "COALESCE(SUM(model_calls), 0) AS model_calls FROM events WHERE run_id = ?",
            (run_id,),
        )[0]
        return dict(row)

    # snapshots ------------------------------------------------------------

    def save_snapshot(
        self, url: str, final_url: str, title: str, publisher: str, content_type: str, text: str
    ) -> Snapshot:
        snapshot_id = hashlib.sha256(f"{final_url}\n{text}".encode()).hexdigest()[:16]
        snap = Snapshot(snapshot_id, url, final_url, title, publisher, content_type, now(), text)
        self._rows(
            "INSERT OR REPLACE INTO snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                snap.id,
                url,
                final_url,
                title,
                publisher,
                content_type,
                snap.fetched_at,
                time.time(),
                text,
            ),
        )
        return snap

    @staticmethod
    def _snapshot(row: sqlite3.Row) -> Snapshot:
        data = dict(row)
        del data["fetched_ts"]
        return Snapshot(**data)

    def snapshot(self, snapshot_id: str) -> Snapshot:
        rows = self._rows("SELECT * FROM snapshots WHERE id = ?", (snapshot_id,))
        if not rows:
            raise KeyError(f"no stored page {snapshot_id}")
        return self._snapshot(rows[0])

    def recent_snapshot(self, url: str, max_age_seconds: float) -> Snapshot | None:
        rows = self._rows(
            "SELECT * FROM snapshots WHERE url = ? AND fetched_ts > ? "
            "ORDER BY fetched_ts DESC LIMIT 1",
            (url, time.time() - max_age_seconds),
        )
        return self._snapshot(rows[0]) if rows else None
