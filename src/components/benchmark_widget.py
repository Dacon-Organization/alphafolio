"""벤치마크 비교 위젯 — 내 포트폴리오 vs KOSPI vs S&P500.

데이터: pykrx(KOSPI 지수), yfinance(^GSPC / SPY)
비교: 동일 기간 누적 수익률 라인 차트
완전 무료 / 5분 캐시
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from src.utils.colors import get_palette


@st.cache_data(ttl=300, show_spinner=False)
def _fetch_kospi(start: str, end: str) -> pd.DataFrame:
    """KOSPI 지수 일별 종가 (yfinance ^KS11)."""
    try:
        import yfinance as yf
        df = yf.download("^KS11", start=start, end=end, progress=False, auto_adjust=True)
        if df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return pd.DataFrame({
            "date": df.index,
            "close": df["Close"].astype(float),
        }).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def _fetch_snp500(start: str, end: str) -> pd.DataFrame:
    """S&P500 일별 종가 (yfinance SPY ETF)."""
    try:
        import yfinance as yf
        df = yf.download("SPY", start=start, end=end, progress=False, auto_adjust=True)
        if df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return pd.DataFrame({
            "date": df.index,
            "close": df["Close"].astype(float),
        }).reset_index(drop=True)
    except Exception:
        return pd.DataFrame()


def _portfolio_daily_return(df: pd.DataFrame) -> float | None:
    """포트폴리오 전체 수익률 (단일 값, 매수 이후 기준)."""
    if df is None or df.empty:
        return None
    if "return_rate" not in df.columns or "weight_pct" not in df.columns:
        return None
    valid = df.dropna(subset=["return_rate", "weight_pct"])
    if valid.empty:
        return None
    # 가중평균 수익률
    weighted = (valid["return_rate"] * valid["weight_pct"]).sum() / valid["weight_pct"].sum()
    return float(weighted)


def render_benchmark_widget(df: pd.DataFrame) -> None:
    """벤치마크 비교 섹션 렌더."""
    import plotly.graph_objects as go

    st.markdown("### 📈 벤치마크 비교")
    st.caption("내 포트폴리오 vs KOSPI vs S&P500 (최근 6개월 기준)")

    # 기간 선택
    period_opts = {"1개월": 30, "3개월": 90, "6개월": 180, "1년": 365}
    col_period, col_spacer = st.columns([2, 3])
    with col_period:
        period_label = st.selectbox(
            "비교 기간",
            options=list(period_opts.keys()),
            index=2,
            key="bench_period",
            label_visibility="collapsed",
        )
    days = period_opts[period_label]

    end = datetime.now()
    start = end - timedelta(days=days)
    start_str = start.strftime("%Y-%m-%d")  # yfinance 형식으로 통일
    end_str = end.strftime("%Y-%m-%d")
    start_yf = start_str
    end_yf = end_str

    # 포트폴리오 수익률 (단일값)
    port_ret = _portfolio_daily_return(df)

    with st.spinner("벤치마크 데이터 조회 중…"):
        kospi_df = _fetch_kospi(start_str, end_str)   # ^KS11 yfinance
        snp_df = _fetch_snp500(start_yf, end_yf)       # SPY yfinance

    # 누적 수익률 계산 (기간 시작 = 0%)
    def _to_cum_return(price_df: pd.DataFrame) -> pd.DataFrame:
        if price_df.empty:
            return pd.DataFrame()
        base = price_df["close"].iloc[0]
        price_df = price_df.copy()
        price_df["cum_return"] = (price_df["close"] / base - 1) * 100
        return price_df

    kospi_ret = _to_cum_return(kospi_df)
    snp_ret = _to_cum_return(snp_df)

    # 차트 구성
    fig = go.Figure()

    # S&P500
    if not snp_ret.empty:
        fig.add_trace(go.Scatter(
            x=snp_ret["date"],
            y=snp_ret["cum_return"],
            name="S&P500 (SPY)",
            line=dict(color="#3B82F6", width=2),
            hovertemplate="%{y:+.1f}%<extra>S&P500</extra>",
        ))

    # KOSPI
    if not kospi_ret.empty:
        fig.add_trace(go.Scatter(
            x=kospi_ret["date"],
            y=kospi_ret["cum_return"],
            name="KOSPI",
            line=dict(color="#F59E0B", width=2),
            hovertemplate="%{y:+.1f}%<extra>KOSPI</extra>",
        ))

    # 내 포트폴리오 (단일 값 → 수평선)
    if port_ret is not None:
        ref_date = snp_ret["date"].iloc[-1] if not snp_ret.empty else \
            (kospi_ret["date"].iloc[-1] if not kospi_ret.empty else end)
        fig.add_hline(
            y=port_ret,
            line_dash="dash",
            line_color="#EF4444",
            line_width=2,
            annotation_text=f"내 포트폴리오 {port_ret:+.1f}%",
            annotation_position="top right",
            annotation_font_color="#EF4444",
        )

    # 테마 팔레트 — 라이트/다크 동기화
    pal = get_palette()
    _txt, _surf = pal["text"], pal["surface"]
    fig.update_layout(
        height=320,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=_txt["primary"]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor=_surf["overlay"], showgrid=True),
        yaxis=dict(
            gridcolor=_surf["overlay"],
            tickformat="+.1f",
            ticksuffix="%",
            zeroline=True,
            zerolinecolor=_txt["tertiary"],
        ),
        margin=dict(l=0, r=0, t=30, b=0),
    )

    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # 요약 비교 카드
    if port_ret is not None:
        cols = st.columns(3)
        kospi_last = float(kospi_ret["cum_return"].iloc[-1]) if not kospi_ret.empty else None
        snp_last = float(snp_ret["cum_return"].iloc[-1]) if not snp_ret.empty else None

        with cols[0]:
            delta = f"vs KOSPI: {port_ret - kospi_last:+.1f}%p" if kospi_last is not None else ""
            st.metric("내 포트폴리오", f"{port_ret:+.1f}%", delta=delta, delta_color="off")
        with cols[1]:
            if kospi_last is not None:
                st.metric("KOSPI", f"{kospi_last:+.1f}%")
            else:
                st.metric("KOSPI", "N/A")
        with cols[2]:
            if snp_last is not None:
                st.metric("S&P500", f"{snp_last:+.1f}%")
            else:
                st.metric("S&P500", "N/A")

        # 알파 분석
        if kospi_last is not None or snp_last is not None:
            best_bench = max(
                filter(None, [kospi_last, snp_last]),
                default=None
            )
            if best_bench is not None:
                alpha = port_ret - best_bench
                if alpha > 0:
                    st.success(f"🎯 **알파 +{alpha:.1f}%p** — 벤치마크 대비 초과 성과를 달성했습니다!")
                elif alpha > -5:
                    st.info(f"📊 벤치마크 대비 **{alpha:.1f}%p** — 유사한 수준입니다.")
                else:
                    st.warning(f"📉 벤치마크 대비 **{alpha:.1f}%p** — 분산 전략 점검을 권장합니다.")

    st.caption("ℹ️ 내 포트폴리오는 현재 매수가 기준 가중평균 수익률, 벤치마크는 기간 내 누적 수익률입니다.")
