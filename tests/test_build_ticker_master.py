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


def test_us_whitelist(tmp_path):
    """US 화이트리스트 — ETF 4종 포함 최소 10종이 USD 통화로 적재된다."""
    from scripts.build_ticker_master import build_us_whitelist

    db_path = tmp_path / "us.sqlite"
    n = build_us_whitelist(db_path)
    assert n >= 10

    con = sqlite3.connect(db_path)
    rows = con.execute(
        "SELECT ticker, sector, currency FROM tickers WHERE market='US'"
    ).fetchall()
    con.close()

    tickers = {r[0] for r in rows}
    # 시연용 주요 ETF 4종은 반드시 포함
    assert {"SPY", "QQQ", "VTI", "SCHD"} <= tickers
    # 모든 행이 USD 통화
    assert all(r[2] == "USD" for r in rows)


def test_enrich_with_dart_skips_when_key_missing(tmp_path, monkeypatch):
    """DART_API_KEY 미설정 시 enrich_with_dart 는 0을 반환하고 스킵."""
    import scripts.build_ticker_master as bm

    # 환경 변수 제거 + load_dotenv 무력화 (테스트 격리)
    monkeypatch.delenv("DART_API_KEY", raising=False)
    monkeypatch.setattr(bm, "_load_env", lambda: None)

    db_path = tmp_path / "no_dart.sqlite"
    bm.build_kr_master(db_path, limit=3)  # KR 3종으로 시드
    enriched = bm.enrich_with_dart(db_path, limit=3)
    assert enriched == 0
