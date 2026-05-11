"""차트 생성 — 다크 모드 + 한국 관습 색상 (상승=빨강).

스펙:
- skills/viz/chart-selection.md  — 조건 기반 차트 선택
- skills/viz/chart-style.md      — 색상·폰트
- docs/DESIGN.md                  — 디자인 토큰 (단일 진실 공급원)

변경 이력 (2026-05-10):
- 색상 토큰을 utils/colors.py 에서 import (중복 정의 제거)
- 정성적 팔레트: Set2 → DARK_QUALITATIVE (다크 배경 친화)
- 발산형 컬러스케일: RdYlGn → DIVERGING_KR (한국 관습)
- 도넛: 5% 임계 + 중앙 홀 텍스트 (Mint 스타일)
- 막대 라벨 텍스트 색상 다크 친화
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from src.pipeline.skills_trace import uses_skill
from src.utils.colors import (
    COLORS,
    DARK_QUALITATIVE,
    DIVERGING_KR,
    SEMANTIC,
    SURFACE,
    TEXT,
)
from src.utils.formatting import format_currency_compact

# ── 공통 레이아웃 헬퍼 ───────────────────────────────────────────
_BASE_LAYOUT = dict(
    paper_bgcolor=SURFACE["base"],
    plot_bgcolor=SURFACE["base"],
    font=dict(
        color=TEXT["primary"],
        family="'Pretendard Variable', Pretendard, system-ui, sans-serif",
        size=12,
    ),
    margin=dict(t=20, b=20, l=20, r=20),
    transition=dict(duration=250, easing="cubic-out"),
    hoverlabel=dict(
        bgcolor=SURFACE["overlay"],
        bordercolor=SURFACE["overlay"],
        font=dict(color=TEXT["primary"], size=12),
    ),
)


def _apply_base(fig: go.Figure, **overrides) -> go.Figure:
    layout = {**_BASE_LAYOUT, **overrides}
    fig.update_layout(**layout)
    return fig


@uses_skill("viz/chart-style")
def donut_composition(df: pd.DataFrame, top_n: int = 10, others_threshold: float = 5.0) -> go.Figure:
    """종목별 비중 도넛 (Mint 스타일).

    - 5% 미만은 "기타"로 통합 (라벨 겹침 방지)
    - 중앙 홀에 총 종목 수 표시
    """
    if "weight_pct" not in df.columns:
        raise ValueError("weight_pct 컬럼이 필요합니다 (analyzer.compute_weights 선행)")

    work = df.sort_values("weight_pct", ascending=False).copy()
    small = work[work["weight_pct"] < others_threshold]
    large = work[work["weight_pct"] >= others_threshold].head(top_n)

    if len(small) > 0:
        others = pd.DataFrame([{
            "name": f"기타 {len(small)}개",
            "weight_pct": small["weight_pct"].sum(),
        }])
        plot_df = pd.concat([large[["name", "weight_pct"]], others], ignore_index=True)
    else:
        plot_df = large[["name", "weight_pct"]]

    fig = px.pie(
        plot_df, values="weight_pct", names="name",
        hole=0.55,
        color_discrete_sequence=DARK_QUALITATIVE,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        insidetextorientation="radial",
        textfont=dict(color="#0E1117", size=11, family="'Pretendard Variable', sans-serif"),
        marker=dict(line=dict(color=SURFACE["base"], width=2)),
        hovertemplate="<b>%{label}</b><br>비중 %{percent}<extra></extra>",
    )
    # 중앙 홀 텍스트
    total_count = len(df)
    fig.add_annotation(
        text=f"<b>{total_count}</b><br><span style='font-size:11px;color:{TEXT['secondary']}'>종목</span>",
        x=0.5, y=0.5, showarrow=False,
        font=dict(size=22, color=TEXT["primary"], family="'Pretendard Variable', sans-serif"),
    )
    return _apply_base(fig, showlegend=False)


def horizontal_bar_returns(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    """수평 막대 — 한국식 (상승=빨강, 하락=파랑)."""
    work = df.dropna(subset=["return_rate"]).copy()
    work = work.sort_values("return_rate", ascending=True).tail(top_n)

    colors = [SEMANTIC["up"] if r >= 0 else SEMANTIC["down"] for r in work["return_rate"]]
    fig = go.Figure(go.Bar(
        x=work["return_rate"],
        y=work["name"],
        orientation="h",
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in work["return_rate"]],
        textposition="outside",
        textfont=dict(color=TEXT["primary"], size=11),
        cliponaxis=False,  # 라벨 잘림 방지
        hovertemplate="<b>%{y}</b>: %{x:+.2f}%<extra></extra>",
    ))
    fig.add_vline(x=0, line_color=SURFACE["overlay"], line_width=1)
    return _apply_base(
        fig,
        xaxis=dict(title="수익률 (%)", gridcolor=SURFACE["overlay"], zerolinecolor=SURFACE["overlay"]),
        yaxis=dict(title="", gridcolor=SURFACE["overlay"]),
        margin=dict(t=20, b=20, l=20, r=80),  # 우측 라벨 공간 확보
    )


def histogram_returns(df: pd.DataFrame) -> go.Figure:
    work = df.dropna(subset=["return_rate"])
    fig = px.histogram(
        work, x="return_rate", nbins=12,
        color_discrete_sequence=[DARK_QUALITATIVE[0]],
    )
    fig.update_traces(
        marker=dict(line=dict(color=SURFACE["base"], width=1)),
        hovertemplate="구간 %{x}: %{y}종목<extra></extra>",
    )
    return _apply_base(
        fig,
        xaxis=dict(title="수익률 (%)", gridcolor=SURFACE["overlay"]),
        yaxis=dict(title="종목 수", gridcolor=SURFACE["overlay"]),
    )


@uses_skill("viz/layout")
def treemap_sector(df: pd.DataFrame) -> go.Figure | None:
    if "sector" not in df.columns or df["sector"].isna().all():
        return None
    work = df.dropna(subset=["sector", "weight_pct"]).copy()
    if work.empty:
        return None
    fig = px.treemap(
        work,
        path=[px.Constant("전체"), "market", "sector", "name"],
        values="weight_pct",
        color="return_rate" if "return_rate" in work.columns else None,
        color_continuous_scale=DIVERGING_KR,
        color_continuous_midpoint=0,
    )
    fig.update_traces(
        marker=dict(line=dict(color=SURFACE["base"], width=2)),
        textfont=dict(color=TEXT["primary"], family="'Pretendard Variable', sans-serif"),
        hovertemplate="<b>%{label}</b><br>비중 %{value:.1f}%<extra></extra>",
    )
    return _apply_base(fig)


def grouped_bar_sector_returns(df: pd.DataFrame) -> go.Figure | None:
    if "sector" not in df.columns or df["sector"].isna().all():
        return None
    if "return_rate" not in df.columns or df["return_rate"].isna().all():
        return None
    work = df.dropna(subset=["sector", "return_rate"]).copy()
    if work["sector"].nunique() < 2:
        return None

    stats = (
        work.groupby("sector")["return_rate"]
        .agg(평균="mean", 최저="min", 최고="max", 종목수="count")
        .reset_index()
        .sort_values("평균", ascending=False)
    )
    colors = [SEMANTIC["up"] if r >= 0 else SEMANTIC["down"] for r in stats["평균"]]
    fig = go.Figure(go.Bar(
        x=stats["sector"],
        y=stats["평균"],
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in stats["평균"]],
        textposition="outside",
        textfont=dict(color=TEXT["primary"]),
        cliponaxis=False,
        customdata=stats[["최저", "최고", "종목수"]].values,
        hovertemplate=(
            "<b>%{x}</b><br>평균 %{y:.1f}%<br>"
            "최저 %{customdata[0]:.1f}% · 최고 %{customdata[1]:.1f}%<br>"
            "%{customdata[2]}종목<extra></extra>"
        ),
    ))
    fig.add_hline(y=0, line_color=SURFACE["overlay"], line_width=1)
    return _apply_base(
        fig,
        xaxis=dict(title="섹터", gridcolor=SURFACE["overlay"]),
        yaxis=dict(title="평균 수익률 (%)", gridcolor=SURFACE["overlay"]),
        showlegend=False,
        margin=dict(t=30, b=20, l=20, r=20),
    )


def waterfall_profit_contribution(df: pd.DataFrame, top_n: int = 15) -> go.Figure | None:
    required = {"return_rate", "valuation", "quantity", "avg_price"}
    if not required <= set(df.columns):
        return None
    work = df.dropna(subset=["return_rate", "valuation"]).copy()
    if len(work) < 3:
        return None
    work["pl"] = work["valuation"] - work["quantity"].astype(float) * work["avg_price"]
    work = work.reindex(work["pl"].abs().nlargest(top_n).index)
    work = work.sort_values("pl", ascending=False)

    fig = go.Figure(go.Waterfall(
        orientation="v",
        x=work["name"].tolist(),
        y=work["pl"].tolist(),
        connector={"line": {"color": SURFACE["overlay"]}},
        increasing={"marker": {"color": SEMANTIC["up"]}},
        decreasing={"marker": {"color": SEMANTIC["down"]}},
        text=[format_currency_compact(v) for v in work["pl"]],
        textposition="outside",
        textfont=dict(color=TEXT["primary"], size=10),
    ))
    return _apply_base(
        fig,
        yaxis=dict(title="손익 (원)", gridcolor=SURFACE["overlay"]),
        xaxis=dict(gridcolor=SURFACE["overlay"]),
        showlegend=False,
        margin=dict(t=30, b=40, l=20, r=20),
    )


def bar_market_comparison(df: pd.DataFrame) -> go.Figure | None:
    if "market" not in df.columns or "valuation" not in df.columns:
        return None
    markets = df["market"].dropna().unique()
    if len(markets) < 2:
        return None

    stats = df.groupby("market")["valuation"].sum().reset_index()
    total = stats["valuation"].sum()
    stats["weight_pct"] = stats["valuation"] / total * 100

    colors = [DARK_QUALITATIVE[i % len(DARK_QUALITATIVE)] for i in range(len(stats))]

    fig = go.Figure(go.Bar(
        x=stats["market"],
        y=stats["weight_pct"],
        marker_color=colors,
        text=[f"{w:.1f}%" for w in stats["weight_pct"]],
        textposition="outside",
        textfont=dict(color=TEXT["primary"]),
        cliponaxis=False,
        hovertemplate="<b>%{x}</b><br>비중 %{y:.1f}%<extra></extra>",
    ))
    return _apply_base(
        fig,
        yaxis=dict(title="자산 비중 (%)", gridcolor=SURFACE["overlay"]),
        xaxis=dict(title="시장"),
        showlegend=False,
        margin=dict(t=30, b=20, l=20, r=20),
    )


def risk_return_scatter(df: pd.DataFrame) -> go.Figure | None:
    required = {"return_rate", "weight_pct", "valuation"}
    if not required <= set(df.columns):
        return None
    work = df.dropna(subset=["return_rate", "weight_pct"]).copy()
    if len(work) < 3:
        return None

    avg_ret = work["return_rate"].mean()
    avg_w = work["weight_pct"].mean()

    colors = [SEMANTIC["up"] if r >= 0 else SEMANTIC["down"] for r in work["return_rate"]]
    fig = go.Figure(go.Scatter(
        x=work["weight_pct"],
        y=work["return_rate"],
        mode="markers+text",
        marker=dict(
            size=(work["valuation"] / work["valuation"].max() * 40 + 8).clip(8, 60),
            color=colors,
            line=dict(width=1, color=SURFACE["overlay"]),
            opacity=0.85,
        ),
        text=work["name"] if "name" in work.columns else None,
        textposition="top center",
        textfont=dict(size=10, color=TEXT["primary"]),
        hovertemplate="<b>%{text}</b><br>비중 %{x:.1f}% · 수익률 %{y:+.1f}%<extra></extra>",
    ))
    fig.add_hline(y=avg_ret, line_dash="dot", line_color=TEXT["tertiary"],
                  annotation_text=f"평균 {avg_ret:+.1f}%",
                  annotation_position="top right",
                  annotation_font=dict(color=TEXT["secondary"]))
    fig.add_vline(x=avg_w, line_dash="dot", line_color=TEXT["tertiary"],
                  annotation_text=f"평균 {avg_w:.1f}%",
                  annotation_position="top right",
                  annotation_font=dict(color=TEXT["secondary"]))
    return _apply_base(
        fig,
        xaxis=dict(title="비중 (%) — 집중도 리스크", gridcolor=SURFACE["overlay"]),
        yaxis=dict(title="수익률 (%)", gridcolor=SURFACE["overlay"]),
        showlegend=False,
        margin=dict(t=30, b=20, l=20, r=20),
    )


def concentration_bar(df: pd.DataFrame, top_n: int = 10) -> go.Figure | None:
    if "weight_pct" not in df.columns:
        return None
    work = df.dropna(subset=["weight_pct"]).sort_values("weight_pct", ascending=False).head(top_n)
    if work.empty:
        return None

    cum = work["weight_pct"].cumsum()
    # 한국 관습: 위험(20%↑)=빨강, 주의(10~20%)=주황, 안전=파랑
    colors = [
        SEMANTIC["up"] if w >= 20 else (COLORS["warning"] if w >= 10 else SEMANTIC["down"])
        for w in work["weight_pct"]
    ]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=work["name"],
        y=work["weight_pct"],
        marker_color=colors,
        text=[f"{w:.1f}%" for w in work["weight_pct"]],
        textposition="outside",
        textfont=dict(color=TEXT["primary"], size=11),
        cliponaxis=False,
        name="비중",
        hovertemplate="<b>%{x}</b><br>비중 %{y:.1f}%<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=work["name"],
        y=cum,
        mode="lines+markers",
        line=dict(color=DARK_QUALITATIVE[1], width=2),
        marker=dict(size=6),
        name="누적 비중",
        yaxis="y2",
        hovertemplate="누적 %{y:.1f}%<extra></extra>",
    ))
    return _apply_base(
        fig,
        xaxis=dict(title="", gridcolor=SURFACE["overlay"], tickangle=-30),
        yaxis=dict(title="비중 (%)", gridcolor=SURFACE["overlay"]),
        yaxis2=dict(title="누적 (%)", overlaying="y", side="right", range=[0, 100],
                    gridcolor="rgba(0,0,0,0)"),
        legend=dict(orientation="h", y=1.12, x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT["secondary"])),
        margin=dict(t=50, b=80, l=20, r=20),
    )


def correlation_heatmap(corr_df: pd.DataFrame) -> go.Figure | None:
    if corr_df is None or corr_df.empty or corr_df.shape[0] < 2:
        return None
    fig = go.Figure(go.Heatmap(
        z=corr_df.values,
        x=corr_df.columns.tolist(),
        y=corr_df.index.tolist(),
        colorscale=DIVERGING_KR,
        zmin=-1, zmax=1, zmid=0,
        text=[[f"{v:.2f}" for v in row] for row in corr_df.values],
        texttemplate="%{text}",
        hovertemplate="%{y} ↔ %{x}: %{z:.2f}<extra></extra>",
    ))
    return _apply_base(fig, margin=dict(t=20, b=40, l=40, r=20))


@uses_skill(
    "viz/chart-selection",
    context_fn=lambda chart_id, df: f"select_chart({chart_id})",
)
def select_chart(chart_id: str, df: pd.DataFrame) -> go.Figure | None:
    """id 기반 디스패치."""
    dispatch = {
        "portfolio_composition.donut": donut_composition,
        "return_analysis.horizontal_bar": horizontal_bar_returns,
        "return_distribution.histogram": histogram_returns,
        "sector_allocation.treemap": treemap_sector,
        "sector_returns.grouped_bar": grouped_bar_sector_returns,
        "profit_contribution.waterfall": waterfall_profit_contribution,
        "market_comparison.bar": bar_market_comparison,
        "risk_return.scatter": risk_return_scatter,
        "concentration.bar": concentration_bar,
    }
    fn = dispatch.get(chart_id)
    if fn is None:
        return None
    try:
        return fn(df)
    except Exception:
        return None
