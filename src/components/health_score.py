"""포트폴리오 건강 점수 위젯 (0~100점).

5개 축: 수익성 / 분산도 / 안정성 / 활동성 / 위험관리
레이더 차트 + 종합 점수 + 개선 조언
완전 자체 계산 — 외부 API 없음
"""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

from src.utils.colors import get_palette
from src.utils.theme import flat_html


def _calc_scores(df: pd.DataFrame, summary: dict) -> dict[str, float]:
    """5개 축 점수 계산 (0~100)."""

    # 1. 수익성 (Profitability) — 총 수익률 기준
    total_ret = summary.get("total_return_pct", 0) or 0
    if total_ret >= 30:
        profit_score = 100
    elif total_ret >= 15:
        profit_score = 70 + (total_ret - 15) * 2
    elif total_ret >= 0:
        profit_score = 40 + total_ret * 2
    elif total_ret >= -10:
        profit_score = max(0, 40 + total_ret * 2)
    else:
        profit_score = max(0, 30 + total_ret)

    # 2. 분산도 (Diversification) — HHI 기반 (2500 이상=위험)
    try:
        from src.pipeline.analyzer import concentration_risk
        conc = concentration_risk(df)
        hhi = conc.get("hhi", 5000)
        if pd.isna(hhi):
            hhi = 5000
    except Exception:
        hhi = 5000

    if hhi <= 1000:
        diversify_score = 100
    elif hhi <= 1500:
        diversify_score = 80
    elif hhi <= 2500:
        diversify_score = 60 - (hhi - 1500) * 0.02
    else:
        diversify_score = max(0, 40 - (hhi - 2500) * 0.01)

    # 3. 안정성 (Stability) — 손실 종목 비율
    profit_ratio = summary.get("profitable_ratio", 50) or 50
    if profit_ratio >= 80:
        stability_score = 100
    elif profit_ratio >= 60:
        stability_score = 70 + (profit_ratio - 60) * 1.5
    elif profit_ratio >= 40:
        stability_score = 40 + (profit_ratio - 40) * 1.5
    else:
        stability_score = max(0, profit_ratio * 1.0)

    # 4. 활동성 (Coverage) — 데이터 완성도 (ticker/name/sector 있는 종목 비율)
    total = max(len(df), 1)
    has_ticker = df["ticker"].notna().sum() if "ticker" in df.columns else 0
    has_sector = df["sector"].notna().sum() if "sector" in df.columns else 0
    coverage_ratio = ((has_ticker + has_sector) / (total * 2)) * 100
    activity_score = min(100, coverage_ratio)

    # 5. 위험관리 (Risk Mgmt) — Top1 비중 + 단면 변동성
    try:
        from src.pipeline.analyzer import cross_sectional_volatility
        cs_vol = cross_sectional_volatility(df)
        if pd.isna(cs_vol):
            cs_vol = 30
    except Exception:
        cs_vol = 30

    top1_pct = conc.get("top1_pct", 100) if "conc" in dir() else 100
    try:
        top1_pct = conc.get("top1_pct", 100) or 100
    except Exception:
        top1_pct = 100

    vol_score = max(0, 100 - cs_vol * 2)
    conc_score = max(0, 100 - max(0, top1_pct - 20) * 2)
    risk_score = (vol_score + conc_score) / 2

    return {
        "수익성": round(min(100, max(0, profit_score)), 1),
        "분산도": round(min(100, max(0, diversify_score)), 1),
        "안정성": round(min(100, max(0, stability_score)), 1),
        "데이터\n완성도": round(min(100, max(0, activity_score)), 1),
        "위험\n관리": round(min(100, max(0, risk_score)), 1),
    }


def _score_color(score: float) -> str:
    if score >= 80:
        return "#22C55E"   # 초록
    elif score >= 60:
        return "#F59E0B"   # 노랑
    elif score >= 40:
        return "#F97316"   # 주황
    return "#EF4444"       # 빨강


def _grade(total: float) -> tuple[str, str]:
    if total >= 85:
        return "A+", "탁월한 포트폴리오입니다"
    elif total >= 75:
        return "A", "우수한 포트폴리오입니다"
    elif total >= 65:
        return "B+", "양호한 포트폴리오입니다"
    elif total >= 55:
        return "B", "보통 수준의 포트폴리오입니다"
    elif total >= 45:
        return "C", "개선이 필요합니다"
    else:
        return "D", "전면적인 점검을 권장합니다"


