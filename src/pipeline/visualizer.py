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
from src.utils.colors import get_palette
from src.utils.formatting import format_currency_compact


# ── 테마 토큰 런타임 언패킹 ──────────────────────────────────────
# 각 차트 함수 진입부에서 호출해 라이트/다크(st.context.theme.type)에 즉시 반응한다.
def _tok():
    p = get_palette()
    return (
        p["surface"], p["text"], p["semantic"],
        p["qualitative"], p["diverging"], p["colors"],
    )


# ── 테마 토큰 프록시 ─────────────────────────────────────────────
# 모듈 레벨 SURFACE/TEXT/... 를 프록시로 두면 차트 함수 본문(SURFACE["base"] 등)을
# 한 줄도 고치지 않고 호출 시점의 팔레트로 해석된다 → 라이트/다크 즉시 전환.
class _ThemeDict:
    """get_palette()[key] 딕셔너리에 런타임 위임."""

    __slots__ = ("_key",)

    def __init__(self, key: str) -> None:
        self._key = key

    def __getitem__(self, k):
        return get_palette()[self._key][k]

    def get(self, k, default=None):
        return get_palette()[self._key].get(k, default)


class _ThemeList(list):
    """get_palette()[key] 리스트에 런타임 위임.

    list 를 상속해 Plotly 의 isinstance(list) 검증·list() 변환을 모두 통과시키되,
    내용은 매 접근마다 현재 팔레트로 갱신한다.
    """

    __slots__ = ("_key",)

    def __init__(self, key: str) -> None:
        self._key = key
        super().__init__()

    def _live(self):
        return get_palette()[self._key]

    def __getitem__(self, i):
        return self._live()[i]

    def __len__(self):
        return len(self._live())

    def __iter__(self):
        return iter(self._live())


SURFACE = _ThemeDict("surface")
TEXT = _ThemeDict("text")
SEMANTIC = _ThemeDict("semantic")
COLORS = _ThemeDict("colors")
DARK_QUALITATIVE = _ThemeList("qualitative")
DIVERGING_KR = _ThemeList("diverging")


# ── 공통 레이아웃 헬퍼 (테마별 런타임 생성) ─────────────────────────
def _base_layout() -> dict:
    surface, text, *_ = _tok()
    return dict(
        paper_bgcolor=surface["base"],
        plot_bgcolor=surface["base"],
        font=dict(
            color=text["primary"],
            family="'Pretendard Variable', Pretendard, system-ui, sans-serif",
            size=12,
        ),
        margin=dict(t=20, b=20, l=20, r=20),
        transition=dict(duration=250, easing="cubic-out"),
        hoverlabel=dict(
            bgcolor=surface["overlay"],
            bordercolor=surface["overlay"],
            font=dict(color=text["primary"], size=12),
        ),
    )


def _apply_base(fig: go.Figure, **overrides) -> go.Figure:
    layout = {**_base_layout(), **overrides}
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
    # 컬러바에 원시 컬럼명(return_rate) 노출 방지
    fig.update_layout(coloraxis_colorbar=dict(title="수익률(%)"))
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
    # USD 자산은 fx_rate(고정 환율)로 원가도 환산 — valuation(KRW)과 기준 일치
    from src.utils.fx import fx_series
    fx = work["fx_rate"] if "fx_rate" in work.columns else fx_series(work)
    work["pl"] = work["valuation"] - work["quantity"].astype(float) * work["avg_price"] * fx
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


# ═══════════════════════════════════════════════════════════════════
# 시간축 차트 (A2) — 시계열·거래·배당 데이터 기반
# ═══════════════════════════════════════════════════════════════════
from plotly.subplots import make_subplots  # noqa: E402


@uses_skill("viz/chart-style", "analysis/advanced-metrics")
def equity_curve_chart(equity: pd.Series, drawdown: pd.Series | None = None) -> go.Figure | None:
    """포트폴리오 자산곡선 + (옵션) 하단 수중곡선(낙폭) 서브플롯."""
    if equity is None or equity.empty:
        return None
    has_dd = drawdown is not None and not drawdown.empty
    if has_dd:
        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06,
            row_heights=[0.72, 0.28],
            subplot_titles=("포트폴리오 평가금액", "낙폭 (Drawdown)"),
        )
    else:
        fig = go.Figure()

    line = go.Scatter(
        x=equity.index, y=equity.values, mode="lines",
        line=dict(color=DARK_QUALITATIVE[0], width=2),
        fill="tozeroy", fillcolor="rgba(56,139,253,0.10)",
        name="평가금액",
        hovertemplate="%{x|%Y-%m-%d}<br>%{y:,.0f}원<extra></extra>",
    )
    if has_dd:
        fig.add_trace(line, row=1, col=1)
        fig.add_trace(go.Scatter(
            x=drawdown.index, y=drawdown.values, mode="lines",
            line=dict(color=SEMANTIC["down"], width=1),
            fill="tozeroy", fillcolor="rgba(59,130,246,0.18)",
            name="낙폭",
            hovertemplate="%{x|%Y-%m-%d}<br>낙폭 %{y:.1f}%<extra></extra>",
        ), row=2, col=1)
        fig.update_yaxes(title_text="원", gridcolor=SURFACE["overlay"], row=1, col=1)
        fig.update_yaxes(title_text="%", gridcolor=SURFACE["overlay"], row=2, col=1)
        fig.update_xaxes(gridcolor=SURFACE["overlay"], row=2, col=1)
    else:
        fig.add_trace(line)
        fig.update_yaxes(title_text="원", gridcolor=SURFACE["overlay"])
    fig = _apply_base(fig, showlegend=False, margin=dict(t=40, b=20, l=20, r=20))
    if has_dd:  # subplot 제목 색상 보정
        for ann in fig.layout.annotations:
            ann.font.color = TEXT["secondary"]
            ann.font.size = 12
    return fig


