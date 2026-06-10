"""AlphaFolio — 홈 (개요 대시보드).

- B-01 fix: 마지막 main() 이중 호출 제거
- B-02 fix: render_sidebar(home_mode=True)
- Q8: 3-column 피처 그리드 제거 → 단일 hero
- Q10: st.status 로딩 상태
- Spec-1 Task 11: 데이터 입력 UI를 사이드바 → 메인 화면 탭 3종으로 이동
- Spec-2: _process_data 이후 skills 패널 렌더 (타이밍 보장)
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from src.components.benchmark_widget import render_benchmark_widget
from src.components.foreign_flow import render_foreign_flow
from src.components.header import render_header
from src.components.health_score import render_health_score
from src.components.insight_cards import render_insight_cards
from src.components.kpi_cards import render_kpi_cards
from src.components.manual_entry import render_manual_entry
from src.components.market_news import render_news_widget
from src.components.sidebar import render_sidebar
from src.components.upload_guide import render_upload_guide
from src.pipeline.analyzer import (
    analyze_basic,
    detect_analysis_mode,
    portfolio_summary,
)
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.parser import parse_uploaded
from src.pipeline.price_enrichment import enrich_with_live_prices
from src.pipeline.visualizer import select_chart
from src.utils.theme import hero, inject_global_css

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

SAMPLE_OPTIONS = {
    "🎬 [데모] 풀 시나리오 — 시계열+배당+매매일지": "__demo__",
    "🎯 [기본] 한국+미국 풀 포트폴리오": "sample_full.csv",
    "🎯 [간소] 한국 보유 현황만": "sample_kr_basic.csv",
    "🎯 [거래중심] 매매 내역만": "sample_trades.csv",
    # Spec-3 보강: 투자자 페르소나 3종 — 평가자가 다양한 스타일을 즉시 체험
    "🛡️ [보수형] 대형주·배당·시장ETF": "sample_conservative.csv",
    "⚖️ [균형형] KR/US 분산·섹터 다양": "sample_balanced.csv",
    "🚀 [공격형] 성장주·테크·집중": "sample_aggressive.csv",
    # 멀티자산 PoC: '문서/데이터만 추가하면 확장' 실증 — 엔진 변경 없이 코인 분석
    "🪙 [멀티자산] 암호화폐 포트폴리오": "sample_crypto.csv",
}

@st.cache_data(show_spinner=False)
def _parse_cached(path_str: str, filename: str):
    """샘플/업로드 데이터 캐시 파싱 (재방문 시 즉시 응답)."""
    result = parse_uploaded(Path(path_str), filename=filename)
    meta = {
        "preset": result.matched_preset,
        "columns": result.matched_columns,
        "warnings": list(result.warnings),
    }
    return result.df, meta


def _process_data(df: pd.DataFrame) -> dict:
    # Spec-3 보강: 분석 직전 보유 종목 현재가를 실시간 시세로 주입.
    # CSV/샘플/직접입력 3개 경로 모두 이 지점을 통과한다.
    force = bool(st.session_state.pop("force_price_refresh", False))
    df = enrich_with_live_prices(df, force_refresh=force)

    df = analyze_basic(df)
    summary = portfolio_summary(df)
    mode = detect_analysis_mode(df)
    insights = detect_patterns(df, summary)
    return {"df": df, "summary": summary, "mode": mode, "insights": insights}


def _load_demo_scenario() -> dict:
    """데모 풀 시나리오 적재 (보유현황 + 시계열 + 배당 + 매매일지).

    샘플 탭과 온보딩 다이얼로그 양쪽에서 재사용.
    """
    sample_path = DATA_DIR / "sample_full.csv"
    df_cached, meta_cached = _parse_cached(str(sample_path), sample_path.name)
    st.session_state.df = df_cached
    st.session_state.filename = sample_path.name
    st.session_state.parse_meta = meta_cached
    from src.pipeline.demo_seed import load_full_demo
    return load_full_demo()


@st.dialog("👋 AlphaFolio 시작하기")
def _onboarding_dialog() -> None:
    """첫 방문 온보딩 — 세션당 1회 자동 표시, 가이드 버튼으로 재열기."""
    st.markdown(
        """
