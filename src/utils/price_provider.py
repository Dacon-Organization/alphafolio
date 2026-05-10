"""통합 가격 어댑터 — pykrx (KR) + yfinance (US) + ttl 캐시 + 폴백.

설계:
- 외부 호출은 모두 try 블록으로 감싸 fallback 으로 graceful 회복
- (ticker, market) 5분 ttl 캐시 — Streamlit rerun 시 폭주 방지
- pykrx/yfinance 미설치 환경에서도 import 자체는 OK (지연 import)

API:
    get_current_price(ticker, market, *, fallback=None) -> float | None

테스트는 monkeypatch 로 _fetch_* 를 결정론적으로 바꿔 검증한다.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Optional

# (ticker, market) → (price, fetched_at_epoch)
_CACHE: dict[tuple[str, str], tuple[float, float]] = {}
_TTL_SECONDS = 300  # 5분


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

    market 은 'KR' 또는 'US' 만 인식. 그 외는 fallback 반환.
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
        else:
            price = None
    except Exception:
        return fallback

    if price is None:
        return fallback
    _CACHE[key] = (price, time.time())
    return price


def clear_cache() -> None:
    """테스트·사이드바 새로고침용."""
    _CACHE.clear()


def cache_size() -> int:
    return len(_CACHE)
