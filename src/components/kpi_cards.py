"""KPI 4-카드 그리드 — inline style + Stripe 배지.

스펙: docs/DESIGN.md §5.1
- 값 자리에 단어 금지 (숫자/통화만)
- delta는 Stripe식 배지로
"""
from __future__ import annotations

import streamlit as st

from src.components.skills_badge import skill_badge
from src.utils.formatting import format_currency, format_percent, kr_delta_class
from src.utils.theme import badge, currency_span, kpi_card


def render_kpi_cards(summary: dict) -> None:
    cols = st.columns(4)
    ret = summary["total_return_pct"]
    pl = summary["total_pl"]
    delta_variant = kr_delta_class(ret)

    # 1. 총 수익률 (%)
    with cols[0]:
        st.markdown(
            kpi_card(
                "총 수익률 (세전)",
                format_percent(ret, decimals=2),
                badge(format_currency(pl), delta_variant),
            ),
            unsafe_allow_html=True,
        )

    # 2. 총 손익 (₩)
    with cols[1]:
        st.markdown(
            kpi_card(
                "총 손익 (세전)",
                currency_span(format_currency(pl)),
                badge(format_percent(ret, decimals=2), delta_variant),
            ),
            unsafe_allow_html=True,
        )

    # 3. 보유 종목
    with cols[2]:
        st.markdown(
            kpi_card("보유 종목", f"{summary['stock_count']}종목", None),
            unsafe_allow_html=True,
        )

    # 4. 수익 종목 비율
    with cols[3]:
        if summary["stock_count"] > 0:
            ratio = summary["profitable_ratio"]
            ratio_class = "up" if ratio >= 50 else "down" if ratio < 30 else "neutral"
            st.markdown(
                kpi_card(
                    "수익 종목 비율",
                    f"{ratio:.0f}%",
                    badge(f"{summary['profitable_count']} / {summary['stock_count']} 종목", ratio_class),
                ),
                unsafe_allow_html=True,
            )

    # 카드 아래 근거 뱃지 (cols 밖, 한 줄로)
    skill_badge([
        "analysis/basic-metrics",
        "analysis/portfolio-metrics",
        "analysis/currency-rules",
    ])
