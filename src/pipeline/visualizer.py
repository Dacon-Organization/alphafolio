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


def grouped_bar_sector_returns(df: pd.DataFrame) -> go.Figure | None:
    """섹터별 평균 수익률 그룹 바.

    Spec: skills/viz/chart-selection.md#sector_returns.grouped_bar
    """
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
    colors = [COLORS["success"] if r >= 0 else COLORS["danger"] for r in stats["평균"]]
    fig = go.Figure(go.Bar(
        x=stats["sector"],
        y=stats["평균"],
        marker_color=colors,
        text=[f"{r:+.1f}%" for r in stats["평균"]],
        textposition="outside",
        customdata=stats[["최저", "최고", "종목수"]].values,
        hovertemplate=(
            "<b>%{x}</b><br>평균: %{y:.1f}%<br>"
            "최저: %{customdata[0]:.1f}%<br>"
            "최고: %{customdata[1]:.1f}%<br>"
            "종목 수: %{customdata[2]}<extra></extra>"
        ),
    ))
    fig.add_hline(y=0, line_color="#666", line_width=1)
    fig.update_layout(
        margin=dict(t=30, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="섹터", yaxis_title="평균 수익률 (%)",
        showlegend=False,
    )
    return fig


def waterfall_profit_contribution(df: pd.DataFrame, top_n: int = 15) -> go.Figure | None:
    """종목별 손익 기여도 워터폴.

    Spec: skills/viz/chart-selection.md#profit_contribution.waterfall
    """
    required = {"return_rate", "valuation", "quantity", "avg_price"}
    if not required <= set(df.columns):
        return None
    work = df.dropna(subset=["return_rate", "valuation"]).copy()
    if len(work) < 3:
        return None
    work["pl"] = work["valuation"] - work["quantity"].astype(float) * work["avg_price"]
    # 상위 top_n개 (abs 기준)
    work = work.reindex(work["pl"].abs().nlargest(top_n).index)
    work = work.sort_values("pl", ascending=False)

    fig = go.Figure(go.Waterfall(
        orientation="v",
        x=work["name"].tolist(),
        y=work["pl"].tolist(),
        connector={"line": {"color": "#555"}},
        increasing={"marker": {"color": COLORS["success"]}},
        decreasing={"marker": {"color": COLORS["danger"]}},
        text=[f"{v:+,.0f}" for v in work["pl"]],
        textposition="outside",
    ))
    fig.update_layout(
        margin=dict(t=30, b=40, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        yaxis_title="손익 (원)",
        showlegend=False,
    )
    return fig


def bar_market_comparison(df: pd.DataFrame) -> go.Figure | None:
    """마켓별 자산 비중 바 차트.

    Spec: skills/viz/chart-selection.md#market_comparison.bar
    """
    if "market" not in df.columns or "valuation" not in df.columns:
        return None
    markets = df["market"].dropna().unique()
    if len(markets) < 2:
        return None

    stats = df.groupby("market")["valuation"].sum().reset_index()
    total = stats["valuation"].sum()
    stats["weight_pct"] = stats["valuation"] / total * 100

    palette = [COLORS["primary"], COLORS["success"], COLORS["warning"], COLORS["neutral"]]
    colors = [palette[i % len(palette)] for i in range(len(stats))]

    fig = go.Figure(go.Bar(
        x=stats["market"],
        y=stats["weight_pct"],
        marker_color=colors,
        text=[f"{w:.1f}%" for w in stats["weight_pct"]],
        textposition="outside",
    ))
    fig.update_layout(
        margin=dict(t=30, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        yaxis_title="자산 비중 (%)", xaxis_title="시장",
        showlegend=False,
    )
    return fig


def risk_return_scatter(df: pd.DataFrame) -> go.Figure | None:
    """리스크 vs 수익률 산점도 (x=비중, y=수익률, size=평가금액).

    Spec: skills/viz/chart-selection.md#risk_return.scatter
    스냅샷 데이터에서는 비중을 리스크 축의 근사로 사용 (집중도가 곧 리스크).
    """
    required = {"return_rate", "weight_pct", "valuation"}
    if not required <= set(df.columns):
        return None
    work = df.dropna(subset=["return_rate", "weight_pct"]).copy()
    if len(work) < 3:
        return None

    avg_ret = work["return_rate"].mean()
    avg_w = work["weight_pct"].mean()

    colors = [COLORS["success"] if r >= 0 else COLORS["danger"] for r in work["return_rate"]]
    fig = go.Figure(go.Scatter(
        x=work["weight_pct"],
        y=work["return_rate"],
        mode="markers+text",
        marker=dict(
            size=(work["valuation"] / work["valuation"].max() * 40 + 8).clip(8, 60),
            color=colors,
            line=dict(width=1, color="#222"),
            opacity=0.85,
        ),
        text=work["name"] if "name" in work.columns else None,
        textposition="top center",
        textfont=dict(size=10, color="#FAFAFA"),
        hovertemplate=(
            "<b>%{text}</b><br>비중: %{x:.1f}%<br>수익률: %{y:+.1f}%<extra></extra>"
        ),
    ))
    fig.add_hline(y=avg_ret, line_dash="dot", line_color="#888",
                  annotation_text=f"평균 수익 {avg_ret:+.1f}%", annotation_position="top right")
    fig.add_vline(x=avg_w, line_dash="dot", line_color="#888",
                  annotation_text=f"평균 비중 {avg_w:.1f}%", annotation_position="top right")
    fig.update_layout(
        margin=dict(t=30, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="비중 (%) — 집중도 리스크",
        yaxis_title="수익률 (%)",
        showlegend=False,
    )
    return fig


def concentration_bar(df: pd.DataFrame, top_n: int = 10) -> go.Figure | None:
    """Top-N 종목 비중 누적 바.

    Spec: skills/viz/chart-selection.md#concentration.bar
    """
    if "weight_pct" not in df.columns:
        return None
    work = df.dropna(subset=["weight_pct"]).sort_values("weight_pct", ascending=False).head(top_n)
    if work.empty:
        return None

    cum = work["weight_pct"].cumsum()
    colors = [
        COLORS["danger"] if w >= 20 else (COLORS["warning"] if w >= 10 else COLORS["primary"])
        for w in work["weight_pct"]
    ]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=work["name"],
        y=work["weight_pct"],
        marker_color=colors,
        text=[f"{w:.1f}%" for w in work["weight_pct"]],
        textposition="outside",
        name="비중",
    ))
    fig.add_trace(go.Scatter(
        x=work["name"],
        y=cum,
        mode="lines+markers",
        line=dict(color=COLORS["success"], width=2),
        marker=dict(size=6),
        name="누적 비중",
        yaxis="y2",
    ))
    fig.update_layout(
        margin=dict(t=40, b=20, l=20, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
        font_color="#FAFAFA",
        xaxis_title="",
        yaxis=dict(title="비중 (%)"),
        yaxis2=dict(title="누적 (%)", overlaying="y", side="right", range=[0, 100]),
        legend=dict(orientation="h", y=1.1),
    )
    return fig


def correlation_heatmap(corr_df: pd.DataFrame) -> go.Figure | None:
    """상관계수 히트맵.

    Spec: skills/viz/chart-selection.md#correlation.heatmap
    """
    if corr_df is None or corr_df.empty or corr_df.shape[0] < 2:
        return None
    fig = go.Figure(go.Heatmap(
        z=corr_df.values,
        x=corr_df.columns.tolist(),
        y=corr_df.index.tolist(),
        colorscale="RdYlGn_r",
        zmin=-1, zmax=1,
        text=[[f"{v:.2f}" for v in row] for row in corr_df.values],
        texttemplate="%{text}",
        hovertemplate="%{y} vs %{x}: %{z:.2f}<extra></extra>",
    ))
    fig.update_layout(
        margin=dict(t=20, b=40, l=40, r=20),
        paper_bgcolor=COLORS["bg"], plot_bgcolor=COLORS["bg"],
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
