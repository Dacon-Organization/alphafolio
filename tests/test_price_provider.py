"""price_provider 테스트.

네트워크 호출이 들어가는 통합 테스트는 키 환경에 따라 skip.
fallback/캐시/에러처리는 monkeypatch 로 결정론적 검증.
"""
from __future__ import annotations

import os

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