@uses_skill("viz/chart-style", "analysis/benchmarks")
def benchmark_compare_chart(compare_df: pd.DataFrame) -> go.Figure | None:
    """포트폴리오 vs 벤치마크 누적수익률(시작=100) 멀티라인."""
    if compare_df is None or compare_df.empty:
        return None
    fig = go.Figure()
    palette = {"포트폴리오": SEMANTIC["up"]}
    for i, col in enumerate(compare_df.columns):
        color = palette.get(col, DARK_QUALITATIVE[(i + 1) % len(DARK_QUALITATIVE)])
        width = 3 if col == "포트폴리오" else 1.6
        dash = "solid" if col == "포트폴리오" else "dot"
        fig.add_trace(go.Scatter(
            x=compare_df.index, y=compare_df[col], mode="lines", name=col,
            line=dict(color=color, width=width, dash=dash),
            hovertemplate=f"<b>{col}</b><br>%{{x|%Y-%m-%d}}: %{{y:.1f}}<extra></extra>",
        ))
    fig.add_hline(y=100, line_dash="dot", line_color=TEXT["tertiary"], line_width=1)
    return _apply_base(
        fig,
        yaxis=dict(title="누적수익률 (시작=100)", gridcolor=SURFACE["overlay"]),
        xaxis=dict(gridcolor=SURFACE["overlay"]),
        legend=dict(orientation="h", y=1.1, x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT["secondary"])),
        margin=dict(t=40, b=20, l=20, r=20),
    )


@uses_skill("viz/chart-style", "analysis/advanced-metrics")
def rolling_metrics_chart(roll_df: pd.DataFrame) -> go.Figure | None:
    """롤링 변동성(좌축) + 롤링 샤프(우축) 이중 라인."""
    if roll_df is None or roll_df.empty:
        return None
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=roll_df.index, y=roll_df["volatility"], mode="lines", name="변동성(연%)",
        line=dict(color=COLORS["warning"], width=1.8),
        hovertemplate="%{x|%Y-%m-%d}<br>변동성 %{y:.1f}%<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=roll_df.index, y=roll_df["sharpe"], mode="lines", name="샤프",
        line=dict(color=DARK_QUALITATIVE[2], width=1.8), yaxis="y2",
        hovertemplate="%{x|%Y-%m-%d}<br>샤프 %{y:.2f}<extra></extra>",
    ))
    return _apply_base(
        fig,
        yaxis=dict(title="변동성 (연%)", gridcolor=SURFACE["overlay"]),
        yaxis2=dict(title="샤프", overlaying="y", side="right",
                    gridcolor="rgba(0,0,0,0)"),
        xaxis=dict(gridcolor=SURFACE["overlay"]),
        legend=dict(orientation="h", y=1.12, x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT["secondary"])),
        margin=dict(t=40, b=20, l=20, r=20),
    )


@uses_skill("viz/chart-style", "analysis/income-analysis")
def dividend_monthly_chart(by_month: pd.DataFrame) -> go.Figure | None:
    """월별 배당 수령액(KRW) 막대."""
    if by_month is None or by_month.empty:
        return None
    fig = go.Figure(go.Bar(
        x=by_month["month"], y=by_month["amount_krw"],
        marker_color=COLORS.get("warning", "#F59E0B"),
        text=[format_currency_compact(v) for v in by_month["amount_krw"]],
        textposition="outside", textfont=dict(color=TEXT["primary"]),
        cliponaxis=False,
        hovertemplate="%{x}<br>%{y:,.0f}원<extra></extra>",
    ))
    return _apply_base(
        fig,
        yaxis=dict(title="배당 (원)", gridcolor=SURFACE["overlay"]),
        xaxis=dict(title="", gridcolor=SURFACE["overlay"]),
        showlegend=False, margin=dict(t=30, b=20, l=20, r=20),
    )


