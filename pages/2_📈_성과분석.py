"""📈 성과분석 페이지.

Spec: docs/phase4_dashboard_design.md#3.3 성과분석
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import apply_filters, render_sidebar
from src.pipeline.analyzer import analyze_basic
from src.pipeline.visualizer import (
    benchmark_compare_chart,
    equity_curve_chart,
    rolling_metrics_chart,
    select_chart,
)
from src.utils.formatting import format_currency
from src.utils.theme import inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 성과분석",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()


def _page_guard() -> pd.DataFrame:
    """데이터 없으면 홈으로 유도하고 st.stop()."""
    if st.session_state.get("df") is None:
        st.warning("먼저 🏠 홈에서 데이터를 업로드해 주세요.")
        st.page_link("home.py", label="홈으로 이동", icon="🏠")
        st.stop()
    return st.session_state.df


def _return_kpi_cards(df: pd.DataFrame) -> None:
    """수익률 KPI 4-카드."""
    work = df.dropna(subset=["return_rate"])
    if work.empty:
        st.info("수익률 데이터가 없습니다.")
        return

    best_idx = work["return_rate"].idxmax()
    worst_idx = work["return_rate"].idxmin()
    avg_return = work["return_rate"].mean()
    win_count = int((work["return_rate"] > 0).sum())
    loss_count = int((work["return_rate"] < 0).sum())
    neutral_count = int((work["return_rate"] == 0).sum())

    c1, c2, c3, c4 = st.columns(4)
    # 한국 관습: 수익=빨강(normal=initial green→inverse), 손실=파랑
    # delta_color 매핑: best는 normal(초록 X) — 우리는 KR 관습으로 빨강을 원함 → off + 자체 표기
    best_name = str(work.loc[best_idx, "name"]) if "name" in work.columns else ""
    worst_name = str(work.loc[worst_idx, "name"]) if "name" in work.columns else ""
    c1.metric(
        "최고 수익",
        f"+{work.loc[best_idx, 'return_rate']:.2f}%",
        delta=best_name,
        delta_color="off",
    )
    c2.metric(
        "최대 손실",
        f"{work.loc[worst_idx, 'return_rate']:.2f}%",
        delta=worst_name,
        delta_color="off",
    )
    c3.metric(
        "평균 수익률",
        f"{avg_return:+.2f}%",
    )
    c4.metric(
        "승률",
        f"{(win_count / max(len(work), 1) * 100):.0f}%",
        delta=f"수익 {win_count} · 손실 {loss_count}" + (f" · 보합 {neutral_count}" if neutral_count else ""),
        delta_color="off",
    )


def _render_timeseries_section() -> bool:
    """시계열 데이터(데모 풀 시나리오)가 있을 때 시간축 분석 렌더.

    자산곡선+낙폭, 벤치마크 비교, 요약지표, 롤링 변동성·샤프.
    데이터 없으면 False 반환(섹션 미표시).
    """
    prices = st.session_state.get("prices_long")
    holdings = st.session_state.get("df")
    if prices is None or holdings is None:
        return False

    from src.pipeline import timeseries as ts

    equity = ts.portfolio_equity_curve(prices, holdings)
    if equity.empty:
        return False

    st.subheader("⏱️ 시간축 성과 (6개월 일별)")
    metrics = ts.equity_metrics(equity)
    if metrics:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "기간 총수익률",
            f"{metrics['total_return_pct']:+.1f}%",
            help="최근 6개월 시계열의 평가금액 변화율. 홈의 '총 수익률(보유 기준)'은 "
                 "매수평균가 대비 손익이라 기준이 다릅니다.",
        )
        c2.metric("연환산 변동성", f"{metrics['volatility_pct']:.1f}%")
        c3.metric("샤프 지수", f"{metrics['sharpe']:.2f}")
        c4.metric("최대 낙폭 (MDD)", f"{metrics['mdd_pct']:.1f}%")

    dd = ts.drawdown_series(equity)
    fig = equity_curve_chart(equity, dd)
    if fig:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption(
            "* 보유 수량 × 일별 종가 합산(USD 자산은 고정환율 환산). "
            "낙폭 = (현재 평가금액 / 누적 최고점 − 1)."
        )

    compare = ts.benchmark_compare(prices, holdings)
    if not compare.empty and len(compare.columns) > 1:
        st.markdown("##### 📊 벤치마크 대비 (시작=100)")
        fig = benchmark_compare_chart(compare)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        # 초과수익 한 줄 요약
        port_final = compare["포트폴리오"].iloc[-1]
        for col in compare.columns:
            if col != "포트폴리오":
                diff = port_final - compare[col].iloc[-1]
                tone = "🔴 초과 달성" if diff >= 0 else "🔵 미달"
                st.caption(f"{col} 대비 {diff:+.1f}%p {tone}")

    roll = ts.rolling_metrics(equity, window=20)
    if not roll.empty:
        with st.expander("📈 롤링 변동성·샤프 (20일 이동)", expanded=False):
            fig = rolling_metrics_chart(roll)
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # ─── 배당·인컴 ───────────────────────────────────────────────
    dividends = st.session_state.get("dividends")
    if dividends is not None and not dividends.empty:
        summary = ts.dividend_summary(dividends, float(equity.iloc[-1]))
        if summary:
            st.markdown("##### 💰 배당·인컴")
            d1, d2, d3 = st.columns(3)
            d1.metric("수령 배당 (6개월)", format_currency(summary["total_krw"]))
            d2.metric("연환산 배당", format_currency(summary["annualized_krw"]))
            d3.metric("배당수익률", f"{summary.get('yield_pct', 0):.2f}%")
            from src.pipeline.visualizer import (
                dividend_by_ticker_chart,
                dividend_monthly_chart,
            )
            cda, cdb = st.columns(2)
            with cda:
                st.caption("월별 배당 수령액")
                fig = dividend_monthly_chart(summary["by_month"])
                if fig:
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            with cdb:
                st.caption("종목별 배당 기여")
                fig = dividend_by_ticker_chart(summary["by_ticker"])
                if fig:
                    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    st.divider()
    return True


def main() -> None:
    actions = render_sidebar(show_filters=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    df_raw = _page_guard()
    mode = st.session_state.get("analysis_mode", "minimal_mode")

    # 기본 분석 모드에서는 수익률 계산 불가
    if mode == "minimal_mode":
        st.info(
            "📈 성과분석은 **수익률 계산에 필요한 데이터**가 부족합니다.\n\n"
            "매수평균가(`avg_price`)와 현재가(`current_price`)가 포함된 파일을 업로드해 주세요."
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

    st.title("📈 성과분석")
    st.caption("종목별, 섹터별 수익률을 분석하고 비교합니다.")

    # ─── 0. 시간축 분석 (데모 풀 시나리오: 시계열 데이터 존재 시) ──────
    _render_timeseries_section()

    # ─── 수익률 KPI 카드 ──────────────────────────────────────────
    _return_kpi_cards(df_filtered)
    st.divider()

    # ─── 1. 종목별 수익률 ─────────────────────────────────────────
    st.subheader("종목별 수익률")

    show_all = False
    if len(df_filtered) > 20:
        show_all = st.checkbox("전체 종목 보기", value=False)

    if show_all or len(df_filtered) <= 20:
        chart_df = df_filtered
    else:
        # Top10 + Bottom10 (중복 제거)
        top10 = df_filtered.nlargest(10, "return_rate")
        bot10 = df_filtered.nsmallest(10, "return_rate")
        chart_df = pd.concat([top10, bot10]).drop_duplicates()

    fig = select_chart("return_analysis.horizontal_bar", chart_df)
    if fig:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        if len(df_filtered) > 20 and not show_all:
            st.caption("* 수익률 상위 10 · 하위 10 표시 중 — '전체 종목 보기' 체크 시 전체 표시")
    else:
        st.info("수익률 데이터가 충분하지 않습니다.")

    st.divider()

    # ─── 2. 섹터별 수익률 ─────────────────────────────────────────
    if "sector" in df_filtered.columns:
        sector_vals = df_filtered["sector"].dropna().unique()
        if len(sector_vals) >= 2:
            st.subheader("섹터별 수익률 비교")
            fig = select_chart("sector_returns.grouped_bar", df_filtered)
            if fig:
                st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            else:
                # fallback: 섹터별 평균 수익률 테이블
                sec_tbl = (
                    df_filtered.dropna(subset=["sector", "return_rate"])
                    .groupby("sector")["return_rate"]
                    .agg(["mean", "count"])
                    .reset_index()
                    .rename(columns={"sector": "섹터", "mean": "평균수익률(%)", "count": "종목수"})
                    .sort_values("평균수익률(%)", ascending=False)
                )
                sec_tbl["평균수익률(%)"] = sec_tbl["평균수익률(%)"].round(1)
                st.dataframe(sec_tbl, use_container_width=True, hide_index=True)
            st.divider()

    # ─── 3. 수익률 분포 ───────────────────────────────────────────
    valid_returns = df_filtered["return_rate"].dropna() if "return_rate" in df_filtered.columns else pd.Series()
    if len(valid_returns) >= 5:
        st.subheader("수익률 분포")
        fig = select_chart("return_distribution.histogram", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.divider()
    elif len(valid_returns) > 0:
        # fallback: 종목별 수익률 나열
        st.subheader("종목별 수익률 요약")
        tbl = df_filtered[["name", "return_rate"]].dropna(subset=["return_rate"]).copy()
        tbl["return_rate"] = tbl["return_rate"].apply(lambda x: f"{x:+.1f}%")
        tbl.columns = ["종목명", "수익률"]
        st.dataframe(tbl, use_container_width=True, hide_index=True)
        st.divider()

    # ─── 4. 수익 기여도 워터폴 ───────────────────────────────────
    if len(df_filtered) >= 3 and "avg_price" in df_filtered.columns:
        st.subheader("수익 기여도")
        fig = select_chart("profit_contribution.waterfall", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.caption("* 각 종목이 포트폴리오 전체 성과에 기여한 손익 금액 (절대값 기준 상위 표시)")


if __name__ == "__main__":
    main()
else:
    main()
