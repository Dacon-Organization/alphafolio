"""ticker_master 런타임 인터페이스 테스트.

빌드 산출물 (`data/ticker_master.sqlite`) 이 있어야 의미 있는 검증 가능.
미빌드 환경에서는 skip.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.pipeline.ticker_master import (
    DB_PATH,
    count_by_market,
    get_by_ticker,
    search,
)

pytestmark = pytest.mark.skipif(
    not DB_PATH.exists(), reason="ticker_master.sqlite 미빌드"
)


def test_search_by_name_korean():
    """한글 종목명 부분일치."""
    results = search("삼성전자", limit=5)
    tickers = [r["ticker"] for r in results]
    assert "005930" in tickers, f"삼성전자(005930) 누락: {tickers}"


def test_search_by_ticker_prefix():
    """티커 부분일치 (앞자리)."""
    results = search("00593", limit=5)
    assert any(r["ticker"] == "005930" for r in results)


def test_search_us_etf():
    """US ETF 검색 — 화이트리스트 9종 중 SPY 매칭."""
    results = search("SPY", limit=5)
    assert any(r["ticker"] == "SPY" and r["market"] == "US" for r in results)


def test_search_empty_query_returns_empty():
    """빈 쿼리는 빈 리스트."""
    assert search("", limit=5) == []
    assert search("   ", limit=5) == []


def test_search_respects_limit():
    """limit 파라미터 반영."""
    results = search("삼성", limit=3)
    assert len(results) <= 3


def test_get_by_ticker_kr():
    """단건 조회 — KR."""
    row = get_by_ticker("005930")
    assert row is not None
    assert row["name"] == "삼성전자"
    assert row["market"] == "KR"
    assert row["currency"] == "KRW"


def test_get_by_ticker_us():
    """단건 조회 — US."""
    row = get_by_ticker("SPY")
    assert row is not None
    assert row["market"] == "US"
    assert row["currency"] == "USD"


def test_get_by_ticker_unknown_returns_none():
    """미존재 티커는 None."""
    assert get_by_ticker("ZZZZZ999") is None


def test_count_by_market():
    """시장별 카운트 — KR + US 둘 다 존재."""
    counts = count_by_market()
    assert counts.get("KR", 0) >= 100
    assert counts.get("US", 0) >= 4


def test_search_ranking_exact_ticker_first():
    """정확 일치 ticker 가 최상위."""
    results = search("005930", limit=5)
    assert results[0]["ticker"] == "005930"


def test_search_ranking_exact_name_top2():
    """name 정확 일치('삼성전자') → 005930 매우 상위."""
    results = search("삼성전자", limit=10)
    tickers = [r["ticker"] for r in results]
    assert "005930" in tickers
    assert tickers.index("005930") <= 1  # top-2 보장


def test_search_ranking_prefix_for_partial_korean():
    """'삼성' prefix 검색 시 005930 이 limit=10 안에 (회귀 방지)."""
    results = search("삼성", limit=10)
    tickers = [r["ticker"] for r in results]
    assert "005930" in tickers, (
        f"'삼성' 검색 시 005930 누락 — search 정렬 회귀: {tickers}"
    )
