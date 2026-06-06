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
    """현재가 조회 — KR 은 네이버 금융, US 는 yfinance. 실패분은 누락.

    pykrx(KRX 데이터포털)는 2026년 현재 로그인을 요구해 빈 응답을 반환하므로
    KR 시세는 네이버 금융 모바일 API(src.utils.naver_finance)를 사용한다.
    """
    prices: dict[str, float] = {}
    # KR — 네이버 금융
    try:
        import sys
        sys.path.insert(0, str(ROOT))
        from src.utils import naver_finance as nf
        for ticker, _, _ in KR_TICKERS:
            try:
                snap = nf.get_snapshot(ticker)
                if snap and snap.get("price"):
                    prices[ticker] = float(snap["price"])
            except Exception:
                pass
    except Exception:
        pass
    # US — yfinance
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


# 가격 API 없을 때 fallback 기본가격 (2026-06 기준 실시세)
_FALLBACK_PRICES: dict[str, float] = {
    "005930": 349000,   # 삼성전자
    "000660": 2363000,  # SK하이닉스
    "035720": 42700,    # 카카오
    "035420": 271500,   # NAVER
    "051910": 363500,   # LG화학
    "005380": 750000,   # 현대차
    "SPY": 759.0,
    "QQQ": 746.0,
    "VTI": 374.0,
    "SCHD": 32.4,
}


def _resolve_prices() -> dict[str, float]:
    """실시간 시세 + fallback 병합한 완전한 현재가 dict."""
    prices = dict(_FALLBACK_PRICES)
    prices.update(_fetch_current_prices())
    return prices


def _round_price(price: float, is_kr: bool) -> float:
    """KR 은 정수(원), US 는 소수점 2자리."""
    return round(price, 0) if is_kr else round(price, 2)


def _build_holdings(rng: np.random.Generator) -> pd.DataFrame:
    """보유 종목 + 실시세 기반 매수가/수량.

    현재가의 78~112% 수준에서 avg_price 설정 → 현실적인 수익률(-11~+28%)
    구현 (수익·손실 종목 혼재). avg_price는 KRW 정수, USD 소수점 2자리.
    """
    prices = _resolve_prices()
    rows = []
    for ticker, name, sector in KR_TICKERS:
        cur = prices.get(ticker, 100000)
        ratio = float(rng.uniform(0.78, 1.12))
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(10, 200)),
            "avg_price": _round_price(cur * ratio, True),
        })
    for ticker, name, sector in US_TICKERS:
        cur = prices.get(ticker, 100.0)
        ratio = float(rng.uniform(0.78, 1.12))
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(5, 50)),
            "avg_price": _round_price(cur * ratio, False),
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
    prices = _resolve_prices()
    rows = []
    for ticker, name, _sector in KR_BASIC_TICKERS:
        cur = prices.get(ticker, 100000)
        ratio = float(rng.uniform(0.80, 1.10))
        rows.append({
            "ticker": ticker,
            "name": name,
            "quantity": int(rng.integers(10, 100)),
            "avg_price": _round_price(cur * ratio, True),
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
            # (ticker, name, sector, qty_range, ratio_range) — 보수형: 완만한 손익
            ("005930", "삼성전자", "반도체", (80, 120), (0.88, 1.08)),
            ("005380", "현대차", "자동차", (30, 60), (0.88, 1.08)),
        ],
        "us": [
            # SCHD: 배당 ETF, VTI: 전체 시장
            ("SCHD", "Schwab US Dividend ETF", "ETF", (40, 80), (0.90, 1.06)),
            ("VTI", "Vanguard Total Stock", "ETF", (20, 40), (0.90, 1.06)),
        ],
        "seed_offset": 3,
    },
    "balanced": {
        "label": "균형형 — KR/US 분산·섹터 다양",
        "description": (
            "성장과 안정의 혼합. KR 대형주 4종 + US 시장ETF 2종으로 섹터·국가 분산."
        ),
        "kr": [
            # 균형형: 수익·손실 혼재
            ("005930", "삼성전자", "반도체", (40, 60), (0.82, 1.12)),
            ("035420", "NAVER", "인터넷", (15, 25), (0.82, 1.12)),
            ("035720", "카카오", "인터넷", (60, 90), (0.82, 1.12)),
            ("051910", "LG화학", "화학", (8, 14), (0.82, 1.12)),
        ],
        "us": [
            ("SPY", "SPDR S&P 500 ETF", "ETF", (12, 20), (0.85, 1.10)),
            ("QQQ", "Invesco QQQ Trust", "ETF", (8, 16), (0.85, 1.10)),
        ],
        "seed_offset": 4,
    },
    "aggressive": {
        "label": "공격형 — 성장주·테크·집중",
        "description": (
            "변동성 감수. 반도체·인터넷 성장주 집중 + 성장 ETF QQQ. 종목수 적고 비중 큼."
        ),
        "kr": [
            # 공격형: 변동성 큼 — 손익 폭 넓게
            ("000660", "SK하이닉스", "반도체", (50, 80), (0.72, 1.20)),
            ("035720", "카카오", "인터넷", (150, 250), (0.72, 1.20)),
            ("035420", "NAVER", "인터넷", (25, 45), (0.72, 1.20)),
        ],
        "us": [
            ("QQQ", "Invesco QQQ Trust", "ETF", (25, 40), (0.78, 1.18)),
        ],
        "seed_offset": 5,
    },
}