**증권사 CSV 한 장이면 포트폴리오 분석이 끝납니다.**

1. 📁 **데이터 입력** — 증권사 CSV 업로드, 샘플 체험, 직접 입력 중 선택
2. 📊 **7개 분석 페이지** — 구성·성과·리스크·종목상세·리포트·매매일지
3. 💡 **자동 인사이트** — 집중 위험·손실 패턴을 규칙 기반으로 진단

처음이라면 아래 버튼으로 **모든 기능이 켜진 데모**를 바로 체험해 보세요.
"""
    )
    if st.button("🎬 데모 풀 시나리오 바로 시작", type="primary", use_container_width=True):
        with st.status("데모 데이터 적재 중…", expanded=False) as s:
            info = _load_demo_scenario()
            s.update(
                label=f"✅ 로드 완료 (매매일지 {info['journal_count']}건)",
                state="complete",
            )
        st.rerun()
    st.caption("나중에 보려면 홈 우측 상단 **❓ 가이드** 버튼을 누르세요.")


def _idle_landing() -> None:
    """메인 화면 데이터 입력 — 탭 3종."""
    st.markdown(
        hero(
            "AlphaFolio",
            "증권사 CSV를 업로드하거나 직접 종목을 입력하면 포트폴리오 인사이트를 받아보세요",
        ),
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3 = st.tabs(["📁 파일 업로드", "🎯 샘플 데이터", "✏️ 직접 입력"])

    with tab1:
        render_upload_guide()
        uploaded = st.file_uploader(
            "CSV/XLSX/TSV 업로드",
            type=["csv", "xlsx", "xls", "tsv", "txt"],
            label_visibility="collapsed",
        )
        if uploaded is not None:
            with st.status("포트폴리오 분석 중…", expanded=False) as s:
                s.update(label="📄 파일 읽는 중")
                result = parse_uploaded(uploaded, filename=uploaded.name)
                st.session_state.df = result.df
                st.session_state.filename = uploaded.name
                st.session_state.parse_meta = {
                    "preset": result.matched_preset,
                    "columns": result.matched_columns,
                    "warnings": list(result.warnings),
                }
                s.update(label="✅ 분析 준비 완료", state="complete")
            st.rerun()

    with tab2:
        st.caption("실제 데이터처럼 구성된 샘플 포트폴리오로 즉시 체험해 보세요.")
        choice = st.selectbox(
            "샘플 선택",
            options=["선택..."] + list(SAMPLE_OPTIONS.keys()),
        )
        if choice == "🎬 [데모] 풀 시나리오 — 시계열+배당+매매일지":
            st.caption(
                "보유현황 + 6개월 일별 시계열 + 배당 + 매매일지를 한 번에 적재합니다. "
                "성과분석·리스크·매매일지·리포트의 **시간축 분석**이 모두 활성화됩니다."
            )
        if choice != "선택..." and st.button(
            "🎯 샘플 불러오기", use_container_width=True, type="primary"
        ):
            target = SAMPLE_OPTIONS[choice]
            is_demo = target == "__demo__"
            sample_path = DATA_DIR / ("sample_full.csv" if is_demo else target)
            if sample_path.exists():
                with st.status("샘플 데이터 로드 중…", expanded=False) as s:
                    s.update(label="📄 파일 읽는 중")
                    if is_demo:
                        s.update(label="📈 시계열·배당·매매일지 적재 중")
                        info = _load_demo_scenario()
                        s.update(
                            label=f"✅ 데모 시나리오 로드 완료 (매매일지 {info['journal_count']}건)",
                            state="complete",
                        )
                    else:
                        df_cached, meta_cached = _parse_cached(
                            str(sample_path), sample_path.name
                        )
                        st.session_state.df = df_cached
                        st.session_state.filename = sample_path.name
                        st.session_state.parse_meta = meta_cached
                        s.update(label="✅ 완료", state="complete")
                st.rerun()
            else:
                st.error(f"샘플 파일을 찾을 수 없습니다: {sample_path.name}")

    with tab3:
        manual_df = render_manual_entry()
        if manual_df is not None and not manual_df.empty:
            st.session_state.df = manual_df
            st.session_state.filename = "직접 입력"
            st.session_state.parse_meta = {
                "preset": None,
                "columns": {},
                "warnings": [],
            }
            st.session_state.pop("manual_entries", None)
            st.rerun()


def main() -> None:
    # st.navigation 페이지로 매 rerun 실행되므로 set_page_config 는 함수 안에서 호출
    st.set_page_config(
        page_title="AlphaFolio — 투자 대시보드",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_global_css()

    # 데이터가 있으면 사이드바 렌더 전에 먼저 분석 — sidebar에서 mode/count/skills 즉시 표시
    state: dict | None = None
    if "df" in st.session_state and st.session_state.df is not None:
        state = _process_data(st.session_state.df)
        st.session_state.df = state["df"]
        st.session_state.analysis_mode = state["mode"]
        st.session_state.stock_count = len(state["df"])
        # 목표 수익률 게이지용 현재 수익률 저장
        st.session_state["last_total_return"] = state["summary"].get("total_return_pct", 0.0) or 0.0

    actions = render_sidebar(show_filters=False, home_mode=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    # ─── 온보딩 — 첫 방문 시 1회 자동 표시 + ❓ 가이드로 재열기 ───
    _, guide_col = st.columns([8, 1])
    with guide_col:
        if st.button("❓ 가이드", help="앱 사용법과 데모 바로가기"):
            _onboarding_dialog()
    # query param 으로 새로고침(테마 전환 등) 후 재등장 방지 — 진짜 첫 방문에만
    already_toured = st.query_params.get("tour") == "1"
    if state is None and not st.session_state.get("onboarding_shown") and not already_toured:
        st.session_state["onboarding_shown"] = True
        st.query_params["tour"] = "1"
        _onboarding_dialog()

    if state is None:
        _idle_landing()
        return

    render_header(state["summary"], state["mode"])
    render_kpi_cards(state["summary"])

    st.divider()

    # ─── 탭 구성: 인사이트 / 차트 / 벤치마크 / 건강점수 / 뉴스 / 외인수급 ──
    tab_insight, tab_chart, tab_bench, tab_health, tab_news, tab_flow = st.tabs([
        "💡 인사이트",
        "📊 차트",
        "📈 벤치마크",
        "🏥 건강 점수",
        "📰 뉴스",
        "🏦 외인수급",
    ])

    with tab_insight:
        render_insight_cards(state["insights"], max_display=5)

    with tab_chart:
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

        st.divider()
        col3, col4 = st.columns(2)
        with col3:
            st.caption("섹터 배분")
            fig = select_chart("sector_allocation.treemap", state["df"])
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        with col4:
            st.caption("수익 기여도")
            fig = select_chart("profit_contribution.waterfall", state["df"])
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with tab_bench:
        render_benchmark_widget(state["df"])

    with tab_health:
        st.markdown("### 🏥 포트폴리오 건강 점수")
        st.caption("수익성·분산도·안정성·위험관리 5개 축으로 포트폴리오를 종합 평가합니다.")
        render_health_score(state["df"], state["summary"])

    with tab_news:
        render_news_widget(state["df"])

    with tab_flow:
        render_foreign_flow(state["df"])


# B-01 fix: 모듈 import 시 자동 main() 호출 제거. streamlit_app.py 가 명시 호출.
if __name__ == "__main__":
    main()
