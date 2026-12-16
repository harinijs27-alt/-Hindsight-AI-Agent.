"""SQLite is only a UI cache (history, analytics, activity log).
The agent's long-term knowledge lives in Hindsight."""
import json
import sqlite3
import threading
from datetime import datetime, timezone

from . import config

_lock = threading.Lock()
_conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.executescript(
    """
CREATE TABLE IF NOT EXISTS incidents(
  id TEXT PRIMARY KEY, title TEXT, description TEXT, service TEXT, environment TEXT,
  severity TEXT, category TEXT, status TEXT, analysis TEXT, resolution TEXT,
  created_at TEXT, resolved_at TEXT);
CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, kind TEXT, detail TEXT,
  count INTEGER, latency_ms INTEGER, ok INTEGER, snippets TEXT);
"""
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for k in ("analysis", "resolution"):
        d[k] = json.loads(d[k]) if d.get(k) else None
    return d


def next_id() -> str:
    with _lock:
        n = _conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
        return f"INC-{n + 1:04d}"


def insert_incident(inc: dict):
    with _lock:
        _conn.execute(
            "INSERT INTO incidents VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (inc["id"], inc["title"], inc["description"], inc["service"], inc["environment"],
             inc["severity"], inc["category"], "open", json.dumps(inc["analysis"]), None, now(), None),
        )
        _conn.commit()


def list_incidents():
    with _lock:
        return [_row(r) for r in _conn.execute("SELECT * FROM incidents ORDER BY created_at DESC, id DESC")]


def get_incident(iid: str):
    with _lock:
        return _row(_conn.execute("SELECT * FROM incidents WHERE id=?", (iid,)).fetchone())


def resolve_incident(iid: str, resolution: dict):
    with _lock:
        _conn.execute(
            "UPDATE incidents SET status='resolved', resolution=?, resolved_at=? WHERE id=?",
            (json.dumps(resolution), now(), iid),
        )
        _conn.commit()


def log_activity(kind, detail, count=0, latency_ms=0, ok=True, snippets=None):
    with _lock:
        _conn.execute(
            "INSERT INTO activity(ts,kind,detail,count,latency_ms,ok,snippets) VALUES(?,?,?,?,?,?,?)",
            (now(), kind, detail[:300], count, latency_ms, 1 if ok else 0, json.dumps(snippets or [])),
        )
        _conn.commit()


def list_activity(limit=50):
    with _lock:
        rows = _conn.execute("SELECT * FROM activity ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["snippets"] = json.loads(d["snippets"] or "[]")
        d["ok"] = bool(d["ok"])
        out.append(d)
    return out
