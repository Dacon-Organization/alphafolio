"""manual_entry — 순수 로직 단위 테스트.

UI(Streamlit) 부분은 격리. build_holdings_df, add_entry, remove_entry 만 검증.
"""
from __future__ import annotations

import pandas as pd

from src.components.manual_entry import (
    ManualEntry,
    add_entry,
    build_holdings_df,
    remove_entry,
)


def _sample_kr() -> ManualEntry:
    return ManualEntry(
        ticker="005930", name="삼성전자", market="KR", sector="반도체",
        currency="KRW", quantity=10, avg_price=100000.0, current_price=110000.0,
    )


def _sample_us() -> ManualEntry:
    return ManualEntry(
        ticker="SPY", name="SPDR S&P 500", market="US", sector="ETF",
        currency="USD", quantity=5, avg_price=200.0, current_price=730.0,
    )


def test_build_df_from_entries():
    df = build_holdings_df([_sample_kr(), _sample_us()])
    assert len(df) == 2
    expected_cols = {
        "ticker", "name", "market", "sector", "currency",
        "quantity", "avg_price", "current_price",
    }
    assert expected_cols <= set(df.columns)
    samsung = df[df["ticker"] == "005930"].iloc[0]
    assert samsung["name"] == "삼성전자"
    assert samsung["current_price"] == 110000.0
    assert samsung["currency"] == "KRW"


def test_build_df_empty_entries_returns_empty_df():
    df = build_holdings_df([])
    assert isinstance(df, pd.DataFrame)
    assert df.empty


def test_add_entry_appends_and_normalizes_types():
    entries: list[ManualEntry] = []
    out = add_entry(
        entries,
        ticker="  005930 ", name="삼성전자", market="KR", sector="",
        currency="KRW", quantity="10", avg_price="100000",
        current_price="110000",
    )
    assert len(out) == 1
    e = out[0]
    assert e.ticker == "005930"  # strip
    assert isinstance(e.quantity, int) and e.quantity == 10
    assert isinstance(e.avg_price, float) and e.avg_price == 100000.0


def test_add_entry_does_not_mutate_input():
    entries = [_sample_kr()]
    out = add_entry(
        entries,
        ticker="SPY", name="SPDR S&P 500", market="US", sector="ETF",
        currency="USD", quantity=5, avg_price=200.0, current_price=730.0,
    )
    assert len(entries) == 1  # 원본 보존
    assert len(out) == 2


def test_remove_entry_by_index():
    entries = [_sample_kr(), _sample_us()]
    out = remove_entry(entries, 0)
    assert len(out) == 1
    assert out[0].ticker == "SPY"


def test_remove_entry_out_of_range_returns_unchanged():
    entries = [_sample_kr()]
    out = remove_entry(entries, 99)
    assert out == entries


def test_remove_entry_does_not_mutate_input():
    entries = [_sample_kr(), _sample_us()]
    out = remove_entry(entries, 0)
    assert len(entries) == 2  # 원본 보존
