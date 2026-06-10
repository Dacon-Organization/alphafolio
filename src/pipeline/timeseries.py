"""시계열·거래·배당 기반 포트폴리오 분석 (A1 보강).

단일 스냅샷(보유 현황)만으로는 계산할 수 없는 '시간 축' 분석을 담당한다.
입력 데이터:
- prices_long : date,ticker,close (벤치마크 ^KOSPI/^SP500 포함, long 포맷)
- holdings    : ticker,quantity,market(,currency)  — 정적 보유 가정
- trades      : trade_date,ticker,side,quantity,price(,fee)
- dividends   : pay_date,ticker,amount,market,currency

Spec:
- skills/analysis/advanced-metrics.md          — 샤프·MDD·변동성
- skills/analysis/benchmarks.md                — KOSPI/S&P500 벤치마크 비교
- skills/analysis/correlation-diversification.md
- skills/analysis/income-analysis.md           — 배당·인컴
- skills/analysis/turnover-holding.md          — 실현손익·회전율·보유기간
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.pipeline.analyzer import max_drawdown, sharpe_ratio, volatility_annual
from src.pipeline.skills_trace import uses_skill

# 다중통화 합산용 고정 환율 — src/utils/fx.py 단일 진실 공급원
from src.utils.fx import USD_KRW  # noqa: F401 (하위 호환 re-export)
BENCHMARK_TICKERS = {"^KOSPI": "코스피", "^SP500": "S&P 500"}
TRADING_DAYS = 252


# ─────────────────────────────────────────────────────────────────
# 가격 시계열 → 포트폴리오 자산곡선
# ─────────────────────────────────────────────────────────────────

def _prices_wide(prices_long: pd.DataFrame) -> pd.DataFrame:
    """long(date,ticker,close) → wide(index=date, columns=ticker)."""
    work = prices_long.copy()
    work["date"] = pd.to_datetime(work["date"])
    work["close"] = pd.to_numeric(work["close"], errors="coerce")
    wide = work.pivot_table(index="date", columns="ticker", values="close", aggfunc="last")
    return wide.sort_index().ffill()


def _holding_qty_map(holdings: pd.DataFrame) -> dict[str, float]:
    out: dict[str, float] = {}
    for _, r in holdings.iterrows():
        tk = str(r["ticker"])
        out[tk] = out.get(tk, 0.0) + float(r["quantity"])
    return out


def _fx_for(ticker: str, holdings: pd.DataFrame) -> float:
    """티커의 통화 환산 계수(KRW 기준). US/USD 면 USD_KRW, 아니면 1."""
    row = holdings[holdings["ticker"].astype(str) == ticker]
    if row.empty:
        return 1.0
    ccy = str(row.iloc[0].get("currency", "")).upper()
    mkt = str(row.iloc[0].get("market", "")).upper()
    return USD_KRW if (ccy == "USD" or mkt == "US") else 1.0


@uses_skill("analysis/portfolio-metrics", "analysis/currency-rules")
def portfolio_equity_curve(prices_long: pd.DataFrame, holdings: pd.DataFrame) -> pd.Series:
    """보유 수량 × 일별 종가 합 → 포트폴리오 평가금액(원) 시계열.

    정적 보유 가정(기간 내 수량 불변). USD 자산은 고정 환율로 KRW 환산.
    """
    wide = _prices_wide(prices_long)
    qty = _holding_qty_map(holdings)
    total = pd.Series(0.0, index=wide.index)
    for tk, q in qty.items():
        if tk in wide.columns:
            total = total + wide[tk].ffill() * q * _fx_for(tk, holdings)
    return total.dropna()


@uses_skill("analysis/advanced-metrics")
def drawdown_series(equity: pd.Series) -> pd.Series:
    """수중곡선: (현재 / 누적최고 - 1) * 100. 음수(%)."""
    if equity.empty:
        return equity
    peak = equity.cummax()
    return (equity / peak - 1.0) * 100.0


@uses_skill("analysis/advanced-metrics")
def rolling_metrics(equity: pd.Series, window: int = 20) -> pd.DataFrame:
    """롤링 연환산 변동성·샤프(일수익률 기반)."""
    ret = equity.pct_change().dropna()
    roll_vol = ret.rolling(window).std(ddof=1) * np.sqrt(TRADING_DAYS) * 100.0
    roll_mean = ret.rolling(window).mean() * TRADING_DAYS
    roll_std = ret.rolling(window).std(ddof=1) * np.sqrt(TRADING_DAYS)
    roll_sharpe = (roll_mean - 0.03) / roll_std.replace(0, np.nan)
    return pd.DataFrame({"volatility": roll_vol, "sharpe": roll_sharpe}).dropna()


@uses_skill("analysis/advanced-metrics", "analysis/benchmarks")
def equity_metrics(equity: pd.Series) -> dict:
    """자산곡선 요약 지표: 총수익률·연변동성·샤프·MDD·최고/최저."""
    if equity.empty or len(equity) < 2:
        return {}
    ret = equity.pct_change().dropna().to_numpy()
    total_return = (equity.iloc[-1] / equity.iloc[0] - 1.0) * 100.0
    return {
        "total_return_pct": float(total_return),
        "volatility_pct": float(volatility_annual(ret) * 100.0),
        "sharpe": float(sharpe_ratio(ret)),
        "mdd_pct": float(max_drawdown(equity.to_numpy()) * 100.0),
        "peak_value": float(equity.max()),
        "trough_value": float(equity.min()),
        "start": equity.index[0],
        "end": equity.index[-1],
    }


@uses_skill("analysis/benchmarks", "analysis/benchmark-selection")
def benchmark_compare(prices_long: pd.DataFrame, holdings: pd.DataFrame) -> pd.DataFrame:
    """포트폴리오 vs 벤치마크 누적수익률(시작=100 정규화).

    반환: index=date, columns=['포트폴리오', '코스피', 'S&P 500'(있으면)].
    """
    equity = portfolio_equity_curve(prices_long, holdings)
    if equity.empty:
        return pd.DataFrame()
    wide = _prices_wide(prices_long)
    out = pd.DataFrame(index=equity.index)
    out["포트폴리오"] = equity / equity.iloc[0] * 100.0
    for bt, label in BENCHMARK_TICKERS.items():
        if bt in wide.columns:
            s = wide[bt].reindex(equity.index).ffill()
            if s.notna().sum() >= 2:
                out[label] = s / s.dropna().iloc[0] * 100.0
    return out.dropna(how="all")


# ─────────────────────────────────────────────────────────────────
# 거래내역 → 실현손익·승률·보유기간 (FIFO 매칭)
# ─────────────────────────────────────────────────────────────────

@uses_skill("analysis/turnover-holding")
def realized_trades(trades: pd.DataFrame) -> pd.DataFrame:
    """FIFO 로 매수·매도를 매칭해 청산된 로트별 실현손익 산출.

    반환 컬럼: ticker,name,buy_date,sell_date,quantity,buy_price,sell_price,
              pl,pl_pct,holding_days
    """
    if trades.empty:
        return pd.DataFrame()
    t = trades.copy()
    t["trade_date"] = pd.to_datetime(t["trade_date"])
    t["price"] = pd.to_numeric(t["price"], errors="coerce")
    t["quantity"] = pd.to_numeric(t["quantity"], errors="coerce")
    t = t.sort_values("trade_date")

    closed: list[dict] = []
    for tk, g in t.groupby("ticker"):
        name = str(g.iloc[0].get("name", tk))
        lots: list[list] = []  # [qty, price, date] FIFO 큐
        for _, r in g.iterrows():
            side = str(r["side"]).lower()
            qty, px, dt = float(r["quantity"]), float(r["price"]), r["trade_date"]
            if side in ("buy", "매수"):
                lots.append([qty, px, dt])
            else:  # sell
                remaining = qty
                while remaining > 1e-9 and lots:
                    lot = lots[0]
                    matched = min(remaining, lot[0])
                    pl = (px - lot[1]) * matched
                    closed.append({
                        "ticker": tk, "name": name,
                        "buy_date": lot[2], "sell_date": dt,
                        "quantity": matched,
                        "buy_price": lot[1], "sell_price": px,
                        "pl": pl,
                        "pl_pct": (px / lot[1] - 1.0) * 100.0 if lot[1] else 0.0,
                        "holding_days": (dt - lot[2]).days,
                    })
                    lot[0] -= matched
                    remaining -= matched
                    if lot[0] <= 1e-9:
                        lots.pop(0)
    if not closed:
        return pd.DataFrame()
    return pd.DataFrame(closed).sort_values("sell_date").reset_index(drop=True)


@uses_skill("analysis/turnover-holding")
def trade_stats(realized: pd.DataFrame) -> dict:
    """실현손익 요약: 승률·평균손익·손익비·총실현·평균보유일."""
    if realized.empty:
        return {}
    wins = realized[realized["pl"] > 0]
    losses = realized[realized["pl"] < 0]
    gross_win = float(wins["pl"].sum())
    gross_loss = float(-losses["pl"].sum())
    return {
        "trade_count": int(len(realized)),
        "win_count": int(len(wins)),
        "loss_count": int(len(losses)),
        "win_rate": float(len(wins) / len(realized) * 100.0),
        "total_pl": float(realized["pl"].sum()),
        "avg_win": float(wins["pl"].mean()) if len(wins) else 0.0,
        "avg_loss": float(losses["pl"].mean()) if len(losses) else 0.0,
        "profit_factor": float(gross_win / gross_loss) if gross_loss > 0 else float("inf"),
        "avg_holding_days": float(realized["holding_days"].mean()),
        "best_pl": float(realized["pl"].max()),
        "worst_pl": float(realized["pl"].min()),
    }


def monthly_realized_pl(realized: pd.DataFrame) -> pd.DataFrame:
    """월별 실현손익 합계 (매도월 기준)."""
    if realized.empty:
        return pd.DataFrame(columns=["month", "pl"])
    work = realized.copy()
    work["month"] = pd.to_datetime(work["sell_date"]).dt.to_period("M").astype(str)
    return work.groupby("month", as_index=False)["pl"].sum()


# ─────────────────────────────────────────────────────────────────
# 배당·인컴
# ─────────────────────────────────────────────────────────────────

@uses_skill("analysis/income-analysis")
def dividend_summary(dividends: pd.DataFrame, portfolio_value: float | None = None) -> dict:
    """배당 요약: 총수령액(KRW 환산)·월별·종목별·연환산 수익률.

    portfolio_value 가 주어지면 (연환산 배당 / 평가금액) → 배당수익률(%) 산출.
    """
    if dividends.empty:
        return {}
    d = dividends.copy()
    d["amount"] = pd.to_numeric(d["amount"], errors="coerce")
    d["pay_date"] = pd.to_datetime(d["pay_date"])
    # KRW 환산
    is_usd = d.get("currency", pd.Series("KRW", index=d.index)).astype(str).str.upper() == "USD"
    d["amount_krw"] = np.where(is_usd, d["amount"] * USD_KRW, d["amount"])

    total = float(d["amount_krw"].sum())
    span_days = max((d["pay_date"].max() - d["pay_date"].min()).days, 1)
    annualized = total * (365.0 / span_days) if span_days >= 30 else total * 2  # 6개월→연환산
    by_ticker = (
        d.groupby("name", as_index=False)["amount_krw"].sum()
        .sort_values("amount_krw", ascending=False)
    )
    d["month"] = d["pay_date"].dt.to_period("M").astype(str)
    by_month = d.groupby("month", as_index=False)["amount_krw"].sum()

    out = {
        "total_krw": total,
        "annualized_krw": float(annualized),
        "payment_count": int(len(d)),
        "by_ticker": by_ticker,
        "by_month": by_month,
        "top_ticker": str(by_ticker.iloc[0]["name"]) if len(by_ticker) else None,
    }
    if portfolio_value and portfolio_value > 0:
        out["yield_pct"] = float(annualized / portfolio_value * 100.0)
    return out


# ─────────────────────────────────────────────────────────────────
# 종목 간 상관관계 (시계열 기반)
# ─────────────────────────────────────────────────────────────────

@uses_skill("analysis/correlation-diversification")
def returns_correlation(prices_long: pd.DataFrame, holdings: pd.DataFrame) -> pd.DataFrame:
    """보유 종목 일수익률 상관행렬 (벤치마크 제외)."""
    wide = _prices_wide(prices_long)
    held = [str(r["ticker"]) for _, r in holdings.iterrows()]
    cols = [c for c in wide.columns if c in held and c not in BENCHMARK_TICKERS]
    if len(cols) < 2:
        return pd.DataFrame()
    rets = wide[cols].pct_change().dropna()
    # 컬럼 라벨을 종목명으로
    name_map = {str(r["ticker"]): str(r.get("name", r["ticker"])) for _, r in holdings.iterrows()}
    corr = rets.corr()
    corr.index = [name_map.get(c, c) for c in corr.index]
    corr.columns = [name_map.get(c, c) for c in corr.columns]
    return corr
