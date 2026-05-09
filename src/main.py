"""🏠 AlphaFolio — 투자 대시보드 홈.

M1: 업로드 + 샘플 버튼 → 도넛 차트 1개 렌더.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.pipeline.analyzer import analyze_basic
from src.pipeline.parser import parse_uploaded
from src.pipeline.visualizer import donut_composition

ROOT = Path(__file__).resolve().parent.parent
SAMPLE_FULL = ROOT / "data" / "sample_full.csv"


def _setup_page():
    st.set_page_config(
        page_title="AlphaFolio — 투자 대시보드",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )


def _load_sample() -> pd.DataFrame | None:
    if not SAMPLE_FULL.exists():
        st.error(
            f"샘플 데이터 없음: `{SAMPLE_FULL.name}`\n\n"
            f"빌드타임 스크립트를 먼저 실행해 주세요:\n"
            f"```\npython scripts/generate_samples.py --variant full\n```"
        )
        return None
    return parse_uploaded(SAMPLE_FULL, filename="sample_full.csv")


def _hero():
    st.markdown(
        "<h1 style='text-align:center; padding:24px 0 8px;'>AlphaFolio</h1>"
        "<p style='text-align:center; color:#9CA3AF; margin-bottom:32px;'>"
        "당신의 포트폴리오에서 알파를 찾아주는 AI 투자 대시보드</p>",
        unsafe_allow_html=True,
    )


def main():
    _setup_page()
    _hero()

    with st.sidebar:
        st.subheader("📂 데이터")
        uploaded = st.file_uploader("CSV/XLSX 업로드", type=["csv", "xlsx", "tsv", "txt"])
        sample = st.button("🎯 샘플 데이터로 시작", use_container_width=True)

    if "df" not in st.session_state:
        st.session_state.df = None

    if uploaded:
        st.session_state.df = parse_uploaded(uploaded, filename=uploaded.name)
    elif sample:
        loaded = _load_sample()
        if loaded is not None:
            st.session_state.df = loaded

    if st.session_state.df is None:
        st.info("좌측 사이드바에서 데이터를 업로드하거나 샘플을 클릭해 주세요.")
        return

    df = analyze_basic(st.session_state.df)
    st.subheader("종목별 비중")
    st.plotly_chart(donut_composition(df), use_container_width=True)

    with st.expander("원본 데이터"):
        st.dataframe(df, use_container_width=True)
