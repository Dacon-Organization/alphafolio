"""M7 통합 스모크 — 핵심 파이프라인+차트 9종 일괄 호출."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.pipeline.analyzer import (
    analyze_basic,
    concentration_risk,
    cross_sectional_volatility,
    detect_analysis_mode,
    loss_exposure,
    portfolio_summary,
)
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.visualizer import select_chart


def main() -> int:
    df = pd.DataFrame({
        "ticker": ["005930", "035720", "AAPL", "TSLA", "000660", "035420", "MSFT", "NVDA"],
        "name": ["삼성전자", "카카오", "애플", "테슬라", "SK하이닉스", "네이버", "마이크로소프트", "엔비디아"],
        "quantity": [100, 50, 20, 10, 30, 40, 15, 5],
        "avg_price": [70000, 50000, 150, 200, 120000, 200000, 300, 800],
        "current_price": [80000, 42000, 180, 180, 140000, 180000, 420, 1200],
        "sector": ["반도체", "IT", "IT", "자동차", "반도체", "IT", "IT", "반도체"],
        "market": ["KR", "KR", "US", "US", "KR", "KR", "US", "US"],
    })

    mode = detect_analysis_mode(df)
    d = analyze_basic(df)
    s = portfolio_summary(d)
    ins = detect_patterns(d, s)
    c = concentration_risk(d)
    l = loss_exposure(d)
    vol = cross_sectional_volatility(d)

    print(f"mode={mode} stocks={s['stock_count']} pl={s['total_pl']:,.0f}")
    print(f"HHI={c['hhi']:.0f} ({c['hhi_level']}) loss={l['loss_count']} insights={len(ins)} cs_vol={vol:.2f}")

    charts = [
        "portfolio_composition.donut",
        "return_analysis.horizontal_bar",
        "return_distribution.histogram",
        "sector_allocation.treemap",
        "sector_returns.grouped_bar",
        "profit_contribution.waterfall",
        "market_comparison.bar",
        "risk_return.scatter",
        "concentration.bar",
    ]
    fail = 0
    for cid in charts:
        f = select_chart(cid, d)
        status = "OK" if f else "None"
        print(f"  {cid}: {status}")
        if f is None:
            fail += 1
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
