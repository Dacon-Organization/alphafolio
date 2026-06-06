"""📄 리포트 페이지 — 통합 분석 결과 + Markdown/CSV 내보내기.

Spec: docs/phase4_dashboard_design.md#3.6 리포트
"""
from __future__ import annotations

import sys
from datetime import datetime
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import streamlit as st

from src.components.sidebar import apply_filters, render_sidebar
from src.pipeline.analyzer import (
    analyze_basic,
    concentration_risk,
    loss_exposure,
    portfolio_summary,
)
from src.pipeline import skills_trace as trace
from src.pipeline.insight_engine import detect_patterns
from src.pipeline.skills_trace import snapshot as skills_snapshot
from src.pipeline.visualizer import select_chart
from src.utils.formatting import format_currency, format_percent
from src.utils.theme import inject_global_css

st.set_page_config(
    page_title="AlphaFolio — 리포트",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_global_css()

DISCLAIMER_LINES = [
    "본 리포트는 사용자가 업로드한 데이터의 통계 요약이며, 투자 권유나 자문이 아닙니다.",
    "수익률·평가금액은 업로드 시점의 데이터 기준이며, 실시간 시세를 반영하지 않습니다.",
    "외화 자산은 업로드 데이터의 환율을 그대로 사용했으며, 환산 손익은 별도 표기되지 않습니다.",
    "세금·수수료는 별도 표기가 없는 한 반영되지 않은 세전·수수료 전 기준입니다.",
]


def _recomm_label(mean: float | None) -> str:
    """네이버 투자의견 평균(1~5, 높을수록 매수) → 한국어 라벨."""
    if mean is None:
        return "-"
    if mean >= 4.0:
        return f"적극 매수 ({mean:.1f})"
    if mean >= 3.0:
        return f"매수 ({mean:.1f})"
    if mean >= 2.0:
        return f"중립 ({mean:.1f})"
    return f"매도 ({mean:.1f})"


def _collect_fundamentals(df: pd.DataFrame) -> pd.DataFrame:
    """KR 보유 종목별 네이버 실데이터 펀더멘털·컨센서스 수집.

    컬럼: 종목명, 티커, PER, PBR, 외국인보유율, 목표주가, 상승여력, 투자의견.
    네트워크 실패분은 건너뜀. KR 종목이 없으면 빈 DataFrame.
    """
    from src.utils import naver_finance as nf

    if "market" not in df.columns or "ticker" not in df.columns:
        return pd.DataFrame()
    kr = df[df["market"] == "KR"][["ticker", "name"]].drop_duplicates()
    rows = []
    for _, r in kr.iterrows():
        code = str(r["ticker"]).zfill(6)
        snap = nf.get_snapshot(code)
        if not snap:
            continue
        price = snap.get("price")
        target = snap.get("consensus_target")
        upside = (
            (target / price - 1) * 100
            if price and target else None
        )
        rows.append({
            "종목명": r["name"],
            "티커": code,
            "PER": snap.get("per"),
            "PBR": snap.get("pbr"),
            "외국인보유율": snap.get("foreign_rate"),
            "목표주가": target,
            "상승여력": upside,
            "투자의견": snap.get("consensus_recomm"),
        })
    return pd.DataFrame(rows)


def _build_fundamentals_section(fund_df: pd.DataFrame) -> str:
    """펀더멘털·컨센서스 마크다운 섹션 (네이버 금융 실데이터)."""
    if fund_df is None or fund_df.empty:
        return ""
    lines = ["## 5. 종목별 펀더멘털 & 컨센서스 (네이버 금융 실시간)\n\n"]
    lines.append("| 종목명 | PER | PBR | 외국인 | 목표주가 | 상승여력 | 투자의견 |\n")
    lines.append("|---|---|---|---|---|---|---|\n")
    for _, r in fund_df.iterrows():
        per = f"{r['PER']:.1f}배" if pd.notna(r["PER"]) else "-"
        pbr = f"{r['PBR']:.2f}배" if pd.notna(r["PBR"]) else "-"
        fr = f"{r['외국인보유율']:.1f}%" if pd.notna(r["외국인보유율"]) else "-"
        tgt = f"{r['목표주가']:,.0f}원" if pd.notna(r["목표주가"]) else "-"
        up = f"{r['상승여력']:+.1f}%" if pd.notna(r["상승여력"]) else "-"
        rec = _recomm_label(r["투자의견"] if pd.notna(r["투자의견"]) else None)
        lines.append(f"| {r['종목명']} | {per} | {pbr} | {fr} | {tgt} | {up} | {rec} |\n")
    lines.append("\n> 출처: 네이버 금융 (증권사 컨센서스 평균). 목표주가·투자의견은 참고 지표입니다.\n\n")
    return "".join(lines)


def _page_guard() -> pd.DataFrame:
    if st.session_state.get("df") is None:
        trace.record("report/error-handling", "데이터 미업로드 가드")
        st.warning("먼저 🏠 홈에서 데이터를 업로드해 주세요.")
        st.page_link("streamlit_app.py", label="🏠 홈으로 이동", icon="🏠")
        st.stop()
    return st.session_state.df


def _build_markdown(
    df: pd.DataFrame,
    summary: dict,
    insights: list[dict],
    conc: dict,
    loss: dict,
    fund_df: pd.DataFrame | None = None,
) -> str:
    """리포트 Markdown 빌드."""
    trace.record("report/section-specs", "7개 섹션(KPI/인사이트/리스크/종목/면책) 빌드")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    filename = st.session_state.get("filename", "(unknown)")
    mode = st.session_state.get("analysis_mode", "minimal_mode")

    buf = StringIO()
    w = buf.write

    w(f"# 📄 AlphaFolio 포트폴리오 리포트\n\n")
    w(f"- **생성 시각**: {now} (KST)\n")
    w(f"- **데이터 파일**: `{filename}`\n")
    w(f"- **분석 모드**: `{mode}`\n")
    w(f"- **종목 수**: {summary.get('stock_count', 0)}개\n\n")

    w("## 1. 핵심 지표 (KPI)\n\n")
    w(f"| 지표 | 값 |\n|---|---|\n")
    w(f"| 총 평가금액 | {format_currency(summary.get('total_valuation', 0))} |\n")
    w(f"| 총 손익 | {format_currency(summary.get('total_pl', 0))} |\n")
    w(f"| 총 수익률 | {format_percent(summary.get('total_return_pct', 0))} |\n")
    w(f"| 수익 종목 수 | {summary.get('profitable_count', 0)}개 |\n")
    w(f"| 손실 종목 수 | {summary.get('losing_count', 0)}개 |\n")
    if summary.get("best_stock"):
        w(f"| 최고 수익 종목 | {summary['best_stock']} |\n")
    if summary.get("worst_stock"):
        w(f"| 최대 손실 종목 | {summary['worst_stock']} |\n")
    w("\n")

    w("## 2. 인사이트 요약\n\n")
    if insights:
        for c in insights[:5]:
            icon = c.get("icon", "•")
            title = c.get("title", "")
            msg = c.get("message", "")
            w(f"- {icon} **{title}** — {msg}\n")
    else:
        w("- 특이 패턴이 감지되지 않았습니다.\n")
    w("\n")

    w("## 3. 리스크 지표\n\n")
    w(f"| 지표 | 값 |\n|---|---|\n")
    if not pd.isna(conc.get("hhi", float("nan"))):
        w(f"| HHI (집중도) | {conc['hhi']:.0f} ({conc['hhi_level']}) |\n")
    w(f"| Top1 비중 | {conc.get('top1_pct', 0):.1f}% ({conc.get('top1_name') or '-'}) |\n")
    w(f"| Top3 비중 | {conc.get('top3_pct', 0):.1f}% |\n")
    w(f"| Top5 비중 | {conc.get('top5_pct', 0):.1f}% |\n")
    w(f"| 손실 종목 수 | {loss.get('loss_count', 0)}개 |\n")
    if loss.get("loss_count"):
        w(f"| 손실 합계 | {format_currency(loss.get('loss_value', 0))} |\n")
        w(f"| 최대 단일 손실 | {loss.get('worst_loss_pct', 0):+.1f}% ({loss.get('worst_loss_name') or '-'}) |\n")
    w("\n")

    w("## 4. 종목 상세\n\n")
    cols_present = [c for c in ["name", "ticker", "market", "sector", "quantity",
                                "avg_price", "current_price", "return_rate",
                                "valuation", "weight_pct"] if c in df.columns]
    label_map = {
        "name": "종목명", "ticker": "티커", "market": "시장", "sector": "섹터",
        "quantity": "수량", "avg_price": "매수가", "current_price": "현재가",
        "return_rate": "수익률(%)", "valuation": "평가금액", "weight_pct": "비중(%)",
    }
    headers = [label_map[c] for c in cols_present]
    w("| " + " | ".join(headers) + " |\n")
    w("|" + "|".join(["---"] * len(headers)) + "|\n")
    work = df.copy()
    if "weight_pct" in work.columns:
        work = work.sort_values("weight_pct", ascending=False)
    for _, row in work.iterrows():
        cells = []
        for c in cols_present:
            v = row.get(c)
            if pd.isna(v):
                cells.append("-")
            elif c == "return_rate":
                cells.append(f"{float(v):+.2f}")
            elif c == "weight_pct":
                cells.append(f"{float(v):.1f}")
            elif c == "valuation":
                cells.append(format_currency(float(v)))
            elif c in ("avg_price", "current_price"):
                cells.append(f"{float(v):,.0f}")
            elif c == "quantity":
                cells.append(f"{float(v):,.0f}")
            else:
                cells.append(str(v))
        w("| " + " | ".join(cells) + " |\n")
    w("\n")

    # 5. 펀더멘털 & 컨센서스 (네이버 실데이터) — KR 종목 있을 때만
    fund_md = _build_fundamentals_section(fund_df) if fund_df is not None else ""
    if fund_md:
        w(fund_md)
        disclaimer_no = 6
    else:
        disclaimer_no = 5

    w(f"## {disclaimer_no}. 면책 사항\n\n")
    for line in DISCLAIMER_LINES:
        w(f"- {line}\n")
    w(f"\n---\n*Generated by AlphaFolio · {now}*\n")
    return buf.getvalue()


def _build_html_report(df: pd.DataFrame, summary: dict, insights: list) -> str:
    """시각화 포함 HTML 리포트 생성 (A3).

    기본 구성 차트 + (데모 풀 시나리오 시) 시계열·배당 차트를 임베드.
    """
    from src.pipeline.html_report import build_html_report

    charts = [
        ("종목별 비중", select_chart("portfolio_composition.donut", df)),
        ("섹터 배분", select_chart("sector_allocation.treemap", df)),
        ("종목별 수익률", select_chart("return_analysis.horizontal_bar", df)),
        ("수익 기여도", select_chart("profit_contribution.waterfall", df)),
    ]

    extra: list = []
    prices = st.session_state.get("prices_long")
    holdings = st.session_state.get("df")
    if prices is not None and holdings is not None:
        from src.pipeline import timeseries as ts
        from src.pipeline.visualizer import (
            benchmark_compare_chart,
            dividend_monthly_chart,
            equity_curve_chart,
        )

        equity = ts.portfolio_equity_curve(prices, holdings)
        if not equity.empty:
            ts_charts = [
                ("자산곡선 + 낙폭", equity_curve_chart(equity, ts.drawdown_series(equity))),
                ("벤치마크 대비", benchmark_compare_chart(ts.benchmark_compare(prices, holdings))),
            ]
            dividends = st.session_state.get("dividends")
            if dividends is not None and not dividends.empty:
                ds = ts.dividend_summary(dividends, float(equity.iloc[-1]))
                if ds:
                    ts_charts.append(("월별 배당", dividend_monthly_chart(ds["by_month"])))
            extra.append(("시간축 성과", ts_charts))

    return build_html_report(
        title="포트폴리오 리포트",
        filename=str(st.session_state.get("filename", "(unknown)")),
        summary=summary,
        insights=insights,
        charts=charts,
        disclaimer_lines=DISCLAIMER_LINES,
        extra_sections=extra or None,
    )


def main() -> None:
    trace.record("report/report-flow", "리포트 페이지 진입 — 7섹션 + MD/CSV export 흐름")
    actions = render_sidebar(show_filters=True)

    if actions["reset"]:
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

    df_raw = _page_guard()
    df = analyze_basic(df_raw)
    df_filtered = apply_filters(df)

    if df_filtered.empty:
        trace.record("report/error-handling", "필터 결과 0종목")
        st.warning("선택한 필터 조건에 맞는 종목이 없습니다.")
        return

    summary = portfolio_summary(df_filtered)
    insights = detect_patterns(df_filtered, summary)
    conc = concentration_risk(df_filtered)
    loss = loss_exposure(df_filtered)

    # 펀더멘털·컨센서스 (네이버 실데이터) — 1회 수집해 MD/UI 공유
    with st.spinner("증권사 컨센서스·펀더멘털 수집 중…"):
        fund_df = _collect_fundamentals(df_filtered)

    # ─── 헤더 + 다운로드 (우측 정렬) ────────────────────────────
    md_text = _build_markdown(df_filtered, summary, insights, conc, loss, fund_df)
    trace.record("report/export-rules", "MD + CSV 파일명 규칙 + utf-8-sig BOM 적용")
    csv_text = df_filtered.to_csv(index=False, encoding="utf-8-sig")
    filename = st.session_state.get("filename", "(unknown)")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    html_text = _build_html_report(df_filtered, summary, insights)
    ts_stamp = datetime.now().strftime("%Y%m%d_%H%M")

    head_l, head_r = st.columns([3, 2])
    with head_l:
        st.title("📄 포트폴리오 리포트")
        st.caption(f"데이터: `{filename}` · 생성 시각: {now} (KST)")
    with head_r:
        st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
        bcol1, bcol2, bcol3 = st.columns(3)
        with bcol1:
            st.download_button(
                "📊 HTML",
                data=html_text.encode("utf-8"),
                file_name=f"alphafolio_report_{ts_stamp}.html",
                mime="text/html",
                use_container_width=True,
                type="primary",
                help="차트가 그대로 포함된 인터랙티브 리포트 (브라우저로 열기 / 인쇄→PDF)",
            )
        with bcol2:
            st.download_button(
                "📥 MD",
                data=md_text.encode("utf-8"),
                file_name=f"alphafolio_report_{ts_stamp}.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with bcol3:
            st.download_button(
                "📥 CSV",
                data=csv_text.encode("utf-8-sig"),
                file_name=f"alphafolio_stocks_{ts_stamp}.csv",
                mime="text/csv",
                use_container_width=True,
            )

    # ─── 1. KPI ─────────────────────────────────────────────────
    st.subheader("1. 핵심 지표")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("총 평가금액", format_currency(summary["total_valuation"]))
    k2.metric(
        "총 손익",
        format_currency(summary["total_pl"]),
        delta=format_percent(summary["total_return_pct"]),
        delta_color="normal" if summary["total_pl"] >= 0 else "inverse",
    )
    k3.metric(
        "수익/손실",
        f"{summary['profitable_count']} : {summary['losing_count']}",
        delta=f"{summary['stock_count']}종목",
        delta_color="off",
    )
    if not pd.isna(conc["hhi"]):
        k4.metric("집중도 (HHI)", f"{conc['hhi']:.0f}", delta=conc["hhi_level"], delta_color="off")
    else:
        k4.metric("집중도 (HHI)", "N/A")
    st.divider()

    # ─── 2. 인사이트 ────────────────────────────────────────────
    st.subheader("2. 인사이트 요약")
    if insights:
        for c in insights[:5]:
            sev = c.get("severity", "info")
            icon = c.get("icon", "•")
            title = c.get("title", "")
            msg = c.get("message", "")
            line = f"{icon} **{title}** — {msg}"
            if sev == "warning":
                st.warning(line)
            elif sev == "success":
                st.success(line)
            elif sev == "danger":
                st.error(line)
            else:
                st.info(line)
    else:
        st.caption("특이 패턴이 감지되지 않았습니다.")
    st.divider()

    # ─── 3. 포트폴리오 구성 ─────────────────────────────────────
    st.subheader("3. 포트폴리오 구성")
    pc_l, pc_r = st.columns([1, 1])
    with pc_l:
        fig = select_chart("portfolio_composition.donut", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with pc_r:
        fig = select_chart("sector_allocation.treemap", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("섹터 정보가 부족하여 트리맵을 생략했습니다.")
    st.divider()

    # ─── 4. 수익률 분석 ─────────────────────────────────────────
    if "return_rate" in df_filtered.columns and df_filtered["return_rate"].notna().any():
        st.subheader("4. 수익률 분석")
        fig = select_chart("return_analysis.horizontal_bar", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.divider()

    # ─── 5. 리스크 ──────────────────────────────────────────────
    st.subheader("5. 리스크")
    rc_l, rc_r = st.columns([2, 1])
    with rc_l:
        fig = select_chart("concentration.bar", df_filtered)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with rc_r:
        st.markdown("**집중도 요약**")
        st.write(f"- Top1: **{conc['top1_pct']:.1f}%** ({conc['top1_name'] or '-'})")
        st.write(f"- Top3: **{conc['top3_pct']:.1f}%**")
        st.write(f"- Top5: **{conc['top5_pct']:.1f}%**")
        if loss["loss_count"]:
            st.write(f"- 손실 종목: **{loss['loss_count']}개**")
            st.write(f"- 손실 합계: **{format_currency(loss['loss_value'])}**")
    st.divider()

    # ─── 6. 종목 상세 ───────────────────────────────────────────
    st.subheader("6. 종목 상세 (전체)")
    cols_show = [c for c in ["name", "ticker", "market", "sector", "quantity",
                             "avg_price", "current_price", "return_rate",
                             "valuation", "weight_pct"] if c in df_filtered.columns]
    label_map = {
        "name": "종목명", "ticker": "티커", "market": "시장", "sector": "섹터",
        "quantity": "수량", "avg_price": "매수가", "current_price": "현재가",
        "return_rate": "수익률(%)", "valuation": "평가금액", "weight_pct": "비중(%)",
    }
    show = df_filtered[cols_show].copy()
    if "weight_pct" in show.columns:
        show = show.sort_values("weight_pct", ascending=False)
    show.columns = [label_map[c] for c in cols_show]
    st.dataframe(show, use_container_width=True, hide_index=True, height=400)
    st.divider()

    # ─── 7. 펀더멘털 & 컨센서스 (네이버 실데이터) ───────────────
    if fund_df is not None and not fund_df.empty:
        st.subheader("7. 종목별 펀더멘털 & 컨센서스")
        st.caption("네이버 금융 실시간 — PER/PBR·외국인 보유율·증권사 목표주가·투자의견")
        fund_show = fund_df.copy()
        fund_show["PER"] = fund_show["PER"].map(lambda v: f"{v:.1f}배" if pd.notna(v) else "-")
        fund_show["PBR"] = fund_show["PBR"].map(lambda v: f"{v:.2f}배" if pd.notna(v) else "-")
        fund_show["외국인보유율"] = fund_show["외국인보유율"].map(
            lambda v: f"{v:.1f}%" if pd.notna(v) else "-")
        fund_show["목표주가"] = fund_show["목표주가"].map(
            lambda v: f"{v:,.0f}원" if pd.notna(v) else "-")
        fund_show["상승여력"] = fund_show["상승여력"].map(
            lambda v: f"{v:+.1f}%" if pd.notna(v) else "-")
        fund_show["투자의견"] = fund_show["투자의견"].map(_recomm_label)
        st.dataframe(fund_show, use_container_width=True, hide_index=True)
        st.caption("📌 목표주가·투자의견은 증권사 컨센서스 평균이며 투자 권유가 아닙니다.")
        disclaimer_no = 8
    else:
        disclaimer_no = 7

    st.divider()

    # ─── 면책 ───────────────────────────────────────────────────
    st.subheader(f"{disclaimer_no}. 면책 사항")
    for line in DISCLAIMER_LINES:
        st.caption(f"• {line}")
    st.caption(f"*Generated by AlphaFolio · {now}*")


if __name__ == "__main__":
    main()
else:
    main()