def _build_persona_holdings(profile: dict) -> pd.DataFrame:
    """페르소나 프로필로부터 holdings DataFrame 생성.

    각 종목 튜플의 5번째 원소는 (lo_ratio, hi_ratio) — 현재가 대비 매수가
    비율. 실시세(_resolve_prices)에 곱해 현실적인 avg_price 를 만든다.
    """
    rng = np.random.default_rng(RANDOM_SEED + profile["seed_offset"])
    prices = _resolve_prices()
    rows = []
    for ticker, name, sector, (q_lo, q_hi), (r_lo, r_hi) in profile["kr"]:
        cur = prices.get(ticker, 100000)
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "KR",
            "sector": sector,
            "currency": "KRW",
            "quantity": int(rng.integers(q_lo, q_hi + 1)),
            "avg_price": _round_price(cur * float(rng.uniform(r_lo, r_hi)), True),
        })
    for ticker, name, sector, (q_lo, q_hi), (r_lo, r_hi) in profile["us"]:
        cur = prices.get(ticker, 100.0)
        rows.append({
            "ticker": ticker,
            "name": name,
            "market": "US",
            "sector": sector,
            "currency": "USD",
            "quantity": int(rng.integers(q_lo, q_hi + 1)),
            "avg_price": _round_price(cur * float(rng.uniform(r_lo, r_hi)), False),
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


def _typical_lot(price: float, is_kr: bool, rng: np.random.Generator) -> int:
    """가격대에 맞는 현실적 1회 매매 수량.

    비싼 종목(SK하이닉스 236만원)은 소량, 싼 종목(카카오 4만원)은 다량.
    대략 1회 거래대금 200만~1,500만원(KR) / $2k~$12k(US) 수준으로 환산.
    """
    budget = float(rng.uniform(2_000_000, 15_000_000)) if is_kr else float(rng.uniform(2000, 12000))
    qty = max(1, int(budget / max(price, 1)))
    return qty


def generate_trades(
    end_date: str = "20260508",
    n_trades: int = 36,
) -> Path:
    """sample_trades.csv — 현실적 매매일지 시계열.

    실시세 기준 가격(±8% 일중 변동) + 가격대에 맞는 수량으로 buy/sell 생성.
    종목별로 매도 누적이 매수 누적을 넘지 않도록 보장 → 일관된 거래 내역.
    trade_history_mode(실현손익·승률·매매패턴) 시연용.
    """
    rng = np.random.default_rng(RANDOM_SEED + 2)
    base = datetime.strptime(end_date, "%Y%m%d")
    prices = _resolve_prices()
    # 거래 활발한 종목 위주 (KR 5 + US 2)
    pool = [
        ("005930", "삼성전자", True), ("000660", "SK하이닉스", True),
        ("035720", "카카오", True), ("035420", "NAVER", True),
        ("005380", "현대차", True),
        ("QQQ", "Invesco QQQ Trust", False), ("SPY", "SPDR S&P 500 ETF", False),
    ]
    held: dict[str, int] = {t: 0 for t, _, _ in pool}

    # 날짜를 먼저 정렬 생성 → 시간순으로 처리해 "매수 전 매도" 모순 방지
    deltas = sorted((int(rng.integers(1, 180)) for _ in range(n_trades)), reverse=True)

    rows = []
    for delta_days in deltas:
        ticker, name, is_kr = pool[int(rng.integers(0, len(pool)))]
        trade_date = (base - timedelta(days=delta_days)).strftime("%Y-%m-%d")
        base_price = prices.get(ticker, 100000 if is_kr else 100.0)
        # 과거 거래일수록 약간 낮은 가격 + 일중 변동 ±8%
        drift = 1.0 - delta_days / 180 * 0.18  # 6개월 전 ~ -18%
        price = base_price * drift * float(rng.uniform(0.92, 1.08))
        price = _round_price(price, is_kr)

        # 해당 시점에 보유분이 있으면 32% 확률로 매도, 아니면 매수
        if held[ticker] > 0 and rng.random() < 0.32:
            side = "sell"
            quantity = int(rng.integers(1, held[ticker] + 1))
            held[ticker] -= quantity
        else:
            side = "buy"
            quantity = _typical_lot(price, is_kr, rng)
            held[ticker] += quantity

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
    df = pd.DataFrame(rows).reset_index(drop=True)

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_trades.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 샘플 (거래내역 {len(df)}건, 생성: {end_date})\n")
        f.write("# trade_history_mode 시연용 — 실시세 기반 buy/sell 시계열\n")
        df.to_csv(f, index=False)
    print(f"✅ {out}")
    return out


# ─────────────────────────────────────────────────────────────────
# 시계열·배당·매매일지 (A1 보강 — 데모 풀 시나리오)
#
# 모두 결정론적·오프라인 생성. Streamlit Cloud(키 없음)에서도 동일 산출.
# - sample_prices.csv     : 6개월 일별 종가(보유종목 + 벤치마크 2종), long 포맷
# - sample_dividends.csv  : 최근 6개월 배당 지급 내역(종목별 분기/반기/연 1회)
# - sample_journal.csv    : 매매일지 시드(근거·감정·메모·실현수익률)
# ─────────────────────────────────────────────────────────────────

TS_TRADING_DAYS = 126  # ~6개월 영업일

# 자산별 연환산 변동성 (GBM σ)
_TS_VOL: dict[str, float] = {
    "005930": 0.34, "000660": 0.42, "035720": 0.46, "035420": 0.40,
    "051910": 0.36, "005380": 0.30,
    "SPY": 0.15, "QQQ": 0.20, "VTI": 0.16, "SCHD": 0.13,
    "^KOSPI": 0.16, "^SP500": 0.14,
}

# 6개월 누적 추세(종가 끝점 대비 시작점) — 종목별 스토리 부여
_TS_TREND: dict[str, float] = {
    "005930": 0.18, "000660": 0.30, "035720": -0.12, "035420": 0.04,
    "051910": -0.07, "005380": 0.13,
    "SPY": 0.11, "QQQ": 0.15, "VTI": 0.10, "SCHD": 0.05,
    "^KOSPI": 0.09, "^SP500": 0.11,
}

# 벤치마크 끝점 수준 (지수 포인트)
_BENCH_END: dict[str, tuple[str, float]] = {
    "^KOSPI": ("코스피", 2680.0),
    "^SP500": ("S&P 500", 6010.0),
}

# 배당 스케줄: ticker → (연 지급횟수, 주당배당금 DPS, 통화, 시장)
# DPS 는 2026년 기준 현실값 근사. 카카오는 무배당이라 제외.
_DIV_SCHEDULE: dict[str, tuple[int, float, str, str]] = {
    "005930": (4, 361.0, "KRW", "KR"),     # 삼성전자 분기배당
    "000660": (1, 1500.0, "KRW", "KR"),    # SK하이닉스 연배당(반기 일부)
    "035420": (1, 1206.0, "KRW", "KR"),    # NAVER 연배당
    "051910": (1, 10000.0, "KRW", "KR"),   # LG화학 연배당
    "005380": (2, 6000.0, "KRW", "KR"),    # 현대차 중간+결산
    "SPY": (4, 1.75, "USD", "US"),
    "QQQ": (4, 0.70, "USD", "US"),
    "VTI": (4, 0.95, "USD", "US"),
    "SCHD": (4, 0.27, "USD", "US"),
}


def _gbm_path(end_price: float, trend: float, vol: float,
              n_days: int, rng: np.random.Generator) -> np.ndarray:
    """끝점이 end_price 로 고정되는 GBM 일별 종가 경로 생성.

    log 수익률 누적 경로를 만든 뒤 마지막 값으로 정규화해 끝점을 고정한다.
    이렇게 하면 모양(변동성·추세)은 랜덤이되 최종 종가는 현재가와 일치.
    """
    sigma_d = vol / np.sqrt(252.0)
    mu_d = np.log1p(trend) / n_days  # 6개월에 trend 만큼 상승하는 드리프트
    shocks = rng.normal(0.0, 1.0, n_days)
    log_ret = (mu_d - 0.5 * sigma_d ** 2) + sigma_d * shocks
    path = np.exp(np.cumsum(log_ret))  # 1 근처에서 시작
    start_price = end_price / path[-1]
    return start_price * path


def _business_days(end_date: str, n_days: int) -> pd.DatetimeIndex:
    """end_date 로 끝나는 n_days 영업일 인덱스."""
    end = pd.Timestamp(datetime.strptime(end_date, "%Y%m%d"))
    return pd.bdate_range(end=end, periods=n_days)


def generate_prices(end_date: str = "20260508") -> Path:
    """sample_prices.csv — 보유종목 10종 + 벤치마크 2종, 6개월 일별 종가(long)."""
    rng = np.random.default_rng(RANDOM_SEED + 10)
    dates = _business_days(end_date, TS_TRADING_DAYS)
    # 오프라인·결정론 보장 위해 fallback 가격을 끝점으로 사용(런타임은 실시세 재주입)
    prices = dict(_FALLBACK_PRICES)
    kr_set = {t for t, _, _ in KR_TICKERS}
    frames = []
    # 보유 종목
    for ticker, name, _sector in KR_TICKERS + US_TICKERS:
        is_kr = ticker in kr_set
        end_px = prices.get(ticker, 100000.0 if is_kr else 100.0)
        path = _gbm_path(end_px, _TS_TREND[ticker], _TS_VOL[ticker],
                         TS_TRADING_DAYS, rng)
        frames.append(pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "ticker": ticker,
            "name": name,
            "close": [_round_price(p, is_kr) for p in path],
        }))
    # 벤치마크
    for bt, (bname, bend) in _BENCH_END.items():
        path = _gbm_path(bend, _TS_TREND[bt], _TS_VOL[bt], TS_TRADING_DAYS, rng)
        frames.append(pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "ticker": bt,
            "name": bname,
            "close": [round(p, 2) for p in path],
        }))
    out_df = pd.concat(frames, ignore_index=True)

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_prices.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 시계열 샘플 (6개월 일별 종가, 생성: {end_date})\n")
        f.write("# long 포맷: date,ticker,name,close — 벤치마크 ^KOSPI/^SP500 포함\n")
        out_df.to_csv(f, index=False)
    print(f"✅ {out} ({len(out_df)}행)")
    return out


