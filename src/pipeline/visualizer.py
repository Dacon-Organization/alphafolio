"""차트 생성.

Spec:
- skills/viz/chart-selection.md  — 조건 기반 차트 선택 (M2)
- skills/viz/chart-style.md      — 색상·폰트
- skills/viz/layout.md           — 페이지 레이아웃

M1: 도넛 차트 1개만.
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
