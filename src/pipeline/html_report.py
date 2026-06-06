"""시각화 포함 HTML 리포트 생성 (A3).

Plotly 차트를 인터랙티브 그대로 임베드한 자체 완결형 HTML 을 만든다.
- plotly.js 는 CDN 1회 로드(파일 경량), 각 차트는 include_plotlyjs=False
- 다크 테마(대시보드와 동일 톤), 인쇄 시 PDF 변환 친화 레이아웃
- kaleido(정적 이미지) 불필요 — 의존성 0 추가

Spec: skills/report/export-rules.md (시각화 포함 export 확장)
"""
from __future__ import annotations

import html
from datetime import datetime

import plotly.graph_objects as go

_PLOTLY_CDN = "https://cdn.plot.ly/plotly-2.35.2.min.js"

_CSS = """
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:'Pretendard','Apple SD Gothic Neo',system-ui,sans-serif;
  background:#0E1117; color:#E6EDF3; padding:32px 24px; line-height:1.6; }
.wrap { max-width:1080px; margin:0 auto; }
h1 { font-size:1.9rem; color:#fff; margin-bottom:4px; }
.meta { color:#8B949E; font-size:0.85rem; margin-bottom:24px; }
h2 { font-size:1.2rem; color:#fff; margin:32px 0 12px; padding-bottom:8px;
  border-bottom:1px solid #21262D; }
.kpi-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
  gap:12px; margin-bottom:8px; }
.kpi { background:#161B22; border:1px solid #21262D; border-radius:12px; padding:16px; }
.kpi .label { font-size:0.78rem; color:#8B949E; }
.kpi .value { font-size:1.5rem; font-weight:700; color:#fff; margin-top:4px; }
.kpi .delta { font-size:0.8rem; margin-top:2px; }
.up { color:#F85149; } .down { color:#58A6FF; } .muted { color:#8B949E; }
.card { background:#161B22; border:1px solid #21262D; border-radius:12px;
  padding:16px; margin-bottom:16px; }
.card .cap { font-size:0.85rem; color:#8B949E; margin-bottom:8px; }
.charts-2 { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
@media (max-width:820px){ .charts-2 { grid-template-columns:1fr; } }
.insight { background:#161B22; border-left:3px solid #58A6FF; border-radius:8px;
  padding:10px 14px; margin-bottom:8px; font-size:0.9rem; }
.insight.warning { border-left-color:#D29922; }
.insight.success { border-left-color:#3FB950; }
.insight.danger { border-left-color:#F85149; }
table { width:100%; border-collapse:collapse; font-size:0.85rem; }
th,td { padding:8px 10px; border-bottom:1px solid #21262D; text-align:right; }
th:first-child,td:first-child { text-align:left; }
th { color:#8B949E; font-weight:600; }
.disclaimer { margin-top:32px; padding:16px; background:#161B22;
  border:1px solid #21262D; border-radius:12px; font-size:0.78rem; color:#8B949E; }
.footer { margin-top:24px; text-align:center; color:#484F58; font-size:0.75rem; }
@media print { body { background:#fff; color:#111; } .card,.kpi,.insight { break-inside:avoid; } }
"""


def _fig_div(fig: go.Figure, first: bool) -> str:
    """Plotly figure → 임베드 가능한 div HTML."""
    if fig is None:
        return ""
    return fig.to_html(
        full_html=False,
        include_plotlyjs=False,  # CDN 1회 로드로 통일
        config={"displayModeBar": False, "responsive": True},
        default_height="360px",
    )


def _kpi(label: str, value: str, delta: str = "", cls: str = "muted") -> str:
    d = f'<div class="delta {cls}">{html.escape(delta)}</div>' if delta else ""
    return (f'<div class="kpi"><div class="label">{html.escape(label)}</div>'
            f'<div class="value">{html.escape(value)}</div>{d}</div>')


