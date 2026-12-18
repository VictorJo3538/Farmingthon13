"""라이브 새로고침 결과를 담는 SQLite(표준 라이브러리). 서버를 켤 때마다 reset()으로 비운다."""
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "live.db"

_SCHEMA = ("CREATE TABLE IF NOT EXISTS live(id TEXT PRIMARY KEY, source_hash TEXT, raw TEXT, "
           "item TEXT, fetched_at TEXT)")


def _conn(path=None):
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(p), timeout=10)
    c.execute(_SCHEMA)
    return c


def reset(path=None):
    """테이블을 비우고 새로 만든다."""
    c = _conn(path)
    try:
        c.execute("DROP TABLE IF EXISTS live")
        c.execute(_SCHEMA)
        c.commit()
    finally:
        c.close()


def upsert(id, source_hash, raw, item, fetched_at, path=None):
    c = _conn(path)
    try:
        c.execute("INSERT OR REPLACE INTO live(id, source_hash, raw, item, fetched_at) VALUES(?,?,?,?,?)",
                  (id, source_hash or "", json.dumps(raw, ensure_ascii=False),
                   json.dumps(item, ensure_ascii=False), fetched_at))
        c.commit()
    finally:
        c.close()


def _row(r):
    return {"id": r[0], "source_hash": r[1], "raw": json.loads(r[2]), "item": json.loads(r[3]), "fetched_at": r[4]}


def get(id, path=None):
    c = _conn(path)
    try:
        r = c.execute("SELECT id, source_hash, raw, item, fetched_at FROM live WHERE id=?", (id,)).fetchone()
    finally:
        c.close()
    return _row(r) if r else None


def all_items(path=None):
    """저장된 행 전체(id 순)."""
    c = _conn(path)
    try:
        rows = c.execute("SELECT id, source_hash, raw, item, fetched_at FROM live ORDER BY id").fetchall()
    finally:
        c.close()
    return [_row(r) for r in rows]
