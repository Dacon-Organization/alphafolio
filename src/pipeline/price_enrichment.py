"""보유 종목 실시간 시세 주입 (fetch-and-join).

설계 결정 (Spec-3 보강):
- CSV/샘플/직접입력 3개 경로의 합류 지점에서 단일 책임으로 시세를 채운다
- KR/US 의 사용자 입력 current_price 는 무시·재채움 (오래된 값 방지)
- 멀티자산(_PREPRICED_MARKETS): 라이브 우선(코인=Upbit 무료 API), 실패 시
  입력 current_price 를 신뢰(source=preset), 그래도 없으면 avg 폴백
- price_provider 의 5분 TTL 캐시를 그대로 활용 (이중 캐싱 금지)
- 행 단위 try/except — 한 종목 실패가 전체 분석을 깨지 않게 격리
- streamlit 컨텍스트 없이도 호출 가능 (단위테스트 친화)

API:
    enrich_with_live_prices(df, *, force_refresh=False) -> pd.DataFrame
"""
from __future__ import annotations

import pandas as pd

from src.pipeline import skills_trace as _trace  # noqa: F401  (skill 추적 유지)
from src.pipeline.skills_trace import uses_skill
from src.utils import price_provider

# enrich 가 책임지는 출력 컬럼
_ENRICHED_COLS = ("current_price", "price_source")

# enrich 가 필요로 하는 입력 컬럼 (하나라도 빠지면 row skip)
_REQUIRED_INPUT_COLS = ("ticker", "market", "avg_price")

# 멀티자산 확장(PoC): 라이브 시세 제공자(KRX/yfinance)가 커버하지 않는 자산군.
# 이 시장은 외부 조회를 건너뛰고 CSV/입력의 current_price 를 신뢰한다(source="preset").
# 'Skills.md(문서)만 추가하면 확장'을 데이터 경로에서도 실증하는 연결 지점.
# 규칙: skills/analysis/asset-classes.md
_PREPRICED_MARKETS = {"CRYPTO", "BOND"}


def _notify_failures(failed: int) -> None:
    """실패 건수가 있으면 streamlit toast — streamlit 미설치/미컨텍스트 시 silent."""
    if failed <= 0:
        return
    try:  # streamlit 컨텍스트가 없을 수도 있음 (단위테스트 등)
        import streamlit as st

        st.toast(
            f"시세 조회 실패 {failed}건 — 매수가로 대체했습니다",
            icon="⚠️",
        )
    except Exception:  # pragma: no cover — streamlit 미사용 환경
        pass


def _coerce_ticker(raw: object, market: str) -> str:
    """ticker 를 string 으로 정규화. KR 6자리 코드는 zfill 보정."""
    if raw is None or (isinstance(raw, float) and pd.isna(raw)):
        return ""
    s = str(raw).strip()
    if market == "KR" and s.isdigit() and len(s) < 6:
        s = s.zfill(6)
    return s


@uses_skill("analysis/basic-metrics")
def enrich_with_live_prices(
    df: pd.DataFrame,
    *,
    force_refresh: bool = False,
) -> pd.DataFrame:
    """보유 종목 DataFrame 에 실시간 current_price 를 주입한다.

    Args:
        df: parser/manual_entry 가 만든 표준 스키마 DataFrame.
            필요 컬럼: ticker, market, avg_price (셋 중 하나라도 없으면
            해당 row 는 enrich skip — 기존 값/NaN 유지).
        force_refresh: True 면 price_provider 의 모듈 캐시를 비우고 재조회.
            사이드바 "🔄 시세 새로고침" 버튼이 set 함.

    Returns:
        새 DataFrame. KR/US 의 입력 current_price 는 무시·재채움.
        price_source 컬럼 추가:
          - "live"     : 외부 API 조회 성공 (KR/US/코인=Upbit)
          - "preset"   : 멀티자산(코인·채권) 라이브 실패 → 입력 current_price 사용
          - "fallback" : 조회 실패 + preset 없음 → avg_price 로 대체

    Notes:
        - 빈 df / 필수 컬럼 부재 시: 그대로 반환 (방어적)
        - 단일 종목 fetch 가 raise 해도 다른 종목은 정상 처리
    """
    out = df.copy()

    # 빈 df / holdings 형태가 아닌 입력 (예: trade_history_mode) → 그대로 pass
    if out.empty:
        return out
    if not all(c in out.columns for c in _REQUIRED_INPUT_COLS):
        return out

    if force_refresh:
        price_provider.clear_cache()

    # 멀티자산: 라이브 미지원 자산군은 입력 current_price 를 신뢰하므로 drop 전에 보존.
    provided_price = (
        out["current_price"] if "current_price" in out.columns else None
    )

    # 사용자/샘플이 넣은 값은 신뢰하지 않는다 — 무조건 drop 후 재채움
    # (단, _PREPRICED_MARKETS 자산군은 위에서 보존한 값을 그대로 사용)
    for col in _ENRICHED_COLS:
        if col in out.columns:
            out = out.drop(columns=col)

    prices: list[float | None] = []
    sources: list[str] = []
    failed = 0

    for idx, row in out.iterrows():
        market = row.get("market")
        avg_price = row.get("avg_price")
        ticker = _coerce_ticker(row.get("ticker"), market if isinstance(market, str) else "")

        # 입력 결측 → skip (NaN + unknown)
        if not ticker or not isinstance(market, str) or pd.isna(avg_price):
            prices.append(None)
            sources.append("unknown")
            continue

        # 1) 라이브 시세 우선 (KR·US·CRYPTO). 코인은 Upbit 무료 API.
        try:
            fetched = price_provider.get_current_price(
                ticker,
                market=market,
                fallback=None,  # 폴백은 아래에서 직접 구분 표시
            )
        except Exception:  # pragma: no cover — get_current_price 자체가 이미 try
            fetched = None

        if fetched is not None:
            prices.append(float(fetched))
            sources.append("live")
            continue

        # 2) 라이브 실패 — preset 자산군(코인·채권)은 입력 current_price 를 신뢰.
        #    (KR/US 는 stale 방지 정책상 입력값을 쓰지 않고 avg 로 폴백)
        if market in _PREPRICED_MARKETS and provided_price is not None:
            pv = provided_price.loc[idx]
            if pv is not None and not pd.isna(pv):
                prices.append(float(pv))
                sources.append("preset")
                continue

        # 3) 최종 폴백 — 매수가
        prices.append(float(avg_price))
        sources.append("fallback")
        failed += 1

    out["current_price"] = prices
    out["price_source"] = sources

    _notify_failures(failed)
    return out