def build_html_report(
    *,
    title: str,
    filename: str,
    summary: dict,
    insights: list[dict],
    charts: list[tuple[str, go.Figure]],
    disclaimer_lines: list[str],
    extra_sections: list[tuple[str, list[tuple[str, go.Figure]]]] | None = None,
) -> str:
    """시각화 포함 HTML 리포트 문자열 생성.

    charts: [(캡션, fig), ...] — 기본 구성 섹션에 2열 그리드로 배치.
    extra_sections: [(섹션제목, [(캡션, fig), ...]), ...] — 시계열 등 추가 섹션.
    """
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    parts: list[str] = []

    # KPI
    pl = summary.get("total_pl", 0)
    pl_cls = "up" if pl >= 0 else "down"
    kpis = [
        _kpi("총 평가금액", f"{summary.get('total_valuation', 0):,.0f}원"),
        _kpi("총 손익", f"{pl:,.0f}원", f"{summary.get('total_return_pct', 0):+.2f}%", pl_cls),
        _kpi("종목 수", f"{summary.get('stock_count', 0)}종목",
             f"수익 {summary.get('profitable_count', 0)} · 손실 {summary.get('losing_count', 0)}", "muted"),
        _kpi("승률", f"{summary.get('profitable_ratio', 0):.0f}%"),
    ]
    parts.append('<h2>1. 핵심 지표</h2><div class="kpi-grid">' + "".join(kpis) + "</div>")

    # 인사이트
    if insights:
        sev_map = {"warning": "warning", "success": "success", "danger": "danger"}
        items = []
        for c in insights[:6]:
            cls = sev_map.get(c.get("severity", "info"), "")
            items.append(
                f'<div class="insight {cls}">{html.escape(c.get("icon",""))} '
                f'<b>{html.escape(c.get("title",""))}</b> — {html.escape(c.get("message",""))}</div>'
            )
        parts.append("<h2>2. 인사이트 요약</h2>" + "".join(items))

    # 기본 차트 (2열)
    plotly_loaded = False
    if charts:
        parts.append("<h2>3. 포트폴리오 시각화</h2>")
        cells = []
        for cap, fig in charts:
            if fig is None:
                continue
            div = _fig_div(fig, not plotly_loaded)
            plotly_loaded = True
            cells.append(f'<div class="card"><div class="cap">{html.escape(cap)}</div>{div}</div>')
        # 2열 그리드로 묶기
        parts.append('<div class="charts-2">' + "".join(cells) + "</div>")

    # 추가 섹션 (시계열 등)
    if extra_sections:
        sec_no = 4
        for sec_title, sec_charts in extra_sections:
            valid = [(c, f) for c, f in sec_charts if f is not None]
            if not valid:
                continue
            parts.append(f"<h2>{sec_no}. {html.escape(sec_title)}</h2>")
            cells = []
            for cap, fig in valid:
                div = _fig_div(fig, not plotly_loaded)
                plotly_loaded = True
                cells.append(f'<div class="card"><div class="cap">{html.escape(cap)}</div>{div}</div>')
            parts.append('<div class="charts-2">' + "".join(cells) + "</div>")
            sec_no += 1

    # 면책
    disc = "".join(f"<div>• {html.escape(l)}</div>" for l in disclaimer_lines)
    parts.append(f'<div class="disclaimer"><b>⚠️ 투자 유의사항</b>{disc}</div>')

    body = "".join(parts)
    return f"""<!DOCTYPE html>
<html lang="ko"><head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(title)}</title>
<script src="{_PLOTLY_CDN}"></script>
<style>{_CSS}</style>
</head><body><div class="wrap">
<h1>📄 {html.escape(title)}</h1>
<div class="meta">데이터: {html.escape(filename)} · 생성 시각: {now} (KST) · Generated by AlphaFolio</div>
{body}
<div class="footer">AlphaFolio — Skills.md 기반 투자 대시보드 · 이 리포트는 통계 요약이며 투자 자문이 아닙니다.</div>
</div></body></html>"""
