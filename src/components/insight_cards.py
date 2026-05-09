"""인사이트 카드 — 좌측 색상 보더 + 아이콘 + 메시지."""
from __future__ import annotations

import streamlit as st

SEVERITY_COLOR = {
    "danger": ("#E24B4A", "rgba(226,75,74,0.08)"),
    "warning": ("#F59E0B", "rgba(245,158,11,0.08)"),
    "info": ("#3B82F6", "rgba(59,130,246,0.08)"),
    "success": ("#639922", "rgba(99,153,34,0.08)"),
}


def render_insight_cards(cards: list[dict], max_display: int = 3) -> None:
    if not cards:
        st.info("현재 데이터에서 특별한 주의 사항은 감지되지 않았습니다.")
        return
    for card in cards[:max_display]:
        border, bg = SEVERITY_COLOR.get(card["severity"], ("#6B7280", "rgba(107,114,128,0.08)"))
        st.markdown(
            f"""
            <div style='border-left: 4px solid {border}; background: {bg};
                        padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;'>
              <div style='font-weight: 600; margin-bottom: 4px;'>
                {card["icon"]} {card["title"]}
              </div>
              <div style='font-size: 0.9rem; opacity: 0.9;'>{card["message"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if len(cards) > max_display:
        with st.expander(f"인사이트 {len(cards) - max_display}개 더 보기"):
            for card in cards[max_display:]:
                border, bg = SEVERITY_COLOR.get(card["severity"], ("#6B7280", "rgba(107,114,128,0.08)"))
                st.markdown(
                    f"""
                    <div style='border-left: 4px solid {border}; background: {bg};
                                padding: 12px 16px; border-radius: 6px; margin-bottom: 10px;'>
                      <div style='font-weight: 600;'>{card["icon"]} {card["title"]}</div>
                      <div style='font-size: 0.9rem;'>{card["message"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
