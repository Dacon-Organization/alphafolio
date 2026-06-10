"""⚠️ 리스크 분석 페이지.

Spec: docs/phase4_dashboard_design.md#3.4 리스크
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import apply_filters, render_sidebar
from src.pipeline.analyzer import (
    analyze_basic,
    concentration_risk,
    cross_sectional_volatility,
    loss_exposure,
)
from src.pipeline.visualizer import correlation_heatmap, select_chart
from src.utils.colors import get_palette
from src.utils.formatting import format_currency
from src.utils.theme import inject_global_css


def _render_timeseries_risk(df_filtered: pd.DataFrame) -> bool:
    """시계열 데이터 존재 시 고급 리스크 지표 렌더(상관·분산비율·MDD).

    데이터 없으면 False 반환.
    """
    import numpy as np

    prices = st.session_state.get("prices_long")
    holdings = st.session_state.get("df")
    if prices is None or holdings is None:
        return False

    from src.pipeline import timeseries as ts
    from src.pipeline.analyzer import diversification_ratio

    equity = ts.portfolio_equity_curve(prices, holdings)
    corr = ts.returns_correlation(prices, holdings)
    if equity.empty or corr.empty:
        return False

    st.subheader("고급 리스크 지표 (시계열 기반)")
    metrics = ts.equity_metrics(equity)
    # 분산비율 계산: 동일가중 근사 + 종목 변동성
    wide = ts._prices_wide(prices)
    held = [c for c in corr.columns]
    m1, m2, m3, m4 = st.columns(4)
    if metrics:
        m1.metric("연환산 변동성", f"{metrics['volatility_pct']:.1f}%")
        m2.metric("샤프 지수", f"{metrics['sharpe']:.2f}")
        m3.metric("최대 낙폭 (MDD)", f"{metrics['mdd_pct']:.1f}%")
    avg_corr = float(corr.values[~np.eye(len(corr), dtype=bool)].mean())
    m4.metric("평균 종목 상관", f"{avg_corr:.2f}",
              delta="낮을수록 분산 양호", delta_color="off")

    st.caption("종목 간 일수익률 상관관계 — 1에 가까울수록 함께 움직임(분산 효과 ↓)")
    fig = correlation_heatmap(corr)
    if fig:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.divider()
    return True

st.set_page_config(
    page_title="AlphaFolio — 리스크",
    page_icon="⚠️",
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


def _hhi_color(hhi: float) -> str:
    """HHI 수준에 따른 색상 이모지."""
    if pd.isna(hhi):
        return "⚪"
    if hhi < 1500:
        return "🟢"
    if hhi < 2500:
        return "🟡"
    return "🔴"


def _risk_metric_cards(df: pd.DataFrame) -> None:
    """집중도·손실 리스크 KPI 카드 (4-카드)."""
    conc = concentration_risk(df)
    loss = loss_exposure(df)
    cs_vol = cross_sectional_volatility(df)

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        f"{_hhi_color(conc['hhi'])} 종목 집중도 (HHI)",
        f"{conc['hhi']:.0f}" if not pd.isna(conc["hhi"]) else "N/A",
        delta=conc["hhi_level"],
        delta_color="off",
        help="종목 비중 기준 허핀달 지수. <1500 분산 양호 / 1500~2500 보통 / ≥2500 집중 위험. "
             "집중도 요약 표의 '섹터 HHI'는 섹터 비중 기준으로 별도 계산됩니다.",
    )

    top1_label = conc["top1_name"] or "-"
    c2.metric(
        "Top1 비중",
        f"{conc['top1_pct']:.1f}%",
        delta=top1_label,
        delta_color="off",
        help="단일 종목 최대 비중. 일반적으로 20% 초과 시 집중 위험.",
    )

    c3.metric(
        "손실 종목",
        f"{loss['loss_count']}개",
        delta=f"{loss['loss_weight_pct']:.1f}% 비중" if loss["loss_count"] else None,
        delta_color="inverse" if loss["loss_count"] else "off",
        help="현재 평가 손실 중인 종목 수와 그 비중 합계.",
    )

    c4.metric(
        "단면 변동성",
        f"{cs_vol:.1f}%p" if not pd.isna(cs_vol) else "N/A",
        help="종목별 수익률의 표준편차. 클수록 종목 간 성과 편차가 큼.",
    )

    # 분석 근거는 사이드바 Skills 패널에서 확인 가능


@st.fragment
def _rebalance_simulator(df: pd.DataFrame) -> None:
    """리밸런싱 what-if 시뮬레이터.

    선택 종목의 목표 비중을 슬라이더로 조절하면, 초과분을 나머지 종목에
    현재 비중 비례로 배분했을 때의 HHI·Top1 변화를 즉시 보여준다.
    슬라이더 조작은 fragment 안에서만 리런 → 페이지 전체 재계산 없음.
    """
    work = df.dropna(subset=["weight_pct"]).copy()
    if len(work) < 3:
        return

    with st.expander("⚖️ 리밸런싱 시뮬레이터 — 비중을 조절하면 집중도가 어떻게 변할까?", expanded=True):
        top = work.sort_values("weight_pct", ascending=False)
        names = top["name"].astype(str).tolist()

        col_sel, col_sld = st.columns([1, 2])
        with col_sel:
            target_name = st.selectbox("조절할 종목", names, index=0, key="rebal_stock")
        cur_w = float(top.loc[top["name"] == target_name, "weight_pct"].iloc[0])
        with col_sld:
            new_w = st.slider(
                f"{target_name} 목표 비중 (%)",
                min_value=0.0,
                max_value=round(max(cur_w, 1.0), 1),
                value=round(min(cur_w, 20.0), 1),
                step=0.5,
                key="rebal_target",
                help="줄어든 비중은 나머지 종목에 현재 비중 비례로 배분합니다.",
            )

        # ── 시뮬레이션: 선택 종목 → new_w, 나머지는 비례 스케일 ──
        before = work[["name", "weight_pct"]].copy()
        after = before.copy()
        others_total = 100.0 - cur_w
        scale = (100.0 - new_w) / others_total if others_total > 0 else 0.0
        after["weight_pct"] = after.apply(
            lambda r: new_w if str(r["name"]) == target_name else r["weight_pct"] * scale,
            axis=1,
        )

        def _hhi(w: pd.Series) -> float:
            return float((w ** 2).sum())

        def _hhi_level(h: float) -> str:
            return "집중 위험" if h >= 2500 else ("보통" if h >= 1500 else "분산 양호")

        hhi_before, hhi_after = _hhi(before["weight_pct"]), _hhi(after["weight_pct"])
        top1_before = float(before["weight_pct"].max())
        top1_after = float(after["weight_pct"].max())

        m1, m2, m3 = st.columns(3)
        m1.metric(
            "종목 HHI", f"{hhi_after:.0f}",
            delta=f"{hhi_after - hhi_before:+.0f} ({_hhi_level(hhi_after)})",
            delta_color="inverse",
        )
        m2.metric(
            "Top1 비중", f"{top1_after:.1f}%",
            delta=f"{top1_after - top1_before:+.1f}%p",
            delta_color="inverse",
        )
        sell_amount = (cur_w - new_w) / 100.0 * float(work["valuation"].sum()) \
            if "valuation" in work.columns else 0.0
        m3.metric(
            "필요 매도 금액", f"{sell_amount:,.0f}원",
            help="현재 총 평가금액 기준, 목표 비중 도달에 필요한 매도 규모 (수수료·세금 제외)",
        )

        # ── 전/후 비중 비교 차트 (상위 8종목) ──
        import plotly.graph_objects as go
        pal = get_palette()
        _sem, _txt, _surf = pal["semantic"], pal["text"], pal["surface"]
        show = before.sort_values("weight_pct", ascending=False).head(8)["name"].tolist()
        b = before.set_index("name").loc[show, "weight_pct"]
        a = after.set_index("name").loc[show, "weight_pct"]
        fig = go.Figure([
            go.Bar(name="현재", x=show, y=b.values, marker_color=_sem["down"],
                   text=[f"{v:.1f}%" for v in b.values], textposition="outside"),
            go.Bar(name="리밸런싱 후", x=show, y=a.values, marker_color=_sem["up"],
                   text=[f"{v:.1f}%" for v in a.values], textposition="outside"),
        ])
        fig.update_layout(
            barmode="group", height=280,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color=_txt["primary"]),
            yaxis=dict(title="비중 (%)", gridcolor=_surf["overlay"]),
            legend=dict(orientation="h", y=1.15, x=0),
            margin=dict(l=0, r=0, t=10, b=0),
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.caption(
            "* 시뮬레이션 결과는 통계 요약이며 매매 권유가 아닙니다. "
            "실제 리밸런싱 시 수수료·세금·호가 단위를 고려하세요."
        )


def _disclaimer() -> None:
    """리스크 면책."""
    st.caption(
        "ℹ️ 본 페이지의 리스크 지표는 현재 시점 보유 데이터의 통계 요약이며, "
        "미래 손실을 예측·보장하지 않습니다. 투자 판단의 보조 자료로만 활용하세요."
    )


def main() -> None:
    actions = render_sidebar(show_filters=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    df_raw = _page_guard()
    mode = st.session_state.get("analysis_mode", "minimal_mode")

    # 거래 내역만 있는 모드 → 보유 현황 없으므로 분석 불가
    if mode == "trade_history_mode":
        st.info(
            "⚠️ 리스크 분석은 **보유 현황 데이터**가 필요합니다.\n\n"
            "거래 내역만으로는 현재 포트폴리오 리스크를 측정할 수 없습니다."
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

    st.title("⚠️ 리스크 분석")
    st.caption("포트폴리오의 집중도·손실 익스포저·변동성 리스크를 측정합니다.")

    # ─── 1. 리스크 지표 카드 ──────────────────────────────────────
    _risk_metric_cards(df_filtered)
    st.divider()

    # ─── 2. 집중도 리스크 ────────────────────────────────────────
    st.subheader("집중도 리스크")
    col_l, col_r = st.columns([3, 2])

    with col_l:
        fig = select_chart("concentration.bar", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.caption(
                "* 단일 종목 비중 ≥20% 🔴, 10~20% 🟡, <10% 🔵 — 누적선이 가파를수록 집중 위험"
            )
        else:
            st.info("집중도 차트를 표시할 수 없습니다.")

    with col_r:
        conc = concentration_risk(df_filtered)
        st.markdown("**집중도 요약**")
        summary_rows = [
            ("Top1 비중", f"{conc['top1_pct']:.1f}%"),
            ("Top3 비중", f"{conc['top3_pct']:.1f}%"),
            ("Top5 비중", f"{conc['top5_pct']:.1f}%"),
            ("종목 수", f"{conc['stock_count']}개"),
        ]
        if not pd.isna(conc["sector_hhi"]):
            summary_rows.append(("섹터 HHI", f"{conc['sector_hhi']:.0f}"))
            summary_rows.append((
                f"최대 섹터 ({conc['sector_top_name']})",
                f"{conc['sector_top_pct']:.1f}%",
            ))
        tbl = pd.DataFrame(summary_rows, columns=["항목", "값"])
        st.dataframe(tbl, use_container_width=True, hide_index=True)

        # 자동 해석
        if conc["hhi"] >= 2500:
            st.warning(
                f"🔴 종목 HHI {conc['hhi']:.0f} — 특정 종목에 집중되어 있습니다. "
                "분산을 검토해 보세요."
            )
        elif conc["hhi"] >= 1500:
            st.info(f"🟡 종목 HHI {conc['hhi']:.0f} — 보통 수준의 집중도입니다.")
        elif not pd.isna(conc["hhi"]):
            st.success(f"🟢 종목 HHI {conc['hhi']:.0f} — 분산이 양호합니다.")

    # ─── 2.5 리밸런싱 시뮬레이터 (what-if) ───────────────────────
    if len(df_filtered) >= 3 and "weight_pct" in df_filtered.columns:
        _rebalance_simulator(df_filtered)

    st.divider()

    # ─── 3. 리스크 vs 수익률 (산점도) ─────────────────────────────
    if len(df_filtered) >= 3:
        st.subheader("리스크 vs 수익률")
        fig = select_chart("risk_return.scatter", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
            st.caption(
                "* x축: 비중(집중도 리스크), y축: 수익률 — "
                "**우상단**(고비중·고수익)과 **우하단**(고비중·손실) 종목을 주의해서 보세요. "
                "버블 크기 = 평가금액"
            )
        else:
            st.info("산점도를 표시하기에 데이터가 부족합니다.")
        st.divider()

    # ─── 4. 손실 익스포저 상세 ───────────────────────────────────
    if "return_rate" in df_filtered.columns:
        loss = loss_exposure(df_filtered)
        if loss["loss_count"] > 0:
            st.subheader("손실 익스포저")
            l1, l2, l3 = st.columns(3)
            l1.metric("손실 종목 수", f"{loss['loss_count']}개")
            l2.metric("손실 합계", format_currency(loss["loss_value"]))
            worst_label = loss["worst_loss_name"] or "-"
            l3.metric(
                "최대 단일 손실",
                f"{loss['worst_loss_pct']:+.1f}%",
                delta=worst_label,
                delta_color="off",
            )

            losers = (
                df_filtered[df_filtered["return_rate"] < 0]
                .sort_values("return_rate")
                .head(10)
                [["name", "weight_pct", "return_rate", "valuation"]]
                .copy()
            )
            losers["weight_pct"] = losers["weight_pct"].round(1)
            losers["return_rate"] = losers["return_rate"].apply(lambda x: f"{x:+.1f}%")
            losers["valuation"] = losers["valuation"].apply(format_currency)
            losers.columns = ["종목명", "비중(%)", "수익률", "평가금액"]
            losers.index = range(1, len(losers) + 1)
            with st.expander(f"📉 손실 종목 Top {len(losers)}", expanded=False):
                st.dataframe(losers, use_container_width=True)
            st.divider()

    # ─── 5. 시계열 기반 고급 리스크 지표 (시계열 데이터 존재 시) ───────
    if not _render_timeseries_risk(df_filtered):
        with st.expander("ℹ️ 더 정밀한 리스크 분석을 보고 싶다면", expanded=False):
            st.markdown(
                "- **샤프 비율 / 최대 낙폭(MDD) / 종목 상관관계 / 분산비율** 등 시계열 지표는 "
                "**일별 종가 데이터**가 포함된 데이터 업로드 시 자동 활성화됩니다.\n"
                "- 🏠 홈 → 샘플 → **🎬 데모 풀 시나리오**를 불러오면 즉시 체험할 수 있습니다."
            )

    _disclaimer()


if __name__ == "__main__":
    main()
else:
    main()
