"""통합 가격 어댑터 — pykrx (KR) + yfinance (US) + ttl 캐시 + 폴백.

설계:
- 외부 호출은 모두 try 블록으로 감싸 fallback 으로 graceful 회복
- (ticker, market) 5분 ttl 캐시 — Streamlit rerun 시 폭주 방지
- pykrx/yfinance 미설치 환경에서도 import 자체는 OK (지연 import)
- Spec-3 보강: OHLCV 캐시 추가 — 종목상세 가격 탭과 메인 테이블 현재가가
  같은 단일 진실원을 공유. clear_cache() 한 번에 둘 다 무효화.

API:
    get_current_price(ticker, market, *, fallback=None) -> float | None
    get_ohlcv(ticker, market, *, days=None) -> pd.DataFrame | None
    get_fundamentals(ticker, market) -> dict | None
        반환 keys: shares_outstanding, forward_pe, dividend_yield,
        return_on_equity, debt_to_equity, market_cap

테스트는 monkeypatch 로 _fetch_* 를 결정론적으로 바꿔 검증한다.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

# (ticker, market) → (price, fetched_at_epoch)
_CACHE: dict[tuple[str, str], tuple[float, float]] = {}
# (ticker, market) → (DataFrame[date,open,high,low,close,volume], fetched_at_epoch)
_OHLCV_CACHE: dict[tuple[str, str], tuple[pd.DataFrame, float]] = {}
# (ticker, market) → (fundamentals_dict, fetched_at_epoch)
_FUND_CACHE: dict[tuple[str, str], tuple[dict, float]] = {}
_TTL_SECONDS = 300  # 5분
_OHLCV_FETCH_DAYS = 400  # 1년+여유. 종목상세 가격 탭의 최장 기간(1Y) 커버.


def _fetch_kr_price(ticker: str) -> Optional[float]:
    """pykrx 로 최근 14일 OHLCV 의 마지막 종가."""
    from pykrx import stock  # 지연 import — 미설치 환경 대응

    end = datetime.now().strftime("%Y%m%d")
    start = (datetime.now() - timedelta(days=14)).strftime("%Y%m%d")
    df = stock.get_market_ohlcv_by_date(start, end, ticker)
    if df is None or df.empty:
        return None
    return float(df["종가"].iloc[-1])


def _fetch_us_price(ticker: str) -> Optional[float]:
    """yfinance fast_info.last_price."""
    import yfinance as yf  # 지연 import

    info = yf.Ticker(ticker).fast_info
    price = getattr(info, "last_price", None)
    if price is None or not (isinstance(price, (int, float)) and price > 0):
        return None
    return float(price)


def _fetch_crypto_price(ticker: str) -> Optional[float]:
    """Upbit 공개 시세 API 로 KRW 마켓 현재가. (무료·API 키 불필요)

    멀티자산 실데이터 연동(무료): https://api.upbit.com/v1/ticker?markets=KRW-BTC
    의 trade_price. 미상장/네트워크 실패 시 None → 호출자가 preset/avg 로 폴백.
    """
    import requests  # 지연 import

    sym = str(ticker).strip().upper()
    if not sym:
        return None
    market_code = sym if sym.startswith("KRW-") else f"KRW-{sym}"
    resp = requests.get(
        "https://api.upbit.com/v1/ticker",
        params={"markets": market_code},
        timeout=4,
    )
    if resp.status_code != 200:
        return None
    data = resp.json()
    if not isinstance(data, list) or not data:
        return None
    price = data[0].get("trade_price")
    if price is None or not (isinstance(price, (int, float)) and price > 0):
        return None
    return float(price)


def _fetch_kr_ohlcv(ticker: str, days: int) -> Optional[pd.DataFrame]:
    """pykrx 로 OHLCV days+여유 만큼 fetch → 표준 컬럼 DataFrame."""
    from pykrx import stock  # 지연 import

    end = datetime.now().strftime("%Y%m%d")
    start = (datetime.now() - timedelta(days=days + 30)).strftime("%Y%m%d")
    df = stock.get_market_ohlcv_by_date(start, end, str(ticker).zfill(6))
    if df is None or df.empty:
        return None
    out = pd.DataFrame({
        "date": df.index,
        "open": df["시가"].astype(float),
        "high": df["고가"].astype(float),
        "low": df["저가"].astype(float),
        "close": df["종가"].astype(float),
        "volume": df["거래량"].astype(float),
    }).reset_index(drop=True)
    return out


def _fetch_us_ohlcv(ticker: str, days: int) -> Optional[pd.DataFrame]:
    """yfinance Ticker.history days+여유 → 표준 컬럼 DataFrame."""
    import yfinance as yf  # 지연 import

    months = max(1, days // 30 + 1)
    df = yf.Ticker(ticker).history(period=f"{months}mo")
    if df is None or df.empty:
        return None
    out = pd.DataFrame({
        "date": df.index,
        "open": df["Open"].astype(float),
        "high": df["High"].astype(float),
        "low": df["Low"].astype(float),
        "close": df["Close"].astype(float),
        "volume": df["Volume"].astype(float),
    }).reset_index(drop=True)
    return out


def _fetch_yfinance_fundamentals(yf_ticker: str) -> Optional[dict]:
    """yfinance Ticker.info 에서 펀더멘털 6개 키만 추출.

    KR 종목은 '<6자리>.KS' 형식으로 전달해야 한다.
    yfinance 미설치 / 응답 부재 시 None.
    """
    import yfinance as yf  # 지연 import

    info = yf.Ticker(yf_ticker).info or {}
    if not info:
        return None
    return {
        "shares_outstanding": info.get("sharesOutstanding"),
        "forward_pe": info.get("forwardPE"),
        "trailing_pe": info.get("trailingPE"),
        "dividend_yield": info.get("dividendYield"),
        "return_on_equity": info.get("returnOnEquity"),
        "debt_to_equity": info.get("debtToEquity"),
        "market_cap": info.get("marketCap"),
    }


def get_current_price(
    ticker: str,
    market: str,
    *,
    fallback: Optional[float] = None,
) -> Optional[float]:
    """현재가 조회 (캐시 + 폴백).

    - 캐시 hit (<5분): 즉시 반환 (~µs)
    - 캐시 miss: market 별 fetcher 호출 (~1~3초)
    - 실패 (네트워크/티커 미존재): fallback 반환 (없으면 None)

    market 은 'KR'·'US'·'CRYPTO' 를 인식. 그 외는 fallback 반환.
    """
    if not ticker:
        return fallback
    key = (ticker, market)
    cached = _CACHE.get(key)
    if cached and time.time() - cached[1] < _TTL_SECONDS:
        return cached[0]

    try:
        if market == "KR":
            price = _fetch_kr_price(ticker)
        elif market == "US":
            price = _fetch_us_price(ticker)
        elif market == "CRYPTO":
            price = _fetch_crypto_price(ticker)  # Upbit (무료·키 불필요)
        else:
            price = None
    except Exception:
        return fallback

    if price is None:
        return fallback
    _CACHE[key] = (price, time.time())
    return price


def get_ohlcv(
    ticker: str,
    market: str,
    *,
    days: Optional[int] = None,
) -> Optional[pd.DataFrame]:
    """OHLCV DataFrame 조회 (캐시 + 폴백).

    Spec-3 보강 — 종목상세 가격 탭과 enrich 의 현재가가 동일 캐시 원본을
    공유하도록 한 단일 진실원. 1년+여유분(_OHLCV_FETCH_DAYS) 을 한 번
    fetch 후 5분 캐시. 호출자는 days 로 tail 만 받는다.

    Args:
        ticker: 종목 코드
        market: 'KR' | 'US'
        days: 반환할 마지막 N영업일. None 이면 캐시 전체.

    Returns:
        date/open/high/low/close/volume 컬럼 DataFrame. 실패 시 None.
    """
    if not ticker or market not in ("KR", "US"):
        return None
    key = (ticker, market)
    cached = _OHLCV_CACHE.get(key)
    if cached and time.time() - cached[1] < _TTL_SECONDS:
        df = cached[0]
    else:
        try:
            if market == "KR":
                df = _fetch_kr_ohlcv(ticker, _OHLCV_FETCH_DAYS)
            else:
                df = _fetch_us_ohlcv(ticker, _OHLCV_FETCH_DAYS)
        except Exception:
            return None
        if df is None or df.empty:
            return None
        _OHLCV_CACHE[key] = (df, time.time())

    if days is None:
        return df.copy()
    return df.tail(days).reset_index(drop=True)


def get_fundamentals(ticker: str, market: str) -> Optional[dict]:
    """yfinance Ticker.info 기반 펀더멘털 조회 (캐시).

    Spec-3 보강 — KR 종목 PER/PBR N/A 버그 해결을 위해 신설. DART finstate
    는 발행주식수를 반환하지 않으므로(`stockTotqyStatus` 별도 호출 필요),
    더 안정적인 yfinance.info 의 sharesOutstanding 를 단일 진실원으로 채택.

    Args:
        ticker: KR 6자리 코드 또는 US 심볼
        market: 'KR' | 'US'

    Returns:
        dict | None — shares_outstanding / forward_pe / trailing_pe /
        dividend_yield / return_on_equity / debt_to_equity / market_cap.
        일부 키는 None 일 수 있다 (yfinance 응답 누락 시).
    """
    if not ticker or market not in ("KR", "US"):
        return None
    key = (ticker, market)
    cached = _FUND_CACHE.get(key)
    if cached and time.time() - cached[1] < _TTL_SECONDS:
        return dict(cached[0])

    # KR 종목은 yfinance 에서 ".KS" suffix 로 조회
    yf_ticker = f"{str(ticker).zfill(6)}.KS" if market == "KR" else ticker
    try:
        fund = _fetch_yfinance_fundamentals(yf_ticker)
    except Exception:
        return None
    if not fund:
        return None
    _FUND_CACHE[key] = (fund, time.time())
    return dict(fund)


def clear_cache() -> None:
    """테스트·사이드바 새로고침용. price + OHLCV + fundamentals 모두 비움."""
    _CACHE.clear()
    _OHLCV_CACHE.clear()
    _FUND_CACHE.clear()


def cache_size() -> int:
    """price 캐시 항목 수. (OHLCV 캐시는 ohlcv_cache_size 사용)"""
    return len(_CACHE)


def ohlcv_cache_size() -> int:
    return len(_OHLCV_CACHE)


def fund_cache_size() -> int:
    return len(_FUND_CACHE)
