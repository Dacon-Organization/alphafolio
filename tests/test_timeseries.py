"""A1/A2/A3 회귀 테스트 — 시계열·거래·배당 분석 + HTML 리포트.

샘플 데이터(data/sample_*.csv)가 있어야 동작. 없으면 skip.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"

from src.pipeline import timeseries as ts  # noqa: E402


def _need(name: str) -> pd.DataFrame:
    p = DATA / name
    if not p.exists():
        pytest.skip(f"{name} 없음 — generate_samples.py 선행 필요")
    return pd.read_csv(p, comment="#")


@pytest.fixture
def holdings():
    return _need("sample_full.csv")


@pytest.fixture
def prices():
    return _need("sample_prices.csv")


@pytest.fixture
def trades():
    return _need("sample_trades.csv")


@pytest.fixture
def dividends():
    return _need("sample_dividends.csv")


def test_equity_curve_길이_양수(prices, holdings):
    eq = ts.portfolio_equity_curve(prices, holdings)
    assert len(eq) > 100  # ~6개월 영업일
    assert (eq > 0).all()


def test_equity_metrics_합리성(prices, holdings):
    eq = ts.portfolio_equity_curve(prices, holdings)
    m = ts.equity_metrics(eq)
    assert set(m) >= {"total_return_pct", "volatility_pct", "sharpe", "mdd_pct"}
    assert m["mdd_pct"] <= 0  # MDD 는 음수
    assert 0 < m["volatility_pct"] < 100


def test_drawdown_음수_상한0(prices, holdings):
    eq = ts.portfolio_equity_curve(prices, holdings)
    dd = ts.drawdown_series(eq)
    assert dd.max() <= 1e-9  # 낙폭은 0 이하
    assert dd.min() < 0


def test_benchmark_compare_포트폴리오_포함(prices, holdings):
    comp = ts.benchmark_compare(prices, holdings)
    assert "포트폴리오" in comp.columns
    # 시작점 정규화 = 100
    assert abs(comp["포트폴리오"].iloc[0] - 100.0) < 1e-6


def test_realized_trades_FIFO_손익부호(trades):
    rt = ts.realized_trades(trades)
    assert not rt.empty
    # pl 부호와 pl_pct 부호 일치
    sign_match = ((rt["pl"] >= 0) == (rt["pl_pct"] >= 0)).all()
    assert sign_match
    assert (rt["holding_days"] >= 0).all()


def test_trade_stats_승률_범위(trades):
    rt = ts.realized_trades(trades)
    stat = ts.trade_stats(rt)
    assert 0 <= stat["win_rate"] <= 100
    assert stat["trade_count"] == stat["win_count"] + stat["loss_count"] + \
        (rt["pl"] == 0).sum()


def test_dividend_summary_연환산_양수(dividends, prices, holdings):
    eq = ts.portfolio_equity_curve(prices, holdings)
    ds = ts.dividend_summary(dividends, float(eq.iloc[-1]))
    assert ds["total_krw"] > 0
    assert ds["annualized_krw"] >= ds["total_krw"]  # 6개월→연환산
    assert ds.get("yield_pct", 0) > 0


def test_correlation_정방행렬(prices, holdings):
    corr = ts.returns_correlation(prices, holdings)
    assert corr.shape[0] == corr.shape[1]
    assert corr.shape[0] >= 2


def test_html_report_차트_임베드(prices, holdings, dividends):
    from src.pipeline.analyzer import analyze_basic, portfolio_summary
    from src.pipeline.html_report import build_html_report
    from src.pipeline.visualizer import equity_curve_chart, select_chart

    df = analyze_basic(holdings)
    summary = portfolio_summary(df)
    eq = ts.portfolio_equity_curve(prices, df)
    charts = [("비중", select_chart("portfolio_composition.donut", df))]
    extra = [("시간축", [("자산곡선", equity_curve_chart(eq, ts.drawdown_series(eq)))])]
    html = build_html_report(
        title="t", filename="f", summary=summary, insights=[],
        charts=charts, disclaimer_lines=["d"], extra_sections=extra,
    )
    assert "plotly-graph-div" in html
    assert "cdn.plot.ly" in html
    assert "시간축" in html
