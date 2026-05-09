"""헤더 배너 — 포트폴리오명, 총 평가금액, 모드 뱃지."""
from __future__ import annotations

import streamlit as st

from src.components.sidebar import MODE_BADGES
from src.utils.formatting import format_currency


def render_header(summary: dict, mode: str = "minimal_mode") -> None:
    badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
    st.markdown(
        f"""
        <div style='background: linear-gradient(135deg, #1a1a2e, #16213e);
                    padding: 24px 28px; border-radius: 12px; color: white; text-align: center; margin-bottom: 16px;'>
          <p style='margin: 0; font-size: 0.85rem; opacity: 0.8;'>내 포트폴리오 평가금액 (세전)</p>
          <h1 style='margin: 8px 0; font-size: 2.4rem; font-weight: 700;'>{format_currency(summary["total_valuation"])}</h1>
          <p style='margin: 0; font-size: 0.85rem; opacity: 0.7;'>
            {badge_icon} {badge_label} 모드 · {summary["stock_count"]}종목
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
