"""공통 사이드바 — 업로드, 샘플 셀렉터, 데이터 현황, 필터."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = ROOT / "data"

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
            df = st.session_state.df
            markets = sorted(df.get("market", pd.Series(["KR"])).dropna().unique())
            sel_markets = st.multiselect("시장", markets, default=markets)
            sel_sectors = []
            if "sector" in df.columns:
                sectors = sorted(df["sector"].dropna().unique())
                sel_sectors = st.multiselect("섹터", sectors, default=sectors)
            st.session_state["filter_markets"] = sel_markets
            st.session_state["filter_sectors"] = sel_sectors
            if st.button("필터 초기화", use_container_width=True):
                st.session_state["filter_markets"] = markets
                st.session_state["filter_sectors"] = sorted(df.get("sector", pd.Series()).dropna().unique()) if "sector" in df.columns else []
                st.rerun()

    return actions