def _holdings_qty(end_date: str) -> dict[str, int]:
    """배당 금액 계산용 보유 수량 — 커밋된 sample_full.csv 우선, 없으면 재생성."""
    full = DATA_DIR / "sample_full.csv"
    if full.exists():
        df = pd.read_csv(full, comment="#", dtype=str)
        return {str(r["ticker"]): int(float(r["quantity"])) for _, r in df.iterrows()}
    rng = np.random.default_rng(RANDOM_SEED)
    hold = _build_holdings(rng)
    return {str(r["ticker"]): int(r["quantity"]) for _, r in hold.iterrows()}


def generate_dividends(end_date: str = "20260508") -> Path:
    """sample_dividends.csv — 최근 6개월 배당 지급 내역."""
    end = datetime.strptime(end_date, "%Y%m%d")
    start = end - timedelta(days=182)
    qty_map = _holdings_qty(end_date)
    name_map = {t: n for t, n, _ in KR_TICKERS + US_TICKERS}
    rows = []
    for ticker, (freq, dps, ccy, market) in _DIV_SCHEDULE.items():
        qty = qty_map.get(ticker, 0)
        if qty <= 0:
            continue
        # 지급일: 분기배당이면 분기말 근처, 연배당이면 1회. 윈도우 내 분만.
        interval = max(1, round(365 / freq))
        # 마지막 지급을 end 30일 전쯤으로 두고 역산
        pay = end - timedelta(days=25)
        for _ in range(freq):
            if pay >= start:
                amount = round(dps * qty, 2) if market == "US" else round(dps * qty)
                rows.append({
                    "pay_date": pay.strftime("%Y-%m-%d"),
                    "ticker": ticker,
                    "name": name_map.get(ticker, ticker),
                    "market": market,
                    "currency": ccy,
                    "dps": dps,
                    "quantity": qty,
                    "amount": amount,
                })
            pay = pay - timedelta(days=interval)
    df = pd.DataFrame(rows).sort_values("pay_date").reset_index(drop=True)

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_dividends.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 배당 샘플 (최근 6개월, 생성: {end_date})\n")
        f.write("# pay_date,ticker,name,market,currency,dps,quantity,amount\n")
        df.to_csv(f, index=False)
    print(f"✅ {out} ({len(df)}건)")
    return out


