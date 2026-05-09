"""투자 지표 분석.

Spec:
- skills/analysis/basic-metrics.md       — 수익률·비중·평가금액
- skills/analysis/portfolio-metrics.md   — 포트폴리오 합계
- skills/analysis/advanced-metrics.md    — 샤프·MDD·변동성·베타 (M2에서 구현)
- skills/analysis/correlation-diversification.md  (M2)
- skills/analysis/income-analysis.md     (M2)
- skills/analysis/turnover-holding.md    (M2)

M1: 수익률·비중·평가금액 3개 함수만.
"""
from __future__ import annotations

import pandas as pd


def compute_returns(df: pd.DataFrame) -> pd.DataFrame:
    """수익률 계산. Spec: skills/analysis/basic-metrics.md#return_rate

    수익률(%) = (current_price - avg_price) / avg_price * 100
    current_price 결측 시 NaN.
    """
    out = df.copy()
    if "avg_price" not in out.columns or "current_price" not in out.columns:
        out["return_rate"] = pd.NA
        return out
    out["return_rate"] = (
        (out["current_price"] - out["avg_price"]) / out["avg_price"] * 100
    )
    return out


def compute_weights(df: pd.DataFrame) -> pd.DataFrame:
    """평가금액 + 비중. Spec: skills/analysis/basic-metrics.md#weights

    valuation = quantity * current_price (없으면 avg_price)
    weight_pct = valuation / total_valuation * 100
    """
    out = df.copy()
    price_for_weight = out.get("current_price")
    if price_for_weight is None or price_for_weight.isna().all():
        price_for_weight = out["avg_price"]
    else:
        price_for_weight = price_for_weight.fillna(out["avg_price"])
    out["valuation"] = out["quantity"].astype(float) * price_for_weight
    total = out["valuation"].sum()
    out["weight_pct"] = (out["valuation"] / total * 100) if total > 0 else 0.0
    return out


def analyze_basic(df: pd.DataFrame) -> pd.DataFrame:
    """M1 기본 분석: 수익률 + 비중 적용."""
    return compute_weights(compute_returns(df))
