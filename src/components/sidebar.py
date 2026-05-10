"""공통 사이드바 — 업로드, 샘플 셀렉터, 데이터 현황, 필터."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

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


def render_sidebar(*, show_filters: bool = False) -> dict:
    """사이드바 렌더 + 사용자 액션 dict 반환."""
    actions: dict = {"uploaded": None, "sample_path": None, "reset": False}

    with st.sidebar:
        if st.session_state.get("df") is None:
            st.subheader("📂 데이터 업로드")
            actions["uploaded"] = st.file_uploader(
                "CSV/XLSX/TSV 업로드", type=["csv", "xlsx", "xls", "tsv", "txt"],
                label_visibility="collapsed",
            )
            choice = st.selectbox(
                "또는 샘플 데이터", options=["선택..."] + list(SAMPLE_OPTIONS.keys()),
            )
            if choice != "선택..." and st.button("샘플 불러오기", use_container_width=True):
                actions["sample_path"] = DATA_DIR / SAMPLE_OPTIONS[choice]
        else:
            st.subheader("📁 현재 데이터")
            filename = st.session_state.get("filename", "(unknown)")
            mode = st.session_state.get("analysis_mode", "minimal_mode")
            badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
            st.markdown(f"**{filename}**")
            st.markdown(f"{badge_icon} `{badge_label}` 모드")
            st.caption(f"{st.session_state.get('stock_count', 0)}종목")
            if st.button("🔄 다른 데이터 업로드", use_container_width=True):
                actions["reset"] = True

        if show_filters and st.session_state.get("df") is not None:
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
                    # 범위가 바뀐 데이터라면 prev 클램핑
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