# 매매일지 시드용 근거·감정·메모 템플릿 (종목·매매방향별 그럴듯한 스토리)
_JOURNAL_TEMPLATES: dict[str, dict] = {
    "buy_good": {
        "reason": "📊 재무분석 기반", "emotion": "🧠 냉정·분석적", "result": "✅ 예상대로",
        "memos": [
            "분기 실적 서프라이즈 + 외국인 순매수 전환 확인 후 분할 매수.",
            "PER 업종 평균 하회 구간, 밸류에이션 매력 판단해 비중 확대.",
            "신규 수주·가이던스 상향 공시 확인 후 진입.",
        ],
    },
    "buy_fomo": {
        "reason": "😰 FOMO", "emotion": "🤑 욕심", "result": "❌ 예상과 반대",
        "memos": [
            "급등 뉴스 보고 추격 매수… 고점 근처였음. 다음엔 기다리자.",
            "커뮤니티 분위기에 휩쓸려 진입. 근거 부족했음.",
        ],
    },
    "sell_win": {
        "reason": "🔄 리밸런싱", "emotion": "🧠 냉정·분석적", "result": "✅ 예상대로",
        "memos": [
            "목표가 도달 + 비중 과다로 일부 차익 실현, 분산 회복.",
            "단기 과열 신호(RSI 70+) 보고 절반 익절.",
        ],
    },
    "sell_loss": {
        "reason": "😨 공포 매도", "emotion": "😱 공포", "result": "❌ 예상과 반대",
        "memos": [
            "지수 급락에 패닉 손절… 며칠 뒤 반등. 손절 룰 재정비 필요.",
            "악재 공시에 놀라 매도. 펀더멘털 훼손 아니었는데 과민반응.",
        ],
    },
    "sell_neutral": {
        "reason": "💡 업황 전망", "emotion": "😐 중립", "result": "📊 아직 판단 불가",
        "memos": [
            "업황 둔화 전망에 선제적 비중 축소.",
            "환율·금리 불확실성 헤지 차원 일부 정리.",
        ],
    },
}


