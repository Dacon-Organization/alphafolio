"""analyzer.py — 기본 수익률·비중 + 고급 지표 검증."""
import numpy as np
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


def test_sharpe_ratio_known_values():
    from src.pipeline.analyzer import sharpe_ratio
    # 일간 수익률: 평균 0.001 (연 25.2%), σ 0.01 (연 15.87%), rf=0.03
    # N=10000으로 이론값 ≈ 1.40에 수렴
    rng = np.random.default_rng(42)
    rets = rng.normal(0.001, 0.01, 10000)
    s = sharpe_ratio(rets, rf_annual=0.03)
    assert 1.0 < s < 1.8  # 이론값 ≈ 1.40


def test_mdd_simple_path():
    from src.pipeline.analyzer import max_drawdown
    # 100 → 80 → 90 → 60 → 100
    # 누적최고(peak) = [100, 100, 100, 100, 100]
    # drawdown = [0, -0.2, -0.1, -0.4, 0] → MDD = -0.4
    prices = np.array([100, 80, 90, 60, 100], dtype=float)
    mdd = max_drawdown(prices)
    assert abs(mdd - (-0.4)) < 0.001


def test_volatility_annualized():
    from src.pipeline.analyzer import volatility_annual
    rets = np.array([0.01, -0.01, 0.02, -0.02, 0.005])
    v = volatility_annual(rets)
    # σ * sqrt(252) ≈ 0.014 * sqrt(252) ≈ 0.222
    assert 0.15 < v < 0.30


def test_beta_perfect_correlation():
    from src.pipeline.analyzer import beta
    # 포트와 벤치 동일 → β=1.0
    bench = np.array([0.01, -0.01, 0.02, 0.005])
    port = bench.copy()
    b = beta(port, bench)
    assert abs(b - 1.0) < 0.0001


def test_correlation_matrix_shape():
    from src.pipeline.analyzer import correlation_matrix
    df_returns = pd.DataFrame({
        "A": [0.01, -0.01, 0.02],
        "B": [-0.01, 0.01, -0.02],
        "C": [0.005, 0.005, -0.01],
    })
    corr = correlation_matrix(df_returns)
    assert corr.shape == (3, 3)
    assert abs(corr.loc["A", "B"] + 1.0) < 0.001  # 완벽 음의 상관


def test_diversification_ratio_computation():
    from src.pipeline.analyzer import diversification_ratio
    weights = np.array([0.5, 0.5])
    vols = np.array([0.2, 0.2])
    corr = np.array([[1.0, 0.0], [0.0, 1.0]])  # 무상관
    dr = diversification_ratio(weights, vols, corr)
    # 무상관 + 동일가중 → DR = sqrt(2) ≈ 1.414
    assert 1.3 < dr < 1.5


def test_annual_turnover_basic():
    from src.pipeline.analyzer import annual_turnover
    trades = pd.DataFrame({
        "trade_type": ["BUY", "SELL", "BUY"],
        "quantity": [10, 5, 8],
        "price": [100, 110, 95],
        "trade_date": pd.to_datetime(["2026-01-15", "2026-03-20", "2026-04-10"]),
    })
    avg_holding_value = 5000.0
    turnover = annual_turnover(trades, avg_holding_value)
    # 거래대금 = 10*100 + 5*110 + 8*95 = 2310. 연환산.
    assert turnover > 0