def render_health_score(df: pd.DataFrame, summary: dict) -> None:
    """포트폴리오 건강 점수 위젯 렌더."""
    import plotly.graph_objects as go

    scores = _calc_scores(df, summary)
    labels = list(scores.keys())
    values = list(scores.values())
    total = round(sum(values) / len(values), 1)
    grade, grade_msg = _grade(total)
    color = _score_color(total)

    pal = get_palette()
    _txt, _surf, _sem = pal["text"], pal["surface"], pal["semantic"]

    col_radar, col_info = st.columns([3, 2])

    with col_radar:
        # 레이더 차트 — 테마 팔레트 (라이트/다크 동기화)
        fig = go.Figure()
        fig.add_trace(go.Scatterpolar(
            r=values + [values[0]],
            theta=labels + [labels[0]],
            fill="toself",
            fillcolor="rgba(59,130,246,0.2)",
            line=dict(color="#3B82F6", width=2),
            name="포트폴리오",
        ))
        fig.add_trace(go.Scatterpolar(
            r=[70] * (len(labels) + 1),
            theta=labels + [labels[0]],
            fill="none",
            line=dict(color=_txt["tertiary"], width=1, dash="dot"),
            name="목표선 (70점)",
            showlegend=True,
        ))
        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    visible=True,
                    range=[0, 100],
                    tickfont=dict(size=10, color=_txt["secondary"]),
                    gridcolor=_surf["overlay"],
                ),
                angularaxis=dict(
                    tickfont=dict(size=11, color=_txt["primary"]),
                    gridcolor=_surf["overlay"],
                ),
                bgcolor="rgba(0,0,0,0)",
            ),
            paper_bgcolor="rgba(0,0,0,0)",
            font=dict(color=_txt["primary"]),
            legend=dict(orientation="h", yanchor="top", y=-0.05),
            margin=dict(l=20, r=20, t=30, b=30),
            height=300,
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    with col_info:
        # 종합 점수 대형 표시
        st.markdown(
            flat_html(f"""<div style="text-align:center;padding:20px 0">
            <div style="font-size:3.5rem;font-weight:900;color:{color};line-height:1">{total:.0f}</div>
            <div style="font-size:1.2rem;color:{color};font-weight:700">점 / 100</div>
            <div style="font-size:2rem;font-weight:800;color:{color};margin-top:8px">{grade}</div>
            <div style="font-size:0.85rem;color:{_txt['secondary']};margin-top:4px">{grade_msg}</div>
            </div>"""),
            unsafe_allow_html=True,
        )

        st.divider()

        # 축별 점수 바
        for label, val in scores.items():
            clean_label = label.replace("\n", " ")
            c = _score_color(val)
            st.markdown(
                flat_html(f"""<div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
                <span style="font-size:0.8rem;color:{_txt['secondary']};width:55px;flex-shrink:0">{clean_label}</span>
                <div style="flex:1;background:{_surf['overlay']};border-radius:4px;height:8px">
                  <div style="width:{val}%;background:{c};border-radius:4px;height:8px;transition:width 0.3s"></div>
                </div>
                <span style="font-size:0.8rem;color:{c};width:32px;text-align:right">{val:.0f}</span>
                </div>"""),
                unsafe_allow_html=True,
            )

    # 개선 조언 (낮은 점수 축 기준)
    min_label = min(scores, key=scores.get).replace("\n", " ")
    min_val = min(scores.values())
    advice_map = {
        "수익성": "매수 종목의 현재가를 확인하고, 손실 원인 종목을 점검해보세요.",
        "분산도": "상위 집중 종목 비중을 낮추고 다른 섹터/종목으로 분산 투자를 검토하세요.",
        "안정성": "손실 종목의 원인을 분석하고 목표 손절선 설정을 권장합니다.",
        "데이터 완성도": "종목명·섹터 정보를 입력하면 더 정밀한 분석이 가능합니다.",
        "위험 관리": "특정 종목 편중과 수익률 변동성을 줄이는 리밸런싱을 고려하세요.",
    }
    if min_val < 70:
        st.info(
            f"💡 **{min_label}** 점수가 {min_val:.0f}점으로 가장 낮습니다. "
            f"{advice_map.get(min_label, '해당 항목을 점검해보세요.')}"
        )