def generate_journal(end_date: str = "20260508") -> Path:
    """sample_journal.csv — sample_trades.csv 기반 매매일지 시드.

    각 거래에 근거·감정·메모·결과를 부여. 매도는 실현수익률(return_pct) 포함.
    수익/손실 라벨은 trade price 대비 직전 평균 매수가 비교로 부여.
    """
    rng = np.random.default_rng(RANDOM_SEED + 11)
    trades_path = DATA_DIR / "sample_trades.csv"
    if not trades_path.exists():
        generate_trades(end_date)
    trades = pd.read_csv(trades_path, comment="#", dtype=str)
    trades["price"] = trades["price"].astype(float)
    trades["quantity"] = trades["quantity"].astype(float)

    # 종목별 가중평균 매수가 추적 → 매도 시 실현수익률 계산
    avg_cost: dict[str, float] = {}
    held: dict[str, float] = {}
    rows = []
    for _, t in trades.iterrows():
        tk, side, px, qty = t["ticker"], t["side"], t["price"], t["quantity"]
        if side == "buy":
            prev_q, prev_c = held.get(tk, 0.0), avg_cost.get(tk, px)
            new_q = prev_q + qty
            avg_cost[tk] = (prev_c * prev_q + px * qty) / new_q if new_q else px
            held[tk] = new_q
            kind = "buy_fomo" if rng.random() < 0.28 else "buy_good"
            ret = None
        else:  # sell
            cost = avg_cost.get(tk, px)
            ret = round((px / cost - 1) * 100, 1) if cost else 0.0
            held[tk] = max(0.0, held.get(tk, 0.0) - qty)
            if ret >= 3:
                kind = "sell_win"
            elif ret <= -3:
                kind = "sell_loss"
            else:
                kind = "sell_neutral"
        tpl = _JOURNAL_TEMPLATES[kind]
        rows.append({
            "date": t["trade_date"],
            "ticker": t["name"],  # 일지는 종목명 표기 (페이지 관례)
            "side": "매수" if side == "buy" else "매도",
            "price": px,
            "qty": int(qty),
            "return_pct": ret,
            "reason_tag": tpl["reason"],
            "emotion_tag": tpl["emotion"],
            "result_tag": tpl["result"],
            "memo": tpl["memos"][int(rng.integers(0, len(tpl["memos"])))],
        })
    # 너무 많으면 시연용으로 최근 18건만
    df = pd.DataFrame(rows).tail(18).reset_index(drop=True)

    DATA_DIR.mkdir(exist_ok=True)
    out = DATA_DIR / "sample_journal.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        f.write(f"# AlphaFolio 매매일지 시드 (생성: {end_date})\n")
        f.write("# date,ticker,side,price,qty,return_pct,reason_tag,emotion_tag,result_tag,memo\n")
        df.to_csv(f, index=False)
    print(f"✅ {out} ({len(df)}건)")
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--variant",
        choices=[
            "full", "kr_basic", "trades",
            "conservative", "balanced", "aggressive",
            "personas", "prices", "dividends", "journal", "demo", "all",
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
    # A1: 시계열·배당·매매일지 (데모 풀 시나리오)
    if args.variant in ("trades", "demo", "all"):
        generate_trades(args.date)  # journal 의 선행 의존(없으면 자동 생성)
    if args.variant in ("prices", "demo", "all"):
        generate_prices(args.date)
    if args.variant in ("dividends", "demo", "all"):
        generate_dividends(args.date)
    if args.variant in ("journal", "demo", "all"):
        generate_journal(args.date)


if __name__ == "__main__":
    main()
