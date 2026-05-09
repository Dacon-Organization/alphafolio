"""🏠 AlphaFolio — 홈 (개요 대시보드).

Spec: docs/phase4_dashboard_design.md#3.1 홈
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.components.header import render_header
from src.components.insight_cards import render_insight_cards
from src.components.kpi_cards import render_kpi_cards
from src.components.sidebar import render_sidebar
from src.pipeline.analyzer import (
    analyze_basic,
    detect_analysis_mode,
    portfolio_summary,
)
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.parser import parse_uploaded
from src.pipeline.visualizer import select_chart

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(
    page_title="AlphaFolio — 투자 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _hero():
    st.markdown(
        "<h1 style='text-align:center; padding:8px 0; margin-bottom:4px;'>AlphaFolio</h1>"
        "<p style='text-align:center; color:#9CA3AF; margin-bottom:24px;'>"
        "당신의 포트폴리오에서 알파를 찾아주는 AI 투자 대시보드</p>",
        unsafe_allow_html=True,
    )


def _idle_landing():
    _hero()
    st.markdown(
        """
        <div style='border: 2px dashed #444; border-radius: 16px; padding: 40px; text-align: center; margin: 24px 0;'>
          <div style='font-size: 3rem;'>📂</div>
          <h3 style='margin: 12px 0 4px;'>투자 데이터를 업로드해 주세요</h3>
          <p style='color:#9CA3AF; margin:0;'>증권사 CSV 또는 샘플 데이터로 즉시 분석</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(3)
    for col, (icon, title, desc) in zip(cols, [
        ("📊", "자동 시각화", "종목/섹터/마켓별 차트 자동 생성"),
        ("🤖", "AI 인사이트", "패턴 감지 → 위험·기회 자동 알림"),
        ("🔄", "범용 파서", "주요 증권사 CSV 자동 인식"),
    ]):
        with col:
            st.markdown(
                f"<div style='text-align:center;'><div style='font-size:2rem;'>{icon}</div>"
                f"<h4>{title}</h4><p style='color:#9CA3AF;'>{desc}</p></div>",
                unsafe_allow_html=True,
            )


def _process_data(df: pd.DataFrame) -> dict:
    df = analyze_basic(df)
    summary = portfolio_summary(df)
    mode = detect_analysis_mode(df)
    insights = detect_patterns(df, summary)
    return {"df": df, "summary": summary, "mode": mode, "insights": insights}


def main():
    actions = render_sidebar(show_filters=False)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    if actions["uploaded"] is not None:
        st.session_state.df = parse_uploaded(actions["uploaded"], filename=actions["uploaded"].name)
        st.session_state.filename = actions["uploaded"].name
    elif actions["sample_path"] is not None and actions["sample_path"].exists():
        st.session_state.df = parse_uploaded(actions["sample_path"], filename=actions["sample_path"].name)
        st.session_state.filename = actions["sample_path"].name

    if "df" not in st.session_state or st.session_state.df is None:
        _idle_landing()
        return

    state = _process_data(st.session_state.df)
    st.session_state.df = state["df"]
    st.session_state.analysis_mode = state["mode"]
    st.session_state.stock_count = len(state["df"])

    # 헤더 + KPI
    render_header(state["summary"], state["mode"])
    render_kpi_cards(state["summary"])
    st.divider()

    # 인사이트
    st.subheader("핵심 인사이트")
    render_insight_cards(state["insights"], max_display=3)
    st.divider()

    # 미니 차트 2개
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("종목별 비중")
        fig = select_chart("portfolio_composition.donut", state["df"])
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with col2:
        st.subheader("수익률 Top/Bottom")
        fig = select_chart("return_analysis.horizontal_bar", state["df"].head(20) if len(state["df"]) > 20 else state["df"])
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


if __name__ == "__main__":
    main()
else:
    main()
