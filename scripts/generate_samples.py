"""빌드타임: KRX/yfinance/DART 데이터로 샘플 CSV 3종 생성.

실행:
    python scripts/generate_samples.py [--variant full|kr_basic|trades|all]

산출:
    data/sample_full.csv      — 한국+미국 10종목, 6개월 시계열, 거래내역, 배당
    data/sample_kr_basic.csv  — 한국 5종목 보유 현황 only
    data/sample_trades.csv    — 거래내역 + 시계열 (보유 현황 없음)

런타임은 이 산출물만 사용. 외부 API 호출은 빌드타임에만.
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv 미설치 시
    def load_dotenv(*args, **kwargs):
        return False

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RANDOM_SEED = 42


KR_TICKERS = [
    ("005930", "삼성전자", "반도체"),
    ("000660", "SK하이닉스", "반도체"),
    ("035720", "카카오", "인터넷"),
    ("035420", "NAVER", "인터넷"),
    ("051910", "LG화학", "화학"),
    ("005380", "현대차", "자동차"),
]

US_TICKERS = [
    ("SPY", "SPDR S&P 500 ETF", "ETF"),
    ("QQQ", "Invesco QQQ Trust", "ETF"),
    ("VTI", "Vanguard Total Stock", "ETF"),
    ("SCHD", "Schwab US Dividend ETF", "ETF"),
]


def _check_env():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("DART_API_KEY"):
        print("⚠️  DART_API_KEY 없음 — DART 메타데이터 보완 생략")
    if not os.environ.get("KRX_API_KEY"):
        print("⚠️  KRX_API_KEY 없음 — pykrx fallback 사용")


def _fetch_kr_ohlcv(ticker: str, start: str, end: str) -> pd.DataFrame:
    """pykrx로 국내 일별 OHLCV. 실패 시 빈 DataFrame."""
    try:
        from pykrx import stock
        df = stock.get_market_ohlcv_by_date(start, end, ticker)
        df = df.reset_index().rename(columns={
            "날짜": "date", "시가": "open", "고가": "high",
            "저가": "low", "종가": "close", "거래량": "volume"
        })
        df["ticker"] = ticker
        return df
    except Exception as exc:
        print(f"  pykrx fail {ticker}: {exc}")
        return pd.DataFrame()


def _fetch_us_ohlcv(ticker: str, start: str, end: str) -> pd.DataFrame:
    try:
        import yfinance as yf
        df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
        if df.empty:
            return df
        # yfinance 0.2.x 이후 MultiIndex 컬럼 대응 (Price, Ticker) → 단일 레벨로 flatten
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.reset_index().rename(columns={
            "Date": "date", "Open": "open", "High": "high",
            "Low": "low", "Close": "close", "Volume": "volume",
            "Datetime": "date",
        })
        df["ticker"] = ticker
        cols = [c for c in ["date", "open", "high", "low", "close", "volume"] if c in df.columns]
        df = df[cols + ["ticker"]]
        return df
    except Exception as exc:
        print(f"  yfinance fail {ticker}: {exc}")
        return pd.DataFrame()


def _build_holdings(rng: np.random.Generator) -> pd.DataFrame:
    """보유 종목 + 합성 매수가/수량."""
    rows = []
    for ticker, name, sector in KR_TICKERS:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(10, 200)),
            "avg_price": float(rng.uniform(30000, 200000)),
        })
    for ticker, name, sector in US_TICKERS:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(5, 50)),
            "avg_price": float(rng.uniform(50, 500)),
        })
    return pd.DataFrame(rows)


def _attach_current_price(holdings: pd.DataFrame, end_date: str) -> pd.DataFrame:
    """6개월 시계열의 마지막 종가를 current_price로."""
    base = datetime.strptime(end_date, "%Y%m%d")
    start_kr = (base - timedelta(days=200)).strftime("%Y%m%d")
    prices: dict[str, float] = {}
    print("  현재가 수집 중...")
    for ticker, _, _ in KR_TICKERS:
        df = _fetch_kr_ohlcv(ticker, start_kr, end_date)
        if not df.empty:
            prices[ticker] = float(df["close"].iloc[-1])
    for ticker, _, _ in US_TICKERS:
        df = _fetch_us_ohlcv(
            ticker,
            (base - timedelta(days=200)).date().isoformat(),
            base.date().isoformat(),
        )
        if not df.empty:
            prices[ticker] = float(df["close"].iloc[-1])
    holdings = holdings.copy()
    if prices:
        holdings["current_price"] = holdings["ticker"].map(prices).fillna(holdings["avg_price"])
    else:
        # API 미사용 시: 합성 fallback (avg_price ± 15%)
        rng = np.random.default_rng(RANDOM_SEED + 9)
        noise = rng.uniform(-0.15, 0.30, size=len(holdings))
        holdings["current_price"] = holdings["avg_price"] * (1 + noise)
    return holdings


def generate_full(end_date: str = "20260508") -> Path:
    rng = np.random.default_rng(RANDOM_SEED)
    holdings = _build_holdings(rng)
    holdings = _attach_current_price(holdings, end_date)
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_full.csv"
    # CSV 헤더에 데이터 출처 메타 (주석 행)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (생성: {end_date}) — KRX+yfinance+합성 가중치\n")
        f.write("# 가격·수량은 분석 시연용 합성치 (실제 포지션 아님)\n")
        holdings.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--variant", choices=["full", "kr_basic", "trades", "all"], default="full")
    p.add_argument("--date", default="20260508", help="기준일 YYYYMMDD")
    args = p.parse_args()

    _check_env()
    if args.variant in ("full", "all"):
        generate_full(args.date)
    # M3에서 kr_basic, trades 추가 예정
    if args.variant in ("kr_basic", "trades") and args.variant != "all":
        print(f"⚠️  '{args.variant}' 는 M3에서 구현 예정")


if __name__ == "__main__":
    main()
