"""투자 지표 분석.

Spec:
- skills/analysis/basic-metrics.md       — 수익률·비중·평가금액
- skills/analysis/portfolio-metrics.md   — 포트폴리오 합계
- skills/analysis/advanced-metrics.md    — 샤프·MDD·변동성·베타
- skills/analysis/correlation-diversification.md
- skills/analysis/income-analysis.md
- skills/analysis/turnover-holding.md
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.pipeline import skills_trace as trace
from src.pipeline.skills_trace import uses_skill
from src.utils.fx import fx_series

TRADING_DAYS = 252


# ─────────────────────────────────────────────
# 기본 지표 (M1)
# ─────────────────────────────────────────────

@uses_skill("analysis/basic-metrics")
def compute_returns(df: pd.DataFrame) -> pd.DataFrame:
    """수익률 계산. Spec: skills/analysis/basic-metrics.md#return_rate

    수익률(%) = (current_price - avg_price) / avg_price * 100
    current_price 결측 시 NaN.
    """
    out = df.copy()
    if "avg_price" not in out.columns or "current_price" not in out.columns:
        out["return_rate"] = pd.NA
        return out
    # avg_price=0 인 경우 division by zero 방지 → NaN 처리
    valid_avg = out["avg_price"].replace(0, float("nan"))
    out["return_rate"] = (
        (out["current_price"] - out["avg_price"]) / valid_avg * 100
    )
    return out


@uses_skill("analysis/portfolio-metrics", "analysis/currency-rules")
def compute_weights(df: pd.DataFrame) -> pd.DataFrame:
    """평가금액 + 비중. Spec: skills/analysis/basic-metrics.md#weights

    valuation(KRW) = quantity * current_price (없으면 avg_price) * fx_rate
    weight_pct = valuation / total_valuation * 100
    Multi-currency 보유분(KRW+USD)은 fx_rate(고정 환율)로 원화 환산 후 합산.
    """
    out = df.copy()
    price_for_weight = out.get("current_price")
    if price_for_weight is None or price_for_weight.isna().all():
        price_for_weight = out["avg_price"]
    else:
        price_for_weight = price_for_weight.fillna(out["avg_price"])
    out["fx_rate"] = fx_series(out)
    out["valuation"] = out["quantity"].astype(float) * price_for_weight * out["fx_rate"]
    total = out["valuation"].sum()
    out["weight_pct"] = (out["valuation"] / total * 100) if total > 0 else 0.0
    return out


@uses_skill("analysis/basic-metrics")
def analyze_basic(df: pd.DataFrame) -> pd.DataFrame:
    """기본 분석: 수익률 + 비중 적용."""
    return compute_weights(compute_returns(df))


# ─────────────────────────────────────────────
# 고급 지표 (M2) — Task 2.3
# ─────────────────────────────────────────────

@uses_skill("analysis/advanced-metrics")
def sharpe_ratio(returns: np.ndarray, rf_annual: float = 0.03) -> float:
    """Spec: skills/analysis/advanced-metrics.md#sharpe_ratio

    샤프 = (연수익 - rf) / 연변동성
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    annual_ret = r.mean() * TRADING_DAYS
    annual_vol = r.std(ddof=1) * np.sqrt(TRADING_DAYS)
    if annual_vol == 0:
        return float("nan")
    return (annual_ret - rf_annual) / annual_vol


