"""런타임 종목 마스터 조회 (SQLite).

Spec-1 직접 입력 폼·검색 자동완성용. 빌드 산출물 `data/ticker_master.sqlite` 를
읽어 (search) 부분일치 검색과 (get_by_ticker) 단건 조회를 제공한다.

설계 원칙:
- 모듈 import 시 DB 연결을 만들지 않는다 (lazy). 산출물 미빌드 환경에서도 import OK.
- sqlite3 connection 은 `check_same_thread=False` 로 Streamlit 멀티스레드 대응.
- Connection 은 lru_cache 로 1회 생성 후 재사용 (가벼운 connection pool 대용).
"""
from __future__ import annotations

import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT / "data" / "ticker_master.sqlite"


@lru_cache(maxsize=1)
def _con() -> sqlite3.Connection:
    """lazy 싱글턴 connection. 호출 시점에 산출물 존재 검증."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"ticker_master.sqlite 미빌드: {DB_PATH}\n"
            "다음 명령으로 빌드: python scripts/build_ticker_master.py --variant all"
        )
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def search(query: str, limit: int = 10) -> list[dict]:
    """티커 또는 종목명 부분 일치 검색 — 매칭 점수 기반 정렬.

    정렬 우선순위 (낮을수록 먼저):
      0. ticker 정확 일치  ('005930' → 005930)
      1. name 정확 일치    ('삼성전자' → 삼성전자)
      2. ticker prefix     ('00593' → 005930*)
      3. name prefix       ('삼성' → 삼성전자/삼성SDI/삼성생명...)
      4. 그 외 부분 일치   (어디서든 포함)
    동일 우선순위 내에서는 ticker ASC.

    - 빈/공백 쿼리는 빈 리스트 반환
    - limit 기본 10, 최대 1000 (방어용 클램프)
    """
    q = (query or "").strip()
    if not q:
        return []
    safe_limit = max(1, min(int(limit), 1000))
    contains = f"%{q}%"
    prefix = f"{q}%"
    sql = """
        SELECT *,
            CASE
                WHEN ticker = ? THEN 0
                WHEN name = ? THEN 1
                WHEN ticker LIKE ? THEN 2
                WHEN name LIKE ? THEN 3
                ELSE 4
            END AS _rank
        FROM tickers
        WHERE ticker LIKE ? OR name LIKE ?
        ORDER BY _rank ASC, ticker ASC
        LIMIT ?
    """
    params = (q, q, prefix, prefix, contains, contains, safe_limit)
    rows = _con().execute(sql, params).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d.pop("_rank", None)  # 내부 점수는 외부 노출 X
        out.append(d)
    return out


def get_by_ticker(ticker: str) -> Optional[dict]:
    """단건 조회. 미존재 시 None."""
    if not ticker:
        return None
    row = _con().execute(
        "SELECT * FROM tickers WHERE ticker = ?",
        (ticker.strip(),),
    ).fetchone()
    return dict(row) if row else None


def count_by_market() -> dict[str, int]:
    """시장별 종목 수 (KR/US ...)."""
    rows = _con().execute(
        "SELECT market, COUNT(*) FROM tickers GROUP BY market"
    ).fetchall()
    return {r[0]: r[1] for r in rows}


def reset_connection() -> None:
    """테스트·운영용 — 연결 캐시 초기화."""
    _con.cache_clear()
