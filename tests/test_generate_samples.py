"""generate_samples — kr_basic / trades 빌더 단위 테스트.

DATA_DIR 을 tmp_path 로 monkeypatch 해 실제 data/ 를 오염시키지 않는다.
"""
from __future__ import annotations

import pandas as pd
import pytest


def _patch_dir(monkeypatch, tmp_path):
    import scripts.generate_samples as gs

    monkeypatch.setattr(gs, "DATA_DIR", tmp_path)
    return gs


def test_kr_basic_schema(tmp_path, monkeypatch):
    """kr_basic — 필수 컬럼 + KR 5종목."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_kr_basic("20260508")
    assert out.exists() and out.suffix == ".csv"

    df = pd.read_csv(out, comment="#", dtype={"ticker": str})
    assert {"ticker", "name", "quantity", "avg_price"} <= set(df.columns)
    assert 4 <= len(df) <= 6
    # ticker 는 6자리 KOSPI/KOSDAQ 코드
    assert all(len(str(t)) == 6 and str(t).isdigit() for t in df["ticker"])
    assert (df["quantity"] > 0).all()
    assert (df["avg_price"] > 0).all()


def test_trades_schema(tmp_path, monkeypatch):
    """trades — 필수 컬럼 + buy/sell + 충분한 행 수."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_trades("20260508")
    df = pd.read_csv(out, comment="#", dtype={"ticker": str})

    required = {"trade_date", "ticker", "name", "side", "quantity", "price", "fee"}
    assert required <= set(df.columns), (
        f"누락된 컬럼: {required - set(df.columns)}"
    )
    assert df["side"].isin(["buy", "sell"]).all()
    assert len(df) >= 20
    # 날짜 ISO YYYY-MM-DD 포맷
    assert df["trade_date"].astype(str).str.match(r"^\d{4}-\d{2}-\d{2}$").all()
    # KR/US 가격대 차이 (KR 수만/십만, US 수십~수백)
    assert (df["price"] > 0).all()
    assert (df["fee"] >= 0).all()
    # 정렬: 시간순
    dates = pd.to_datetime(df["trade_date"])
    assert dates.is_monotonic_increasing


def test_trades_includes_both_markets(tmp_path, monkeypatch):
    """KR + US 종목 둘 다 등장 (다양성)."""
    gs = _patch_dir(monkeypatch, tmp_path)
    out = gs.generate_trades("20260508")
    df = pd.read_csv(out, comment="#", dtype={"ticker": str})
    tickers = set(df["ticker"].astype(str))
    # KR 6자리 숫자 + US 알파벳 둘 다
    has_kr = any(t.isdigit() and len(t) == 6 for t in tickers)
    has_us = any(t.isalpha() for t in tickers)
    assert has_kr and has_us


def test_main_dispatches_kr_basic_and_trades(tmp_path, monkeypatch, capsys):
    """main(--variant all) 호출 시 kr_basic + trades 도 생성."""
    gs = _patch_dir(monkeypatch, tmp_path)

    # full 빌더는 외부 호출이라 무력화
    monkeypatch.setattr(gs, "generate_full", lambda d: tmp_path / "skip_full.csv")
    monkeypatch.setattr("sys.argv", ["g", "--variant", "all", "--date", "20260508"])
    gs.main()

    assert (tmp_path / "sample_kr_basic.csv").exists()
    assert (tmp_path / "sample_trades.csv").exists()