@uses_skill("analysis/advanced-metrics")
def max_drawdown(prices: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#mdd

    최대 낙폭 = min((현재 - 누적최고) / 누적최고). 음수 비율로 반환.
    """
    p = np.asarray(prices, dtype=float)
    p = p[~np.isnan(p)]
    if len(p) < 2:
        return float("nan")
    peak = np.maximum.accumulate(p)
    drawdown = (p - peak) / peak
    return float(drawdown.min())


@uses_skill("analysis/advanced-metrics")
def volatility_annual(returns: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#volatility

    연 변동성 = 일 표준편차 * sqrt(252)
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    return float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))


@uses_skill("analysis/advanced-metrics", "analysis/benchmarks")
def beta(portfolio_returns: np.ndarray, benchmark_returns: np.ndarray) -> float:
    """Spec: skills/analysis/advanced-metrics.md#beta

    β = Cov(port, bench) / Var(bench)
    """
    p = np.asarray(portfolio_returns, dtype=float)
    b = np.asarray(benchmark_returns, dtype=float)
    mask = ~(np.isnan(p) | np.isnan(b))
    p, b = p[mask], b[mask]
    if len(p) < 2:
        return float("nan")
    cov = np.cov(p, b, ddof=1)[0, 1]
    var_b = np.var(b, ddof=1)
    if var_b == 0:
        return float("nan")
    return float(cov / var_b)


@uses_skill("analysis/advanced-metrics")
def sortino_ratio(returns: np.ndarray, rf_annual: float = 0.03) -> float:
    """Spec: skills/analysis/advanced-metrics.md#sortino

    소르티노 = (연수익 - rf) / 하방 변동성
    """
    r = np.asarray(returns, dtype=float)
    r = r[~np.isnan(r)]
    if len(r) < 2:
        return float("nan")
    annual_ret = r.mean() * TRADING_DAYS
    downside = r[r < 0]
    if len(downside) == 0:
        return float("inf")
    downside_vol = downside.std(ddof=1) * np.sqrt(TRADING_DAYS)
    return (annual_ret - rf_annual) / downside_vol if downside_vol > 0 else float("nan")


# ─────────────────────────────────────────────
# 상관·분산화·회전율·배당 (M2) — Task 2.4
# ─────────────────────────────────────────────

@uses_skill("analysis/correlation-diversification")
def correlation_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """Spec: skills/analysis/correlation-diversification.md#correlation_matrix"""
    return returns_df.corr()


@uses_skill("analysis/correlation-diversification")
def diversification_ratio(weights: np.ndarray, vols: np.ndarray, corr: np.ndarray) -> float:
    """Spec: skills/analysis/correlation-diversification.md#diversification_ratio

    DR = sum(w_i * σ_i) / sqrt(w' Σ w)
    DR > 1 → 분산 효과 존재. DR > 1.5 → 양호.
    """
    w = np.asarray(weights)
    s = np.asarray(vols)
    cov = np.outer(s, s) * corr
    weighted_vol_sum = float(np.sum(w * s))
    portfolio_vol = float(np.sqrt(w @ cov @ w))
    if portfolio_vol == 0:
        return float("nan")
    return weighted_vol_sum / portfolio_vol


@uses_skill("analysis/turnover-holding")
def annual_turnover(trades: pd.DataFrame, avg_holding_value: float) -> float:
    """Spec: skills/analysis/turnover-holding.md#annual_turnover

    연 회전율(%) = (연간 거래대금 / 평균 보유가치) * 100
    """
    if trades.empty or avg_holding_value <= 0:
        return 0.0
    trade_value = (trades["quantity"].astype(float) * trades["price"].astype(float)).sum()
    days = (trades["trade_date"].max() - trades["trade_date"].min()).days or 1
    annual_trade = trade_value * (365 / days)
    return float(annual_trade / avg_holding_value * 100)


@uses_skill("analysis/turnover-holding")
def avg_holding_days(trades: pd.DataFrame) -> float:
    """Spec: skills/analysis/turnover-holding.md#avg_holding_days

    BUY-SELL 페어 매칭 후 평균 보유일.
    M2 단순 구현: ticker 별 (마지막 SELL - 첫 BUY) 평균.
    """
    if trades.empty or "trade_type" not in trades.columns:
        return float("nan")
    days = []
    for ticker, g in trades.groupby("ticker"):
        buys = g[g["trade_type"].str.upper() == "BUY"]["trade_date"]
        sells = g[g["trade_type"].str.upper() == "SELL"]["trade_date"]
        if len(buys) and len(sells):
            days.append((sells.max() - buys.min()).days)
    return float(np.mean(days)) if days else float("nan")


@uses_skill("analysis/income-analysis")
def monthly_dividend(dividends: pd.DataFrame) -> pd.DataFrame:
    """Spec: skills/analysis/income-analysis.md#monthly_dividend

    월별 배당 합계 (ticker 분해 가능하도록 ticker 컬럼 유지).
    """
    if dividends.empty:
        return pd.DataFrame(columns=["month", "ticker", "amount"])
    out = dividends.copy()
    out["month"] = pd.to_datetime(out["pay_date"]).dt.to_period("M").astype(str)
    return out.groupby(["month", "ticker"], as_index=False)["amount"].sum()


# ─────────────────────────────────────────────
# 분석 모드 + KPI 종합 (M2) — Task 2.5
# ─────────────────────────────────────────────

@uses_skill("analysis/benchmark-selection")
def detect_analysis_mode(df: pd.DataFrame) -> str:
    """Spec: skills/analysis/portfolio-metrics.md#analysis_mode

    Returns:
        'full_mode'          — 시계열 + 거래내역 + 보유 모두 있음
        'standard_mode'      — 보유 + (시계열 OR 거래내역)
        'minimal_mode'       — 보유만
        'trade_history_mode' — 거래내역만 (보유 없음)
    """
    has_holding = {"ticker", "quantity", "avg_price"} <= set(df.columns)
    has_current_price = "current_price" in df.columns and df["current_price"].notna().any()
    has_timeseries = "date" in df.columns or "close" in df.columns
    has_trades = "trade_type" in df.columns or "trade_date" in df.columns

    if has_holding and has_timeseries and has_trades:
        return "full_mode"
    if has_holding and (has_timeseries or has_trades):
        return "standard_mode"
    # current_price가 있으면 수익률 계산 가능 → standard_mode로 격상
    if has_holding and has_current_price:
        return "standard_mode"
    if has_holding:
        return "minimal_mode"
    if has_trades:
        return "trade_history_mode"
    return "minimal_mode"


# ─────────────────────────────────────────────
# 집중도/익스포저 리스크 (M4) — 스냅샷 기반
# ─────────────────────────────────────────────

@uses_skill("analysis/portfolio-metrics")
def concentration_risk(df: pd.DataFrame) -> dict:
    """집중도 리스크 메트릭. Spec: skills/analysis/portfolio-metrics.md#concentration

    HHI(허핀달 지수): sum(weight^2). 0~10000 (단위: weight_pct 기준).
    - HHI < 1500 → 분산 양호
    - 1500~2500 → 보통
    - >= 2500 → 집중 위험

    Top1/Top3/Top5 비중과 섹터 HHI도 함께 산출.
    """
    work = df.dropna(subset=["weight_pct"]) if "weight_pct" in df.columns else pd.DataFrame()
    if work.empty:
        return {
            "hhi": float("nan"),
            "hhi_level": "N/A",
            "top1_pct": 0.0,
            "top3_pct": 0.0,
            "top5_pct": 0.0,
            "top1_name": None,
            "sector_hhi": float("nan"),
            "sector_top_pct": 0.0,
            "sector_top_name": None,
            "stock_count": 0,
        }

    weights = work["weight_pct"].astype(float)
    hhi = float((weights ** 2).sum())
    if hhi < 1500:
        level = "분산 양호"
    elif hhi < 2500:
        level = "보통"
    else:
        level = "집중 위험"

    sorted_w = work.sort_values("weight_pct", ascending=False)
    top1 = float(sorted_w["weight_pct"].head(1).sum())
    top3 = float(sorted_w["weight_pct"].head(3).sum())
    top5 = float(sorted_w["weight_pct"].head(5).sum())
    top1_name = str(sorted_w.iloc[0].get("name", "")) if len(sorted_w) else None

    sector_hhi = float("nan")
    sector_top_pct = 0.0
    sector_top_name = None
    if "sector" in work.columns and work["sector"].notna().any():
        sec = work.dropna(subset=["sector"]).groupby("sector")["weight_pct"].sum()
        if len(sec) > 0:
            sector_hhi = float((sec ** 2).sum())
            sector_top_pct = float(sec.max())
            sector_top_name = str(sec.idxmax())

    return {
        "hhi": hhi,
        "hhi_level": level,
        "top1_pct": top1,
        "top3_pct": top3,
        "top5_pct": top5,
        "top1_name": top1_name,
        "sector_hhi": sector_hhi,
        "sector_top_pct": sector_top_pct,
        "sector_top_name": sector_top_name,
        "stock_count": len(work),
    }


@uses_skill("analysis/tax-fee-impact")
def loss_exposure(df: pd.DataFrame) -> dict:
    """손실 익스포저. 손실 종목 수·손실액 합계·최대 단일 손실.

    Spec: skills/analysis/portfolio-metrics.md#loss_exposure
    """
    if "return_rate" not in df.columns or "valuation" not in df.columns:
        return {"loss_count": 0, "loss_value": 0.0, "loss_weight_pct": 0.0,
                "worst_loss_pct": 0.0, "worst_loss_name": None}

    work = df.dropna(subset=["return_rate"]).copy()
    if work.empty:
        return {"loss_count": 0, "loss_value": 0.0, "loss_weight_pct": 0.0,
                "worst_loss_pct": 0.0, "worst_loss_name": None}

    if "avg_price" in work.columns and "quantity" in work.columns:
        fx = work["fx_rate"] if "fx_rate" in work.columns else fx_series(work)
        work["pl"] = work["valuation"] - work["quantity"].astype(float) * work["avg_price"] * fx
    else:
        work["pl"] = work["valuation"] * work["return_rate"] / 100.0

    losers = work[work["return_rate"] < 0]
    loss_value = float(losers["pl"].sum()) if len(losers) else 0.0
    loss_weight = float(losers["weight_pct"].sum()) if "weight_pct" in losers.columns else 0.0

    worst_loss_pct = 0.0
    worst_loss_name = None
    if len(losers):
        worst_idx = losers["return_rate"].idxmin()
        worst_loss_pct = float(losers.loc[worst_idx, "return_rate"])
        worst_loss_name = str(losers.loc[worst_idx].get("name", ""))

    return {
        "loss_count": int(len(losers)),
        "loss_value": loss_value,
        "loss_weight_pct": loss_weight,
        "worst_loss_pct": worst_loss_pct,
        "worst_loss_name": worst_loss_name,
    }


@uses_skill("analysis/advanced-metrics")
def cross_sectional_volatility(df: pd.DataFrame) -> float:
    """종목 간 수익률 단면 표준편차 (분산도 지표).

    시계열이 없을 때 근사 변동성 지표로 사용.
    """
    if "return_rate" not in df.columns:
        return float("nan")
    r = df["return_rate"].dropna()
    if len(r) < 2:
        return float("nan")
    return float(r.std(ddof=1))


@uses_skill("analysis/portfolio-metrics")
def portfolio_summary(df: pd.DataFrame) -> dict:
    """Spec: skills/analysis/portfolio-metrics.md#summary

    KPI 4종: 총 평가금액, 총 손익, 종목수, 수익 종목 비율.
    """
    work = compute_weights(compute_returns(df))
    total_valuation = float(work["valuation"].sum())
    total_invested = float(
        (work["quantity"].astype(float) * work["avg_price"] * work["fx_rate"]).sum()
    )
    total_pl = total_valuation - total_invested
    total_return = (total_pl / total_invested * 100) if total_invested > 0 else 0.0
    profitable = int((work["return_rate"] > 0).sum())
    losing = int((work["return_rate"] < 0).sum())
    return {
        "total_valuation": total_valuation,
        "total_invested": total_invested,
        "total_pl": total_pl,
        "total_return_pct": total_return,
        "stock_count": len(work),
        "profitable_count": profitable,
        "losing_count": losing,
        "profitable_ratio": profitable / len(work) * 100 if len(work) else 0.0,
        "best_stock": work.loc[work["return_rate"].idxmax(), "name"] if len(work) and work["return_rate"].notna().any() else None,
        "worst_stock": work.loc[work["return_rate"].idxmin(), "name"] if len(work) and work["return_rate"].notna().any() else None,
    }
