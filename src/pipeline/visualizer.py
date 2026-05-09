"""차트 생성 — 풀 구현 (chart-selection.md 반영).

Spec:
- skills/viz/chart-selection.md  — 조건 기반 차트 선택
- skills/viz/chart-style.md      — 색상·폰트
- skills/viz/layout.md           — 페이지 레이아웃
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


COLORS = {
    "primary": "#3B82F6",
    "success": "#639922",
    "danger": "#E24B4A",
    "warning": "#F59E0B",
    "neutral": "#6B7280",
    "bg": "#0E1117",
    "bg_secondary": "#1A1F2E",
    "text": "#FAFAFA",
}


def donut_composition(df: pd.DataFrame, top_n: int = 10, others_threshold: float = 2.0) -> go.Figure:
    """종목별 비중 도넛.

    Spec: skills/viz/chart-selection.md#portfolio_composition.donut
    - 상위 N개 + '기타'
    - 비중 < threshold 는 '기타'로 합산
    """
    if "weight_pct" not in df.columns:
        raise ValueError("weight_pct 컬럼이 필요합니다 (analyzer.compute_weights 선행)")
    work = df.sort_values("weight_pct", ascending=False).copy()
    small = work[work["weight_pct"] < others_threshold]
    large = work[work["weight_pct"] >= others_threshold].head(top_n)
    if len(small) > 0:
        others = pd.DataFrame([{
            "name": f"기타 ({len(small)}종목)",
            "weight_pct": small["weight_pct"].sum(),
        }])
        plot_df = pd.concat([large[["name", "weight_pct"]], others], ignore_index=True)
    else:
        plot_df = large[["name", "weight_pct"]]

    fig = px.pie(
        plot_df, values="weight_pct", names="name",
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(textposition="inside", textinfo="percent+label")
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"],
        plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        showlegend=False,
    )
    return fig


def horizontal_bar_returns(df: pd.DataFrame, top_n: int = 20) -> go.Figure:
    """Spec: skills/viz/chart-selection.md#return_analysis.horizontal_bar"""
    work = df.dropna(subset=["return_rate"]).copy()
    work = work.sort_values("return_rate", ascending=True).tail(top_n)
    colors = [COLORS["success"] if r >= 0 else COLORS["danger"] for r in work["return_rate"]]
    fig = go.Figure(go.Bar(
        x=work["return_rate"], y=work["name"],
        orientation="h",
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in work["return_rate"]],
        textposition="outside",
    ))
    fig.add_vline(x=0, line_color="#666", line_width=1)
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="수익률 (%)", yaxis_title="",
    )
    return fig


def histogram_returns(df: pd.DataFrame) -> go.Figure:
    """Spec: skills/viz/chart-selection.md#return_distribution.histogram"""
    work = df.dropna(subset=["return_rate"])
    fig = px.histogram(work, x="return_rate", nbins=7,
                       color_discrete_sequence=[COLORS["primary"]])
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="수익률 (%)", yaxis_title="종목 수",
    )
    return fig


def treemap_sector(df: pd.DataFrame) -> go.Figure | None:
    """Spec: skills/viz/chart-selection.md#sector_allocation.treemap

    섹터 정보 부족 시 None 반환 (호출 측에서 fallback).
    """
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
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
    )
    fig.update_layout(
        margin=dict(t=20, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
    )
    return fig


def select_chart(chart_id: str, df: pd.DataFrame) -> go.Figure | None:
    """Spec: skills/viz/chart-selection.md — id 기반 디스패치."""
    dispatch = {
        "portfolio_composition.donut": donut_composition,
        "return_analysis.horizontal_bar": horizontal_bar_returns,
        "return_distribution.histogram": histogram_returns,
        "sector_allocation.treemap": treemap_sector,
    }
    fn = dispatch.get(chart_id)
    if fn is None:
        return None
    try:
        return fn(df)
    except Exception:
        return None
