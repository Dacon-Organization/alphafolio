"""빌드타임: KRX/yfinance/DART 데이터로 샘플 CSV 6종 생성.

실행:
    python scripts/generate_samples.py [--variant full|kr_basic|trades|conservative|balanced|aggressive|all]

산출:
    data/sample_full.csv          — 한국+미국 10종목, 6개월 시계열, 거래내역, 배당
    data/sample_kr_basic.csv      — 한국 5종목 보유 현황 only
    data/sample_trades.csv        — 거래내역 + 시계열 (보유 현황 없음)
    data/sample_conservative.csv  — 보수형 페르소나 (대형주·배당·시장ETF 중심)
    data/sample_balanced.csv      — 균형형 페르소나 (KR+US 분산·섹터 다양)
    data/sample_aggressive.csv    — 공격형 페르소나 (성장주·테크·집중 비중)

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


def _fetch_current_prices() -> dict[str, float]:
    """pykrx/yfinance로 현재가 조회. 실패 시 None."""
    prices: dict[str, float] = {}
    # KR
    try:
        from pykrx import stock
        from datetime import datetime, timedelta
        end = datetime.now().strftime("%Y%m%d")
        start = (datetime.now() - timedelta(days=14)).strftime("%Y%m%d")
        for ticker, _, _ in KR_TICKERS:
            try:
                df = stock.get_market_ohlcv_by_date(start, end, ticker)
                if df is not None and not df.empty:
                    prices[ticker] = float(df["종가"].iloc[-1])
            except Exception:
                pass
    except Exception:
        pass
    # US
    try:
        import yfinance as yf
        for ticker, _, _ in US_TICKERS:
            try:
                info = yf.Ticker(ticker).fast_info
                price = getattr(info, "last_price", None)
                if price and price > 0:
                    prices[ticker] = float(price)
            except Exception:
                pass
    except Exception:
        pass
    return prices


# 가격 API 없을 때 fallback 기본가격 (2025년 평균 수준)
_FALLBACK_PRICES: dict[str, float] = {
    "005930": 346500,  # 삼성전자 (2026-06 기준)
    "000660": 2371000, # SK하이닉스
    "035720": 43000,   # 카카오
    "035420": 269000,  # NAVER
    "051910": 377500,  # LG화학
    "005380": 749500,  # 현대차
    "SPY": 756.0,
    "QQQ": 738.0,
    "VTI": 372.0,
    "SCHD": 32.5,
}


def _build_holdings(rng: np.random.Generator) -> pd.DataFrame:
    """보유 종목 + 합성 매수가/수량.

    현재가의 70~90% 수준에서 avg_price 설정 → 합리적인 수익률(+11~+43%) 구현.
    avg_price는 KRW 정수, USD 소수점 2자리로 반올림.
    """
    current_prices = _fetch_current_prices()
    rows = []
    for ticker, name, sector in KR_TICKERS:
        cur = current_prices.get(ticker) or _FALLBACK_PRICES.get(ticker, 100000)
        # 현재가 대비 70~88% 수준의 매수가 (약 14~43% 수익)
        ratio = float(rng.uniform(0.70, 0.88))
        avg_price = round(cur * ratio, 0)
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(10, 200)),
            "avg_price": avg_price,
        })
    for ticker, name, sector in US_TICKERS:
        cur = current_prices.get(ticker) or _FALLBACK_PRICES.get(ticker, 100.0)
        ratio = float(rng.uniform(0.70, 0.88))
        avg_price = round(cur * ratio, 2)
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(5, 50)),
            "avg_price": avg_price,
        })
    return pd.DataFrame(rows)


def generate_full(end_date: str = "20260508") -> Path:
    """sample_full.csv — 보유 현황 + 합성 매수가/수량.

    Spec-3 보강: current_price 컬럼은 더 이상 빌드타임에 첨부하지 않는다.
    런타임 `src/pipeline/price_enrichment.enrich_with_live_prices` 가
    분석 진입 직전 KRX/yfinance 실시간 시세로 채우므로 빌드타임 첨부는
    오히려 stale 위험만 만든다.
    """
    rng = np.random.default_rng(RANDOM_SEED)
    holdings = _build_holdings(rng)
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_full.csv"
    # CSV 헤더에 데이터 출처 메타 (주석 행)
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (생성: {end_date}) — 보유 현황만\n")
        f.write("# 현재가는 런타임에 KRX/yfinance 실시간 시세로 자동 주입됨\n")
        holdings.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


# Spec-1 Task 6: minimal_mode 시연용 — 한국 5종목 (KR_TICKERS 의 처음 5개)
KR_BASIC_TICKERS = KR_TICKERS[:5]


def generate_kr_basic(end_date: str = "20260508") -> Path:
    """sample_kr_basic.csv — 한국 5종목, 최소 컬럼.

    minimal_mode 시연(평가자가 가장 빠르게 성과 확인) 용 합성 데이터.
    외부 API 호출 없음 — 항상 즉시 빌드.
    """
    rng = np.random.default_rng(RANDOM_SEED + 1)
    rows = []
    for ticker, name, _sector in KR_BASIC_TICKERS:
        rows.append({
            "ticker": ticker,
            "name": name,
            "quantity": int(rng.integers(10, 100)),
            "avg_price": float(round(rng.uniform(30000, 200000), 2)),
        })
    df = pd.DataFrame(rows)

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_kr_basic.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (간소·KR 5종목, 생성: {end_date})\n")
        f.write("# 필수 컬럼만 — minimal_mode 시연용\n")
        df.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


# ─── 페르소나 샘플 (Spec-3 보강) ──────────────────────────────────
#
# 평가자가 다양한 투자 스타일을 바로 체험할 수 있도록 3종 페르소나 추가.
# 기존 KR_TICKERS + US_TICKERS 풀에서 페르소나별 종목 선택 + 가중치 차별화.
# current_price 는 빈 컬럼으로 두고 런타임 price_enrichment 가 채움.

_PERSONA_PROFILES: dict[str, dict] = {
    "conservative": {
        "label": "보수형 — 대형주·배당·시장ETF",
        "description": (
            "원금 보전 중심. 대형 우량주 1~2종 + 배당 ETF + 광범위 시장 ETF."
        ),
        "kr": [
            # (ticker, name, sector, qty_range, avg_price_range)
            ("005930", "삼성전자", "반도체", (80, 120), (60000, 80000)),
            ("005380", "현대차", "자동차", (30, 60), (180000, 220000)),
        ],
        "us": [
            # SCHD: 배당 ETF, VTI: 전체 시장
            ("SCHD", "Schwab US Dividend ETF", "ETF", (40, 80), (75, 85)),
            ("VTI", "Vanguard Total Stock", "ETF", (20, 40), (240, 280)),
        ],
        "seed_offset": 3,
    },
    "balanced": {
        "label": "균형형 — KR/US 분산·섹터 다양",
        "description": (
            "성장과 안정의 혼합. KR 대형주 4종 + US 시장ETF 2종으로 섹터·국가 분산."
        ),
        "kr": [
            ("005930", "삼성전자", "반도체", (40, 60), (60000, 80000)),
            ("035420", "NAVER", "인터넷", (15, 25), (160000, 200000)),
            ("035720", "카카오", "인터넷", (60, 90), (40000, 55000)),
            ("051910", "LG화학", "화학", (8, 14), (380000, 450000)),
        ],
        "us": [
            ("SPY", "SPDR S&P 500 ETF", "ETF", (12, 20), (520, 580)),
            ("QQQ", "Invesco QQQ Trust", "ETF", (8, 16), (440, 510)),
        ],
        "seed_offset": 4,
    },
    "aggressive": {
        "label": "공격형 — 성장주·테크·집중",
        "description": (
            "변동성 감수. 반도체·인터넷 성장주 집중 + 성장 ETF QQQ. 종목수 적고 비중 큼."
        ),
        "kr": [
            ("000660", "SK하이닉스", "반도체", (50, 80), (180000, 240000)),
            ("035720", "카카오", "인터넷", (150, 250), (40000, 55000)),
            ("035420", "NAVER", "인터넷", (25, 45), (160000, 200000)),
        ],
        "us": [
            ("QQQ", "Invesco QQQ Trust", "ETF", (25, 40), (440, 510)),
        ],
        "seed_offset": 5,
    },
}


def _build_persona_holdings(profile: dict) -> pd.DataFrame:
    """페르소나 프로필로부터 holdings DataFrame 생성. 외부 API 미사용."""
    rng = np.random.default_rng(RANDOM_SEED + profile["seed_offset"])
    rows = []
    for ticker, name, sector, (q_lo, q_hi), (p_lo, p_hi) in profile["kr"]:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(q_lo, q_hi + 1)),
            "avg_price": float(round(rng.uniform(p_lo, p_hi), 2)),
        })
    for ticker, name, sector, (q_lo, q_hi), (p_lo, p_hi) in profile["us"]:
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(q_lo, q_hi + 1)),
            "avg_price": float(round(rng.uniform(p_lo, p_hi), 2)),
        })
    return pd.DataFrame(rows)


def generate_persona(persona: str, end_date: str = "20260508") -> Path:
    """페르소나 holdings CSV 생성. current_price 는 런타임 enrich 가 채움."""
    if persona not in _PERSONA_PROFILES:
        raise ValueError(f"알 수 없는 페르소나: {persona}")
    profile = _PERSONA_PROFILES[persona]
    holdings = _build_persona_holdings(profile)
    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / f"sample_{persona}.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 페르소나 샘플 — {profile['label']}\n")
        f.write(f"# {profile['description']}\n")
        f.write(f"# 생성: {end_date} · 현재가는 런타임 KRX/yfinance 자동 주입\n")
        holdings.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


def generate_trades(
    end_date: str = "20260508",
    n_trades: int = 35,
) -> Path:
    """sample_trades.csv — 거래내역 시계열.

    KR + US 종목 풀에서 무작위 buy/sell 35건 생성. 시간순 정렬.
    trade_history_mode 시연 (스캘핑/롱텀 스타일 분석) 용.
    """
    rng = np.random.default_rng(RANDOM_SEED + 2)
    base = datetime.strptime(end_date, "%Y%m%d")
    pool = KR_TICKERS + US_TICKERS
    kr_set = {t for t, _, _ in KR_TICKERS}

    rows = []
    for _ in range(n_trades):
        ticker, name, _sector = pool[int(rng.integers(0, len(pool)))]
        delta_days = int(rng.integers(0, 180))
        trade_date = (base - timedelta(days=delta_days)).strftime("%Y-%m-%d")
        side = "buy" if rng.random() > 0.25 else "sell"  # buy 75% / sell 25%
        quantity = int(rng.integers(1, 30))
        # 가격대: KR 은 KRW 수만~수십만, US 는 USD 수십~수백
        if ticker in kr_set:
            price = float(round(rng.uniform(30000, 200000), 2))
        else:
            price = float(round(rng.uniform(50, 500), 2))
        fee = round(price * quantity * 0.00015, 2)  # 약 1.5bp 수수료
        rows.append({
            "trade_date": trade_date,
            "ticker": ticker,
            "name": name,
            "side": side,
            "quantity": quantity,
            "price": price,
            "fee": fee,
        })
    df = (
        pd.DataFrame(rows)
        .sort_values("trade_date", kind="mergesort")
        .reset_index(drop=True)
    )

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_trades.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (거래내역 {n_trades}건, 생성: {end_date})\n")
        f.write("# trade_history_mode 시연용 — buy/sell 시계열\n")
        df.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--variant",
        choices=[
            "full", "kr_basic", "trades",
            "conservative", "balanced", "aggressive",
            "personas", "all",
        ],
        default="full",
    )
    p.add_argument("--date", default="20260508", help="기준일 YYYYMMDD")
    args = p.parse_args()

    _check_env()
    if args.variant in ("full", "all"):
        generate_full(args.date)
    if args.variant in ("kr_basic", "all"):
        generate_kr_basic(args.date)
    if args.variant in ("trades", "all"):
        generate_trades(args.date)
    if args.variant in ("conservative", "personas", "all"):
        generate_persona("conservative", args.date)
    if args.variant in ("balanced", "personas", "all"):
        generate_persona("balanced", args.date)
    if args.variant in ("aggressive", "personas", "all"):
        generate_persona("aggressive", args.date)


if __name__ == "__main__":
    main()