@uses_skill("viz/chart-style", "analysis/income-analysis")
def dividend_by_ticker_chart(by_ticker: pd.DataFrame) -> go.Figure | None:
    """종목별 배당 기여 수평 막대."""
    if by_ticker is None or by_ticker.empty:
        return None
    work = by_ticker.sort_values("amount_krw", ascending=True)
    fig = go.Figure(go.Bar(
        x=work["amount_krw"], y=work["name"], orientation="h",
        marker_color=DARK_QUALITATIVE[3],
        text=[format_currency_compact(v) for v in work["amount_krw"]],
        textposition="outside", textfont=dict(color=TEXT["primary"]),
        cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:,.0f}원<extra></extra>",
    ))
    return _apply_base(
        fig,
        xaxis=dict(title="배당 (원)", gridcolor=SURFACE["overlay"]),
        yaxis=dict(title=""),
        showlegend=False, margin=dict(t=20, b=20, l=20, r=80),
    )


@uses_skill("viz/chart-style", "analysis/turnover-holding")
def realized_pl_timeline(realized: pd.DataFrame) -> go.Figure | None:
    """청산 시점별 실현손익 막대 + 누적 실현손익 라인."""
    if realized is None or realized.empty:
        return None
    work = realized.sort_values("sell_date").copy()
    work["cum_pl"] = work["pl"].cumsum()
    colors = [SEMANTIC["up"] if v >= 0 else SEMANTIC["down"] for v in work["pl"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=pd.to_datetime(work["sell_date"]), y=work["pl"],
        marker_color=colors, name="건별 실현손익",
        customdata=work[["name", "pl_pct"]].values,
        hovertemplate="%{x|%Y-%m-%d}<br><b>%{customdata[0]}</b><br>"
                      "손익 %{y:,.0f}원 (%{customdata[1]:+.1f}%)<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=pd.to_datetime(work["sell_date"]), y=work["cum_pl"], mode="lines+markers",
        line=dict(color=DARK_QUALITATIVE[1], width=2), name="누적 실현손익",
        hovertemplate="%{x|%Y-%m-%d}<br>누적 %{y:,.0f}원<extra></extra>",
    ))
    fig.add_hline(y=0, line_color=SURFACE["overlay"], line_width=1)
    return _apply_base(
        fig,
        yaxis=dict(title="실현손익 (원)", gridcolor=SURFACE["overlay"]),
        xaxis=dict(gridcolor=SURFACE["overlay"]),
        legend=dict(orientation="h", y=1.12, x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT["secondary"])),
        margin=dict(t=40, b=20, l=20, r=20),
    )


@uses_skill("viz/chart-style", "analysis/turnover-holding")
def win_loss_donut(stats: dict) -> go.Figure | None:
    """승/패 비율 도넛 (중앙 승률 표기)."""
    if not stats or stats.get("trade_count", 0) == 0:
        return None
    fig = go.Figure(go.Pie(
        values=[stats["win_count"], stats["loss_count"]],
        labels=["수익 청산", "손실 청산"], hole=0.6,
        marker=dict(colors=[SEMANTIC["up"], SEMANTIC["down"]],
                    line=dict(color=SURFACE["base"], width=2)),
        textinfo="label+value", textfont=dict(color="#0E1117", size=12),
        hovertemplate="%{label}: %{value}건 (%{percent})<extra></extra>",
    ))
    fig.add_annotation(
        text=f"<b>{stats['win_rate']:.0f}%</b><br>"
             f"<span style='font-size:11px;color:{TEXT['secondary']}'>승률</span>",
        x=0.5, y=0.5, showarrow=False,
        font=dict(size=22, color=TEXT["primary"]),
    )
    return _apply_base(fig, showlegend=False, margin=dict(t=10, b=10, l=10, r=10))


@uses_skill("viz/chart-style", "analysis/turnover-holding")
def holding_period_hist(realized: pd.DataFrame) -> go.Figure | None:
    """보유기간(일) 히스토그램."""
    if realized is None or realized.empty:
        return None
    fig = px.histogram(
        realized, x="holding_days", nbins=12,
        color_discrete_sequence=[DARK_QUALITATIVE[4]],
    )
    fig.update_traces(
        marker=dict(line=dict(color=SURFACE["base"], width=1)),
        hovertemplate="%{x}일 구간: %{y}건<extra></extra>",
    )
    return _apply_base(
        fig,
        xaxis=dict(title="보유기간 (일)", gridcolor=SURFACE["overlay"]),
        yaxis=dict(title="청산 건수", gridcolor=SURFACE["overlay"]),
        showlegend=False, margin=dict(t=20, b=20, l=20, r=20),
    )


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
