"""헤더 배너 — 단색 + 좌측 액센트 (inline style).

스펙: docs/DESIGN.md §5.4
"""
from __future__ import annotations

import streamlit as st

from src.components.sidebar import MODE_BADGES
from src.utils.formatting import format_currency
from src.utils.theme import banner, currency_span


def render_header(summary: dict, mode: str = "minimal_mode") -> None:
    badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
    total_html = currency_span(format_currency(summary["total_valuation"]))
    meta = f'{badge_icon} {badge_label} 모드 · {summary["stock_count"]}종목'
    st.markdown(
        banner("내 포트폴리오 평가금액 (세전)", total_html, meta),
        unsafe_allow_html=True,
    )
