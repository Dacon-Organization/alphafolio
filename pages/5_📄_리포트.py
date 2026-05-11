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


def _build_skills_section() -> str:
    """Skills snapshot → 마크다운 섹션 문자열 반환."""
    from pathlib import Path as _Path
    from src.pipeline.skills_trace import snapshot as _snap

    _SKILLS_ROOT = _Path(__file__).resolve().parent.parent / "skills"
    _DOMAINS = ["parsing", "analysis", "viz", "insight", "report"]

    usages = _snap()
    if not usages:
        return "\n## 📐 본 분석에 사용된 Skills\n\n> 분석 미실행 — Skills 데이터 없음\n"

    # skills/ 디렉토리에서 전체 skill 목록 수집
    all_skills: dict[str, str] = {}  # {path_key: stem}
    try:
        for domain_dir in sorted(_SKILLS_ROOT.iterdir()):
            if not domain_dir.is_dir():
                continue
            domain = domain_dir.name
            for md_file in sorted(domain_dir.glob("*.md")):
                if md_file.stem.upper() == "INDEX":
                    continue
                all_skills[f"{domain}/{md_file.stem}"] = md_file.stem
    except Exception:
        pass

    total = len(all_skills)
    used_count = sum(1 for v in usages.values() if v > 0)

    lines = [f"\n## 📐 본 분석에 사용된 Skills\n\n"]

    for domain in _DOMAINS:
        d_skills = {k: v for k, v in all_skills.items() if k.startswith(f"{domain}/")}
        used_d = [k for k in d_skills if usages.get(k, 0) > 0]
        lines.append(f"### {domain} ({len(used_d)}/{len(d_skills)})\n\n")
        for key in sorted(d_skills.keys(), key=lambda k: -usages.get(k, 0)):
            hit = usages.get(key, 0)
            if hit > 0:
                lines.append(f"- `{key}.md` — {hit}회\n")
            else:
                lines.append(f"- ~~`{key}.md`~~ (미사용)\n")
        lines.append("\n")

    lines.append(f"> 총 {total}개 Skills 중 **{used_count}개** 활용됨\n")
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

    w("## 5. 면책 사항\n\n")
    for line in DISCLAIMER_LINES:
        w(f"- {line}\n")
    w(f"\n---\n*Generated by AlphaFolio · {now}*\n")
    return buf.getvalue()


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

    # ─── 헤더 + 다운로드 (우측 정렬) ────────────────────────────
    md_text = _build_markdown(df_filtered, summary, insights, conc, loss)
    md_text += _build_skills_section()
    trace.record("report/export-rules", "MD + CSV 파일명 규칙 + utf-8-sig BOM 적용")
    csv_text = df_filtered.to_csv(index=False, encoding="utf-8-sig")
    filename = st.session_state.get("filename", "(unknown)")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    head_l, head_r = st.columns([3, 2])
    with head_l:
        st.title("📄 포트폴리오 리포트")
        st.caption(f"데이터: `{filename}` · 생성 시각: {now} (KST)")
    with head_r:
        st.markdown("<div style='height:24px;'></div>", unsafe_allow_html=True)
        bcol_l, bcol_r = st.columns(2)
        with bcol_l:
            st.download_button(
                "📥 Markdown",
                data=md_text.encode("utf-8"),
                file_name=f"alphafolio_report_{datetime.now().strftime('%Y%m%d_%H%M')}.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with bcol_r:
            st.download_button(
                "📥 CSV",
                data=csv_text.encode("utf-8-sig"),
                file_name=f"alphafolio_stocks_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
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

    # ─── 7. 면책 ────────────────────────────────────────────────
    st.subheader("7. 면책 사항")
    for line in DISCLAIMER_LINES:
        st.caption(f"• {line}")
    st.caption(f"*Generated by AlphaFolio · {now}*")


if __name__ == "__main__":
    main()
else:
    main()
