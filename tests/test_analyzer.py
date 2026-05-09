"""analyzer.py — 기본 수익률·비중 검증."""
import pandas as pd
import pytest

from src.pipeline.analyzer import compute_returns, compute_weights


def test_compute_returns_basic():
    """수익률 = (current - avg) / avg * 100"""
    df = pd.DataFrame({
        "ticker": ["A", "B"],
        "avg_price": [100.0, 200.0],
        "current_price": [110.0, 180.0],
        "quantity": [10, 5],
    })
    out = compute_returns(df)
    # A: 10% 이익, B: -10% 손실
    assert pytest.approx(out.loc[0, "return_rate"], 0.001) == 10.0
    assert pytest.approx(out.loc[1, "return_rate"], 0.001) == -10.0


def test_compute_weights_sum_to_100():
    df = pd.DataFrame({
        "ticker": ["A", "B"],
        "avg_price": [100.0, 200.0],
        "current_price": [100.0, 200.0],
        "quantity": [10, 5],
    })
    out = compute_weights(df)
    # 평가금액: A=1000, B=1000 → 비중 50:50
    assert pytest.approx(out["weight_pct"].sum(), 0.001) == 100.0
    assert pytest.approx(out.loc[0, "weight_pct"], 0.001) == 50.0


def test_compute_returns_handles_missing_current_price():
    df = pd.DataFrame({
        "ticker": ["A"],
        "avg_price": [100.0],
        "current_price": [None],
        "quantity": [10],
    })
    out = compute_returns(df)
    assert pd.isna(out.loc[0, "return_rate"])
