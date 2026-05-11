"""price_provider 테스트.

네트워크 호출이 들어가는 통합 테스트는 키 환경에 따라 skip.
fallback/캐시/에러처리는 monkeypatch 로 결정론적 검증.
"""
from __future__ import annotations

import os

import pandas as pd
import pytest

from src.utils import price_provider


@pytest.fixture(autouse=True)
def _clear_cache():
    """각 테스트 시작 전 캐시 무효화 (격리)."""
    price_provider.clear_cache()
    yield


class TestUnitFallback:
    """네트워크 격리 단위 테스트 (항상 실행)."""

    def test_fallback_on_kr_network_error(self, monkeypatch):
        """KR fetch 가 예외 던지면 fallback 반환."""
        def fail(*a, **kw):
            raise ConnectionError("offline")
        monkeypatch.setattr(price_provider, "_fetch_kr_price", fail)
        result = price_provider.get_current_price(
            "005930", market="KR", fallback=999.0
        )
        assert result == 999.0

    def test_fallback_on_us_network_error(self, monkeypatch):
        """US fetch 가 예외 던지면 fallback 반환."""
        def fail(*a, **kw):
            raise RuntimeError("yfinance down")
        monkeypatch.setattr(price_provider, "_fetch_us_price", fail)
        assert price_provider.get_current_price(
            "SPY", market="US", fallback=500.0
        ) == 500.0

    def test_none_when_no_fallback_and_failure(self, monkeypatch):
        """fallback 없으면 None."""
        monkeypatch.setattr(price_provider, "_fetch_us_price",
                            lambda t: (_ for _ in ()).throw(RuntimeError("x")))
        assert price_provider.get_current_price("SPY", market="US") is None

    def test_cache_hit_skips_fetch(self, monkeypatch):
        """동일 (ticker, market) 두 번째 호출은 fetch 스킵."""
        calls = {"n": 0}
        def fake(t):
            calls["n"] += 1
            return 100.0
        monkeypatch.setattr(price_provider, "_fetch_kr_price", fake)
        price_provider.get_current_price("005930", market="KR")
        price_provider.get_current_price("005930", market="KR")
        assert calls["n"] == 1, f"캐시 미적용 — fetch {calls['n']}회 호출됨"

    def test_unknown_ticker_returns_fallback(self, monkeypatch):
        """fetch 가 None 반환(미존재) → fallback."""
        monkeypatch.setattr(price_provider, "_fetch_us_price", lambda t: None)
        assert price_provider.get_current_price(
            "ZZZZZ", market="US", fallback=42.0
        ) == 42.0

    def test_routes_kr_to_kr_fetcher(self, monkeypatch):
        """market='KR' 은 KR fetcher 만 호출."""
        kr_called = []
        us_called = []
        monkeypatch.setattr(price_provider, "_fetch_kr_price",
                            lambda t: kr_called.append(t) or 50000.0)
        monkeypatch.setattr(price_provider, "_fetch_us_price",
                            lambda t: us_called.append(t) or 100.0)
        price_provider.get_current_price("005930", market="KR")
        assert kr_called == ["005930"] and us_called == []


class TestOhlcvCacheSharing:
    """Spec-3 보강 — get_ohlcv 캐시가 5분 TTL 로 공유되는지 확인."""

    def _fake_kr_df(self, last_close: float = 70000.0) -> pd.DataFrame:
        """KR pykrx 응답 모사 — 표준 컬럼."""
        dates = pd.date_range("2026-01-01", periods=20, freq="B")
        return pd.DataFrame({
            "date": dates,
            "open": [last_close - 100] * 20,
            "high": [last_close + 200] * 20,
            "low": [last_close - 300] * 20,
            "close": [last_close] * 19 + [last_close + 50],
            "volume": [1_000_000] * 20,
        })

    def test_get_ohlcv_returns_truncated_by_days(self, monkeypatch):
        """get_ohlcv(days=5) 는 마지막 5영업일만 반환."""
        full_df = self._fake_kr_df()
        monkeypatch.setattr(
            price_provider, "_fetch_kr_ohlcv", lambda t, days: full_df
        )

        out = price_provider.get_ohlcv("005930", market="KR", days=5)
        assert out is not None
        assert len(out) == 5
        # 마지막 행은 원본 마지막 close 와 동일
        assert out["close"].iloc[-1] == full_df["close"].iloc[-1]

    def test_get_ohlcv_cache_hit_skips_refetch(self, monkeypatch):
        """동일 (ticker, market) 두 번째 호출은 fetch 스킵 (캐시 hit)."""
        calls = {"n": 0}

        def fake(ticker, days):
            calls["n"] += 1
            return self._fake_kr_df()

        monkeypatch.setattr(price_provider, "_fetch_kr_ohlcv", fake)

        price_provider.get_ohlcv("005930", market="KR", days=30)
        price_provider.get_ohlcv("005930", market="KR", days=180)
        # 두 번째 호출은 days 가 달라도 같은 (ticker, market) 캐시 hit
        assert calls["n"] == 1, f"캐시 미적용 — fetch {calls['n']}회 호출됨"

    def test_clear_cache_invalidates_ohlcv_too(self, monkeypatch):
        """clear_cache() 가 price + OHLCV 캐시 둘 다 비워야 한다."""
        monkeypatch.setattr(
            price_provider, "_fetch_kr_ohlcv",
            lambda t, days: self._fake_kr_df(),
        )
        monkeypatch.setattr(price_provider, "_fetch_kr_price", lambda t: 70050.0)

        # 두 캐시에 모두 적재
        price_provider.get_current_price("005930", market="KR")
        price_provider.get_ohlcv("005930", market="KR", days=30)
        assert price_provider.cache_size() > 0
        assert price_provider.ohlcv_cache_size() > 0

        price_provider.clear_cache()
        assert price_provider.cache_size() == 0
        assert price_provider.ohlcv_cache_size() == 0

    def test_get_ohlcv_returns_none_on_fetch_error(self, monkeypatch):
        """fetch 가 예외 던지면 None 반환 (graceful)."""
        def fail(_t, _d):
            raise ConnectionError("offline")

        monkeypatch.setattr(price_provider, "_fetch_kr_ohlcv", fail)
        assert price_provider.get_ohlcv("005930", market="KR", days=30) is None

    def test_get_ohlcv_rejects_unknown_market(self):
        """market 이 KR/US 외면 None."""
        assert price_provider.get_ohlcv("XXX", market="JP") is None
        assert price_provider.get_ohlcv("", market="KR") is None


class TestIntegrationLive:
    """실 네트워크 통합 테스트 — 환경변수 RUN_LIVE=1 일 때만."""

    pytestmark = pytest.mark.skipif(
        os.environ.get("RUN_LIVE") != "1",
        reason="RUN_LIVE=1 미설정 (네트워크 의존)",
    )

    def test_kr_price_returns_positive_float(self):
        price = price_provider.get_current_price("005930", market="KR")
        assert isinstance(price, float) and price > 0

    def test_us_price_returns_positive_float(self):
        price = price_provider.get_current_price("SPY", market="US")
        assert isinstance(price, float) and price > 0

    def test_kr_ohlcv_returns_dataframe(self):
        df = price_provider.get_ohlcv("005930", market="KR", days=30)
        assert df is not None and not df.empty
        assert {"date", "open", "high", "low", "close", "volume"} <= set(df.columns)
        assert (df["close"] > 0).all()
