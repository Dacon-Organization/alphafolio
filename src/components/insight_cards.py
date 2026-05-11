"""인사이트 카드 — Linear 스타일 dot+bg (inline style).

스펙: docs/DESIGN.md §5.2
- AI 슬롭 패턴 #8 회피: left-border 제거
"""
from __future__ import annotations

import streamlit as st

from src.components.skills_badge import skill_badge
from src.utils.theme import insight_card


def render_insight_cards(cards: list[dict], max_display: int = 3) -> None:
    if not cards:
        st.info("현재 데이터에서 특별한 주의 사항은 감지되지 않았습니다.")
        return

    for card in cards[:max_display]:
        st.markdown(
            insight_card(
                severity=card.get("severity", "info"),
                icon=card.get("icon", ""),
                title=card.get("title", ""),
                message=card.get("message", ""),
            ),
            unsafe_allow_html=True,
        )
        # 각 인사이트 카드 하단에 근거 스킬 뱃지 표시
        skill_badge(
            ["insight/pattern-rules", "insight/display-rules", "insight/safety-disclaimer"],
            prefix="🔍",
        )

    if len(cards) > max_display:
        with st.expander(f"인사이트 {len(cards) - max_display}개 더 보기"):
            for card in cards[max_display:]:
                st.markdown(
                    insight_card(
                        severity=card.get("severity", "info"),
                        icon=card.get("icon", ""),
                        title=card.get("title", ""),
                        message=card.get("message", ""),
                    ),
                    unsafe_allow_html=True,
                )
