"""종목 직접 입력 폼 — Spec-1 Task 9.

ticker_master 자동완성 + price_provider 실시간 가격 조회를 결합한 입력 위젯.
사용자가 한 번에 1종목씩 추가 → 최종 holdings DataFrame 으로 분석에 투입.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Optional

import pandas as pd
import streamlit as st

from src.pipeline.ticker_master import search
from src.utils.price_provider import get_current_price


@dataclass
class ManualEntry:
    """1종목 입력 단위."""

    ticker: str
    name: str
    market: str
    sector: str
    currency: str
    quantity: int
    avg_price: float
    current_price: float


# ── 순수 로직 (UI 없이 단위 테스트 가능) ────────────────────────────


def build_holdings_df(entries: list[ManualEntry]) -> pd.DataFrame:
    """ManualEntry 리스트 → 표준 holdings DataFrame.

    빈 리스트 → 빈 DataFrame (컬럼 없음).
    중복 ticker 는 그대로 보존 (사용자 의도).
    """
    if not entries:
        return pd.DataFrame()
    return pd.DataFrame([asdict(e) for e in entries])


def add_entry(
    entries: list[ManualEntry],
    *,
    ticker: str,
    name: str,
    market: str,
    sector: str,
    currency: str,
    quantity: int,
    avg_price: float,
    current_price: float,
) -> list[ManualEntry]:
    """엔트리 추가 — 순수 함수 (테스트 친화)."""
    new = ManualEntry(
        ticker=str(ticker).strip(),
        name=str(name).strip(),
        market=market,
        sector=sector or "",
        currency=currency,
        quantity=int(quantity),
        avg_price=float(avg_price),
        current_price=float(current_price),
    )
    return [*entries, new]


def remove_entry(entries: list[ManualEntry], index: int) -> list[ManualEntry]:
    """index 위치 엔트리 제거. 범위 밖이면 그대로 반환."""
    if 0 <= index < len(entries):
        return [e for i, e in enumerate(entries) if i != index]
    return entries


# ── Streamlit UI ────────────────────────────────────────────────


MAX_ENTRIES = 30


def _autocomplete_ui() -> Optional[dict]:
    """검색 입력 → search() 결과 셀렉트박스 → 선택된 row dict 반환."""
    query = st.text_input(
        "종목 검색 (티커 또는 종목명)",
        key="manual_search",
        placeholder="예: 삼성전자, 005930, SPY",
    )
    if not query or len(query.strip()) < 2:
        st.caption("2자 이상 입력하면 자동완성됩니다.")
        return None
    try:
        candidates = search(query, limit=8)
    except FileNotFoundError as e:
        st.error(f"종목 마스터 미빌드: {e}")
        return None
    if not candidates:
        st.caption("일치하는 종목이 없습니다.")
        return None
    labels = {
        f"{c['name']} ({c['ticker']}, {c['market']})": c for c in candidates
    }
    pick = st.selectbox(
        "종목 선택",
        options=list(labels.keys()),
        key="manual_pick",
    )
    return labels[pick]


def render_manual_entry() -> Optional[pd.DataFrame]:
    """폼 렌더 + "🚀 분석 시작" 클릭 시 holdings DataFrame 반환."""
    if "manual_entries" not in st.session_state:
        st.session_state.manual_entries = []

    entries: list[ManualEntry] = st.session_state.manual_entries
    st.subheader(f"✏️ 직접 입력 ({len(entries)}/{MAX_ENTRIES})")

    if len(entries) >= MAX_ENTRIES:
        st.warning(
            f"한 번에 분석 가능한 최대 종목 수({MAX_ENTRIES})에 도달했습니다."
        )
    else:
        meta = _autocomplete_ui()
        if meta:
            col_q, col_p = st.columns(2)
            quantity = col_q.number_input(
                "수량", min_value=1, value=10, key="manual_qty"
            )
            avg_price = col_p.number_input(
                "매수가", min_value=0.0, value=0.0, key="manual_avg",
                format="%.2f",
            )
            auto_price = st.checkbox(
                "현재가 자동 조회 (시세 API)",
                value=True, key="manual_auto",
            )
            manual_price = 0.0
            if not auto_price:
                manual_price = st.number_input(
                    "현재가 (수동)",
                    min_value=0.0, value=avg_price,
                    key="manual_cur", format="%.2f",
                )

            if st.button("➕ 추가", use_container_width=True):
                if auto_price:
                    with st.spinner("📡 시세 조회 중…"):
                        cur = get_current_price(
                            meta["ticker"], meta["market"],
                            fallback=avg_price or manual_price,
                        )
                else:
                    cur = manual_price or avg_price
                st.session_state.manual_entries = add_entry(
                    entries,
                    ticker=meta["ticker"],
                    name=meta["name"],
                    market=meta["market"],
                    sector=meta.get("sector") or "",
                    currency=meta["currency"],
                    quantity=int(quantity),
                    avg_price=float(avg_price),
                    current_price=float(cur or avg_price),
                )
                st.rerun()

    if entries:
        st.divider()
        st.markdown("**추가된 종목**")
        for i, e in enumerate(entries):
            c1, c2 = st.columns([5, 1])
            c1.markdown(
                f"`{e.ticker}` {e.name} — {e.quantity}주 "
                f"@ {e.avg_price:,.0f} → 현재가 {e.current_price:,.2f}"
            )
            if c2.button("✕", key=f"manual_del_{i}"):
                st.session_state.manual_entries = remove_entry(entries, i)
                st.rerun()

        c1, c2 = st.columns(2)
        if c1.button(
            "🚀 분석 시작", type="primary", use_container_width=True,
            key="manual_submit",
        ):
            return build_holdings_df(entries)
        if c2.button(
            "전체 지우기", use_container_width=True, key="manual_clear",
        ):
            st.session_state.manual_entries = []
            st.rerun()

    return None
