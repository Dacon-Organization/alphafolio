"""ticker_master.sqlite 빌드 결과 스키마 검증.

KRX 인증 가능 환경에서는 실 데이터로 빌드, 미설정 환경에서는 SEED_KR 폴백.
어느 경로든 SQLite 스키마와 행 수가 보장돼야 한다.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path


def test_sqlite_schema(tmp_path):
    """KR 종목 3개만 빌드한 mini 모드로 스키마 검증."""
    from scripts.build_ticker_master import build_kr_master

    db_path = tmp_path / "ticker_master.sqlite"
    added = build_kr_master(db_path, limit=3)

    assert added == 3, f"limit=3 인데 {added}종목 빌드됨"

    con = sqlite3.connect(db_path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(tickers)")}
    assert {"ticker", "name", "market", "sector", "currency"} <= cols, (
        f"필수 컬럼 누락: 실제 {cols}"
    )

    count = con.execute("SELECT COUNT(*) FROM tickers WHERE market='KR'").fetchone()[0]
    assert count == 3

    # 모든 행에 currency='KRW' 가 채워져야 한다
    krw_count = con.execute(
        "SELECT COUNT(*) FROM tickers WHERE market='KR' AND currency='KRW'"
    ).fetchone()[0]
    assert krw_count == 3

    # ticker 는 6자리 숫자 (KOSPI/KOSDAQ 표준)
    for (ticker,) in con.execute("SELECT ticker FROM tickers WHERE market='KR'"):
        assert len(ticker) == 6 and ticker.isdigit(), f"비정상 ticker: {ticker}"

    con.close()


def test_seed_fallback_when_pykrx_fails(tmp_path, monkeypatch):
    """pykrx 호출이 빈 결과를 반환해도 SEED_KR 로 안전하게 폴백된다."""
    import scripts.build_ticker_master as bm

    monkeypatch.setattr(bm, "_fetch_krx_tickers", lambda limit: [])

    db_path = tmp_path / "fallback.sqlite"
    added = bm.build_kr_master(db_path, limit=5)
    assert added == 5

    con = sqlite3.connect(db_path)
    names = [r[0] for r in con.execute("SELECT name FROM tickers ORDER BY ticker")]
    con.close()
    assert "삼성전자" in names, f"시드 fallback 실패: {names}"
