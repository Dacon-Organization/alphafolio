"""price_enrichment 단위 테스트.

- 네트워크 의존성 0 (monkeypatch on price_provider._fetch_*)
- toast 호출은 streamlit context 없을 때 silent 하므로 그대로 호출 가능
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.pipeline.price_enrichment import enrich_with_live_prices
from src.utils import price_provider


@pytest.fixture(autouse=True)
def _clear_cache():
    """각 테스트 시작 전 price_provider 캐시 무효화 (격리)."""
    price_provider.clear_cache()
    yield
    price_provider.clear_cache()


def _kr_us_holdings(*, with_current_price: bool = False) -> pd.DataFrame:
    """KR 1종목 + US 1종목 holdings 입력 픽스처."""
    rows = [
        {
            "ticker": "005930",
            "name": "삼성전자",
            "market": "KR",
            "quantity": 10,
            "avg_price": 50000.0,
        },
        {
            "ticker": "SPY",
            "name": "SPDR S&P 500",
            "market": "US",
            "quantity": 5,
            "avg_price": 400.0,
        },
    ]
    if with_current_price:
        # 사용자가 (오래된) 값을 넣은 시나리오
        rows[0]["current_price"] = 99999.0
        rows[1]["current_price"] = 99999.0
    return pd.DataFrame(rows)


def test_fills_missing_current_price(monkeypatch):
    """입력에 current_price 컬럼이 없어도 live 시세로 채워야 한다."""
    monkeypatch.setattr(price_provider, "_fetch_kr_price", lambda t: 60000.0)
    monkeypatch.setattr(price_provider, "_fetch_us_price", lambda t: 450.0)

    df = _kr_us_holdings(with_current_price=False)
    assert "current_price" not in df.columns

    out = enrich_with_live_prices(df)

    assert list(out["current_price"]) == [60000.0, 450.0]
    assert list(out["price_source"]) == ["live", "live"]


def test_drops_user_provided_current_price(monkeypatch):
    """사용자가 넣은 current_price 는 신뢰하지 않고 무조건 재채움."""
    monkeypatch.setattr(price_provider, "_fetch_kr_price", lambda t: 60000.0)
    monkeypatch.setattr(price_provider, "_fetch_us_price", lambda t: 450.0)

    df = _kr_us_holdings(with_current_price=True)
    assert df["current_price"].tolist() == [99999.0, 99999.0]

    out = enrich_with_live_prices(df)

    # 사용자 입력 9999 가 아니라 fetcher 가 준 60000 / 450 이 들어가야 한다
    assert list(out["current_price"]) == [60000.0, 450.0]
    assert (out["current_price"] != 99999.0).all()


def test_fallback_to_avg_price_on_failure(monkeypatch):
    """fetch 가 None/실패면 avg_price 로 대체하고 price_source='fallback'."""
    monkeypatch.setattr(price_provider, "_fetch_kr_price", lambda t: None)
    monkeypatch.setattr(price_provider, "_fetch_us_price", lambda t: None)

    df = _kr_us_holdings()
    out = enrich_with_live_prices(df)

    assert list(out["current_price"]) == [50000.0, 400.0]  # = avg_price
    assert list(out["price_source"]) == ["fallback", "fallback"]


def test_partial_failure_isolation(monkeypatch):
    """3종목 중 1개만 실패해도 나머지는 정상 처리."""
    def kr_fail(_t):
        raise ConnectionError("offline")

    monkeypatch.setattr(price_provider, "_fetch_kr_price", kr_fail)
    monkeypatch.setattr(price_provider, "_fetch_us_price", lambda t: 450.0)

    df = pd.DataFrame([
        {"ticker": "005930", "market": "KR", "quantity": 10, "avg_price": 50000.0},
        {"ticker": "SPY", "market": "US", "quantity": 5, "avg_price": 400.0},
        {"ticker": "QQQ", "market": "US", "quantity": 3, "avg_price": 350.0},
    ])
    out = enrich_with_live_prices(df)

    assert out.loc[0, "price_source"] == "fallback"
    assert out.loc[0, "current_price"] == 50000.0  # avg_price
    assert out.loc[1, "price_source"] == "live"
    assert out.loc[1, "current_price"] == 450.0
    assert out.loc[2, "price_source"] == "live"
    assert out.loc[2, "current_price"] == 450.0


def test_force_refresh_clears_cache(monkeypatch):
    """force_refresh=True 면 캐시 비우고 재조회."""
    calls = {"n": 0}

    def fake(_t):
        calls["n"] += 1
        return 60000.0

    monkeypatch.setattr(price_provider, "_fetch_kr_price", fake)

    df = pd.DataFrame([
        {"ticker": "005930", "market": "KR", "quantity": 10, "avg_price": 50000.0}
    ])

    # 1회 호출 — 캐시에 저장
    enrich_with_live_prices(df)
    # 2회 호출 (force_refresh=False) — 캐시 hit, fetch 추가 없음
    enrich_with_live_prices(df, force_refresh=False)
    assert calls["n"] == 1, "캐시 hit 미동작 — fetch 가 다시 호출됨"

    # 3회 호출 (force_refresh=True) — 캐시 비우고 fetch 다시 호출
    enrich_with_live_prices(df, force_refresh=True)
    assert calls["n"] == 2, "force_refresh 가 캐시를 비우지 않음"


def test_empty_df_returns_empty(monkeypatch):
    """빈 DataFrame 은 그대로 반환 (방어적)."""
    out = enrich_with_live_prices(pd.DataFrame())
    assert out.empty


def test_missing_required_columns_passthrough(monkeypatch):
    """ticker/market/avg_price 중 하나라도 빠지면 그대로 반환.

    trade_history_mode 처럼 holdings 형태가 아닌 입력 보호.
    """
    monkeypatch.setattr(
        price_provider,
        "_fetch_kr_price",
        lambda t: pytest.fail("enrich가 호출되면 안 됨"),
    )

    # market 컬럼 없음
    df = pd.DataFrame([
        {"ticker": "005930", "quantity": 10, "avg_price": 50000.0}
    ])
    out = enrich_with_live_prices(df)
    assert "current_price" not in out.columns
    assert "price_source" not in out.columns


# ─── 멀티자산: 코인 실데이터(Upbit) 연동 ──────────────────────────

def _crypto_holdings(*, with_current_price: bool = True) -> pd.DataFrame:
    rows = [
        {"ticker": "BTC", "name": "비트코인", "market": "CRYPTO",
         "quantity": 0.15, "avg_price": 88000000.0},
        {"ticker": "ETH", "name": "이더리움", "market": "CRYPTO",
         "quantity": 12, "avg_price": 2700000.0},
    ]
    if with_current_price:
        rows[0]["current_price"] = 95000000.0  # 데모 스냅샷
        rows[1]["current_price"] = 2500000.0
    return pd.DataFrame(rows)


def test_crypto_live_via_upbit(monkeypatch):
    """CRYPTO 는 Upbit 라이브 시세를 우선 사용(source='live')."""
    prices = {"BTC": 94000000.0, "ETH": 2450000.0}
    monkeypatch.setattr(
        price_provider, "_fetch_crypto_price", lambda t: prices[t]
    )
    out = enrich_with_live_prices(_crypto_holdings())
    assert list(out["price_source"]) == ["live", "live"]
    assert list(out["current_price"]) == [94000000.0, 2450000.0]


def test_crypto_preset_fallback_when_offline(monkeypatch):
    """라이브 실패 시 입력 current_price 를 신뢰(source='preset')."""
    monkeypatch.setattr(price_provider, "_fetch_crypto_price", lambda t: None)
    out = enrich_with_live_prices(_crypto_holdings(with_current_price=True))
    assert list(out["price_source"]) == ["preset", "preset"]
    assert list(out["current_price"]) == [95000000.0, 2500000.0]


def test_crypto_avg_fallback_when_no_preset(monkeypatch):
    """라이브 실패 + current_price 부재면 avg_price 폴백(source='fallback')."""
    monkeypatch.setattr(price_provider, "_fetch_crypto_price", lambda t: None)
    out = enrich_with_live_prices(_crypto_holdings(with_current_price=False))
    assert list(out["price_source"]) == ["fallback", "fallback"]
    assert list(out["current_price"]) == [88000000.0, 2700000.0]  # = avg_price
