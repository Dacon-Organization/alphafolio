"""매매일지 SQLite 영속화 — 앱 시작 시 자동 로드.

저장소: data/journal.db (gitignore 대상, 로컬 영구 보존)
- 사용자가 입력한 기록만 DB 에 저장한다.
- 데모 시드(demo_seed) 기록은 세션 한정(source="demo")이라 DB 에 쓰지 않는다.

[Streamlit Cloud 유의] 컨테이너 파일시스템은 휘발성이라 재배포/재시작 시
DB 가 초기화된다. 로컬 실행에서는 영구 보존된다. 장기 보존이 필요하면
관리자 페이지의 JSON 스냅샷으로 백업한다.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "journal.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS journal_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    price REAL,
    qty REAL,
    return_pct REAL,
    reason_tag TEXT,
    emotion_tag TEXT,
    result_tag TEXT,
    memo TEXT,
    created_at TEXT
);
"""

_COLUMNS = [
    "date", "ticker", "side", "price", "qty", "return_pct",
    "reason_tag", "emotion_tag", "result_tag", "memo", "created_at",
]


def _conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(_SCHEMA)
    return conn


def fetch_all() -> list[dict]:
    """DB 의 모든 기록을 dict 리스트로 반환 (입력순)."""
    try:
        with _conn() as conn:
            rows = conn.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM journal_entries ORDER BY id"
            ).fetchall()
        return [dict(zip(_COLUMNS, row)) for row in rows]
    except Exception:
        # DB 접근 실패(권한·잠금 등) 시 빈 목록 — 앱 동작은 세션 기반으로 지속
        return []


def insert(entry: dict) -> bool:
    """기록 1건 저장. 성공 여부 반환."""
    try:
        with _conn() as conn:
            conn.execute(
                f"INSERT INTO journal_entries ({', '.join(_COLUMNS)}) "
                f"VALUES ({', '.join('?' * len(_COLUMNS))})",
                [entry.get(c) for c in _COLUMNS],
            )
        return True
    except Exception:
        return False


def delete_all() -> bool:
    """모든 기록 삭제 (관리자 초기화용)."""
    try:
        with _conn() as conn:
            conn.execute("DELETE FROM journal_entries")
        return True
    except Exception:
        return False


def count() -> int:
    try:
        with _conn() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM journal_entries").fetchone()[0])
    except Exception:
        return 0
