"""📊 포트폴리오 구성 페이지.

스펙: docs/phase4_dashboard_design.md §3.2 + docs/DESIGN.md
"""
from __future__ import annotations

import sys
from pathlib import Path

# pages/ 디렉토리에서 실행될 때 프로젝트 루트를 sys.path에 추가
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import apply_filters, render_sidebar
from src.pipeline.analyzer import analyze_basic
from src.pipeline.visualizer import select_chart
from src.utils.formatting import format_currency
from src.utils.theme import inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 포트폴리오",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()


def _page_guard() -> pd.DataFrame:
    if st.session_state.get("df") is None:
        st.warning("먼저 🏠 홈에서 데이터를 업로드해 주세요.")
        st.page_link("streamlit_app.py", label="🏠 홈으로 이동", icon="🏠")
        st.stop()
    return st.session_state.df


def main() -> None:
    actions = render_sidebar(show_filters=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    df_raw = _page_guard()
    mode = st.session_state.get("analysis_mode", "minimal_mode")

    if mode == "trade_history_mode":
        st.info(
            "📊 포트폴리오 구성 분석은 **보유 현황 데이터**가 필요합니다.\n\n"
            "거래 내역만 포함된 데이터로는 현재 보유 구성을 확인할 수 없습니다.\n"
            "종목코드·수량·매수평균가·현재가가 포함된 파일을 업로드해 주세요."
        )
        return

    df = analyze_basic(df_raw)
    df_filtered = apply_filters(df)

    if df_filtered.empty:
        st.warning("선택한 필터 조건에 맞는 종목이 없습니다.")
        if st.button("🔄 필터 초기화", use_container_width=True):
            for k in ("filter_markets", "filter_sectors", "filter_return_range"):
                st.session_state.pop(k, None)
            st.rerun()
        return

    st.title("📊 포트폴리오 구성")
    st.caption("종목, 섹터, 마켓별 자산 배분을 확인합니다.")

    # ─── 1. 종목별 비중 ───────────────────────────────────────────
    st.subheader("종목별 비중")

    if len(df_filtered) == 1:
        row = df_filtered.iloc[0]
        st.metric(
            label=str(row.get("name", row.get("ticker", "종목"))),
            value=format_currency(float(row.get("valuation", 0))),
            delta=f"{row['return_rate']:+.1f}%" if pd.notna(row.get("return_rate")) else None,
        )
    else:
        col_l, col_r = st.columns([1, 1])
        with col_l:
            fig = select_chart("portfolio_composition.donut", df_filtered)
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                st.info("비중 차트를 표시할 수 없습니다.")
        with col_r:
            top = (
                df_filtered[["name", "weight_pct", "valuation"]]
                .nlargest(10, "weight_pct")
                .copy()
            )
            top.columns = ["종목명", "비중(%)", "평가금액"]
            top["비중(%)"] = top["비중(%)"].round(1)
            top["평가금액"] = top["평가금액"].apply(format_currency)
            top.index = range(1, len(top) + 1)
            st.dataframe(top, use_container_width=True)

    # ─── 2. 섹터별 구성 ───────────────────────────────────────────
    if "sector" in df_filtered.columns and df_filtered["sector"].notna().sum() >= 2:
        st.markdown("<h3 style='margin-top:32px;'>섹터별 구성</h3>", unsafe_allow_html=True)
        fig = select_chart("sector_allocation.treemap", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            sector_tbl = (
                df_filtered.dropna(subset=["sector"])
                .groupby("sector")["weight_pct"]
                .sum()
                .reset_index()
                .sort_values("weight_pct", ascending=False)
            )
            sector_tbl.columns = ["섹터", "비중(%)"]
            sector_tbl["비중(%)"] = sector_tbl["비중(%)"].round(1)
            st.dataframe(sector_tbl, use_container_width=True, hide_index=True)

    # ─── 3. 마켓별 비교 ───────────────────────────────────────────
    if "market" in df_filtered.columns:
        markets_in_data = df_filtered["market"].dropna().unique()
        if len(markets_in_data) >= 2:
            st.markdown("<h3 style='margin-top:32px;'>마켓별 비교</h3>", unsafe_allow_html=True)
            col_l2, col_r2 = st.columns([1, 1])

            with col_l2:
                fig = select_chart("market_comparison.bar", df_filtered)
                if fig:
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

            with col_r2:
                mkt_agg = df_filtered.groupby("market").agg(
                    종목수=("name", "count"),
                    평가금액=("valuation", "sum"),
                ).reset_index()
                total_val = mkt_agg["평가금액"].sum()
                mkt_agg["비중(%)"] = (mkt_agg["평가금액"] / total_val * 100).round(1)

                if "return_rate" in df_filtered.columns:
                    ret_by_mkt = (
                        df_filtered.groupby("market")["return_rate"]
                        .mean()
                        .reset_index()
                        .rename(columns={"return_rate": "평균수익률"})
                    )
                    mkt_agg = mkt_agg.merge(ret_by_mkt, on="market")
                    mkt_agg["평균수익률"] = mkt_agg["평균수익률"].apply(
                        lambda x: f"{x:+.1f}%" if pd.notna(x) else "N/A"
                    )

                mkt_agg["평가금액"] = mkt_agg["평가금액"].apply(format_currency)
                mkt_agg = mkt_agg.rename(columns={"market": "시장"})
                st.dataframe(mkt_agg, use_container_width=True, hide_index=True)

            if len(markets_in_data) == 2:
                m1, m2 = markets_in_data[:2]
                v1 = df_filtered[df_filtered["market"] == m1]["valuation"].sum()
                v2 = df_filtered[df_filtered["market"] == m2]["valuation"].sum()
                total = v1 + v2
                if total > 0:
                    st.caption(
                        f"{m1} {v1/total*100:.0f}% · {m2} {v2/total*100:.0f}% 배분"
                    )


if __name__ == "__main__":
    main()
else:
    main()
