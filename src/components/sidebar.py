"""공통 사이드바 — 입력 모드 라디오(홈 전용), 데이터 현황, 필터.

스펙: docs/phase4_dashboard_design.md §2 + docs/DESIGN.md
- Spec-1 Task 10: 입력 모드 3종 (파일 업로드 / 샘플 / 직접 입력) 라디오 통합
- 데이터 현황은 모든 페이지에서, preset_indicator 카드 노출
- 필터는 show_filters=True 일 때만
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

from src.components.manual_entry import render_manual_entry
from src.components.preset_indicator import render_preset_card
from src.components.upload_guide import render_upload_guide

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data"


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """세션 필터(시장·섹터·수익률 범위)를 DataFrame에 적용."""
    result = df.copy()

    sel_markets = st.session_state.get("filter_markets")
    if sel_markets is not None and "market" in result.columns:
        result = result[result["market"].isin(sel_markets)]

    sel_sectors = st.session_state.get("filter_sectors")
    if sel_sectors is not None and "sector" in result.columns:
        result = result[result["sector"].isin(sel_sectors)]

    sel_return = st.session_state.get("filter_return_range")
    if sel_return is not None and "return_rate" in result.columns:
        r_min, r_max = sel_return
        result = result[
            result["return_rate"].isna()
            | ((result["return_rate"] >= r_min) & (result["return_rate"] <= r_max))
        ]

    return result


SAMPLE_OPTIONS = {
    "🎯 [기본] 한국+미국 풀 포트폴리오": "sample_full.csv",
    "🎯 [간소] 한국 보유 현황만": "sample_kr_basic.csv",
    "🎯 [거래중심] 매매 내역만": "sample_trades.csv",
}

MODE_BADGES = {
    "full_mode": ("🟢", "전체 분석"),
    "standard_mode": ("🔵", "표준 분석"),
    "minimal_mode": ("🟡", "기본 분석"),
    "trade_history_mode": ("🟣", "거래 내역 분석"),
}


def render_sidebar(*, show_filters: bool = False, home_mode: bool = False) -> dict:
    """사이드바 렌더 + 사용자 액션 dict 반환.

    Args:
        show_filters: 필터 섹션 표시 여부 (포트폴리오/성과/종목상세)
        home_mode: 홈 페이지에서 호출 시 True. 업로드 UI 노출.
                   다른 페이지에서는 False (업로드 처리 로직이 없으므로).
    """
    actions: dict = {
        "uploaded": None,
        "sample_path": None,
        "manual_df": None,
        "reset": False,
    }

    with st.sidebar:
        df_loaded = st.session_state.get("df") is not None

        # ── 1. 입력 모드 라디오 (홈 전용, 데이터 미로드 시) ─────────
        if home_mode and not df_loaded:
            st.subheader("📂 데이터 입력")
            mode = st.radio(
                "입력 방식",
                options=["📁 파일 업로드", "🎯 샘플 데이터", "✏️ 직접 입력"],
                horizontal=False,
                key="input_mode",
            )

            if mode == "📁 파일 업로드":
                render_upload_guide()
                actions["uploaded"] = st.file_uploader(
                    "CSV/XLSX/TSV 업로드",
                    type=["csv", "xlsx", "xls", "tsv", "txt"],
                    label_visibility="collapsed",
                )

            elif mode == "🎯 샘플 데이터":
                choice = st.selectbox(
                    "샘플 선택",
                    options=["선택..."] + list(SAMPLE_OPTIONS.keys()),
                )
                if choice != "선택..." and st.button(
                    "샘플 불러오기", use_container_width=True
                ):
                    actions["sample_path"] = DATA_DIR / SAMPLE_OPTIONS[choice]

            elif mode == "✏️ 직접 입력":
                manual_df = render_manual_entry()
                if manual_df is not None and not manual_df.empty:
                    actions["manual_df"] = manual_df

        # ── 2. 데이터 현황 (데이터 로드 후, 모든 페이지) ───────────
        elif df_loaded:
            st.subheader("📁 현재 데이터")
            filename = st.session_state.get("filename", "(unknown)")
            mode = st.session_state.get("analysis_mode", "minimal_mode")
            badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
            st.markdown(f"**{filename}**")
            st.markdown(f"{badge_icon} `{badge_label}` 모드")
            st.caption(f"{st.session_state.get('stock_count', 0)}종목")

            # parse_meta 가 있으면 broker preset 인식 결과 카드
            parse_meta: Optional[dict] = st.session_state.get("parse_meta")
            if parse_meta:
                render_preset_card(
                    parse_meta.get("preset"),
                    parse_meta.get("columns") or {},
                )

            if st.button("🔄 다른 데이터 업로드", use_container_width=True):
                actions["reset"] = True

        # ── 3. 데이터 없는데 홈도 아니면 — 홈으로 안내 ───────────
        else:
            st.info("🏠 홈에서 데이터를 업로드해 주세요.")
            st.page_link("streamlit_app.py", label="🏠 홈으로 이동", icon="🏠")

        # ── 4. 필터 (포트폴리오/성과/종목상세) ─────────────────────
        if show_filters and df_loaded:
            st.divider()
            st.subheader("🔍 필터")
            df: pd.DataFrame = st.session_state.df

            # 시장 필터
            if "market" in df.columns:
                markets = sorted(df["market"].dropna().unique().tolist())
            else:
                markets = ["KR"]
            sel_markets = st.multiselect("시장", markets, default=markets)
            st.session_state["filter_markets"] = sel_markets

            # 섹터 필터 (섹터 2개 이상일 때만 표시)
            sel_sectors: list[str] = []
            if "sector" in df.columns:
                sectors = sorted(df["sector"].dropna().unique().tolist())
                if len(sectors) >= 2:
                    sel_sectors = st.multiselect("섹터", sectors, default=sectors)
            st.session_state["filter_sectors"] = sel_sectors

            # 수익률 범위 필터
            if "return_rate" in df.columns and df["return_rate"].notna().any():
                r_min = float(df["return_rate"].min())
                r_max = float(df["return_rate"].max())
                if r_min < r_max:
                    prev = st.session_state.get("filter_return_range", (r_min, r_max))
                    prev = (max(prev[0], r_min), min(prev[1], r_max))
                    sel_return = st.slider(
                        "수익률 범위 (%)",
                        min_value=round(r_min, 1),
                        max_value=round(r_max, 1),
                        value=(round(prev[0], 1), round(prev[1], 1)),
                        step=0.1,
                        format="%.1f%%",
                    )
                    st.session_state["filter_return_range"] = sel_return

            if st.button("필터 초기화", use_container_width=True):
                for _k in ("filter_markets", "filter_sectors", "filter_return_range"):
                    st.session_state.pop(_k, None)
                st.rerun()

    return actions
