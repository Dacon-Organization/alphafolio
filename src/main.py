"""🏠 AlphaFolio — 홈 (개요 대시보드).

스펙: docs/phase4_dashboard_design.md §3.1 + docs/DESIGN.md
- B-01 fix: 마지막 main() 이중 호출 제거
- B-02 fix: render_sidebar(home_mode=True)
- Q8: 3-column 피처 그리드 제거 → 단일 hero
- Q10: st.status 로딩 상태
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
from src.utils.theme import hero, inject_global_css, uploader_box

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(
    page_title="AlphaFolio — 투자 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()


def _idle_landing() -> None:
    """단일 강한 hero — 3-column 피처 그리드 제거 (AI 슬롭 #2 회피)."""
    st.markdown(
        hero("AlphaFolio", "증권사 CSV를 업로드하면 30초 만에 포트폴리오 인사이트를 받아보세요"),
        unsafe_allow_html=True,
    )
    st.markdown(
        uploader_box(
            "📂",
            "왼쪽 사이드바에서 데이터를 업로드하세요",
            "증권사 CSV · 또는 샘플 데이터로 즉시 체험",
        ),
        unsafe_allow_html=True,
    )


@st.cache_data(show_spinner=False)
def _parse_cached(path_str: str, filename: str):
    """샘플/업로드 데이터 캐시 파싱 (재방문 시 즉시 응답).

    Spec-1 Task 7: parse_uploaded 가 ParseResult 반환 → 호환을 위해
    (df, meta_dict) 튜플로 변환해 cache (ParseResult 는 hashable 아님).
    """
    result = parse_uploaded(Path(path_str), filename=filename)
    meta = {
        "preset": result.matched_preset,
        "columns": result.matched_columns,
        "warnings": list(result.warnings),
    }
    return result.df, meta


def _process_data(df: pd.DataFrame) -> dict:
    df = analyze_basic(df)
    summary = portfolio_summary(df)
    mode = detect_analysis_mode(df)
    insights = detect_patterns(df, summary)
    return {"df": df, "summary": summary, "mode": mode, "insights": insights}


def main() -> None:
    actions = render_sidebar(show_filters=False, home_mode=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    # ── 데이터 로드 (Q10: 단계별 status) ──────────────────────────
    if actions["uploaded"] is not None:
        with st.status("포트폴리오 분석 중…", expanded=False) as s:
            s.update(label="📄 파일 읽는 중")
            result = parse_uploaded(actions["uploaded"], filename=actions["uploaded"].name)
            st.session_state.df = result.df
            st.session_state.filename = actions["uploaded"].name
            st.session_state.parse_meta = {
                "preset": result.matched_preset,
                "columns": result.matched_columns,
                "warnings": list(result.warnings),
            }
            s.update(label="✅ 분석 준비 완료", state="complete")
    elif actions["sample_path"] is not None and actions["sample_path"].exists():
        with st.status("샘플 데이터 로드 중…", expanded=False) as s:
            s.update(label="📄 파일 읽는 중")
            df_cached, meta_cached = _parse_cached(
                str(actions["sample_path"]), actions["sample_path"].name
            )
            st.session_state.df = df_cached
            st.session_state.filename = actions["sample_path"].name
            st.session_state.parse_meta = meta_cached
            s.update(label="✅ 분석 준비 완료", state="complete")
    elif actions.get("manual_df") is not None:
        # Spec-1 Task 10: 직접 입력 폼 → holdings DF
        with st.status("직접 입력 데이터 분석 중…", expanded=False) as s:
            s.update(label="📊 분석 준비 중")
            st.session_state.df = actions["manual_df"]
            st.session_state.filename = "직접 입력"
            st.session_state.parse_meta = {
                "preset": None,
                "columns": {},
                "warnings": [],
            }
            # 다음 rerun 부터 manual_entries 잔여물이 사이드바에 안 잡히게 비움
            st.session_state.pop("manual_entries", None)
            s.update(label="✅ 완료", state="complete")

    if "df" not in st.session_state or st.session_state.df is None:
        _idle_landing()
        return

    state = _process_data(st.session_state.df)
    st.session_state.df = state["df"]
    st.session_state.analysis_mode = state["mode"]
    st.session_state.stock_count = len(state["df"])

    # ── 헤더 + KPI ─────────────────────────────────────────────
    render_header(state["summary"], state["mode"])
    render_kpi_cards(state["summary"])

    # ── 인사이트 ───────────────────────────────────────────────
    st.markdown("<h2 style='margin-top:32px;'>핵심 인사이트</h2>", unsafe_allow_html=True)
    render_insight_cards(state["insights"], max_display=3)

    # ── 미니 차트 2개 ───────────────────────────────────────────
    st.markdown("<h2 style='margin-top:32px;'>한눈에 보기</h2>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        st.caption("종목별 비중")
        fig = select_chart("portfolio_composition.donut", state["df"])
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with col2:
        st.caption("수익률 Top / Bottom")
        fig = select_chart(
            "return_analysis.horizontal_bar",
            state["df"].head(20) if len(state["df"]) > 20 else state["df"],
        )
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


# B-01 fix: 모듈 import 시 자동 main() 호출 제거. streamlit_app.py 가 명시 호출.
if __name__ == "__main__":
    main()
