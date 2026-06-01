"""인사이트 카드 — 개선판.

변경:
- skill_badge 제거 (사이드바 Skills 패널로 집약)
- 인사이트 카드에 "어떻게 대응할까?" 대응 방안 섹션 추가
- "인사이트 더 보기" expander 유지
"""
from __future__ import annotations

import streamlit as st

from src.utils.theme import insight_card

# 인사이트 타입별 대응 방안 가이드
_ACTION_GUIDE: dict[str, str] = {
    "concentration_risk": (
        "**분산 투자를 고려하세요.**\n"
        "- 비중이 높은 종목(Top1)을 일부 매도해 다른 종목/섹터에 재배분\n"
        "- 같은 산업 내에서도 2~3개 종목으로 분산\n"
        "- 목표: 단일 종목 비중 20% 이하, HHI 2,500 미만"
    ),
    "deep_drawdown": (
        "**손실 구간 점검이 필요합니다.**\n"
        "- 손실 원인이 일시적(시장 조정)인지, 펀더멘털 악화인지 구분\n"
        "- 종목상세 탭에서 재무/공시 현황 확인\n"
        "- 분할 매수 또는 손절 기준선 설정 검토"
    ),
    "sector_concentration": (
        "**섹터 다각화를 검토하세요.**\n"
        "- 동일 섹터 종목들은 경기 사이클에 동반 하락 위험\n"
        "- 방어주(소비재·배당주) 또는 다른 섹터 ETF 편입 고려\n"
        "- 목표: 단일 섹터 비중 40% 이하"
    ),
    "high_win_rate": (
        "**양호한 포트폴리오입니다.**\n"
        "- 현재 전략을 유지하면서 리밸런싱 주기 점검\n"
        "- 수익 중인 종목도 목표 비중 초과 시 일부 차익 실현 고려\n"
        "- 손실 종목이 있다면 원인 분석 권장"
    ),
}

_DEFAULT_ACTION = (
    "**정기적인 포트폴리오 점검을 권장합니다.**\n"
    "- 월 1회 이상 종목별 수익률과 비중 변화 확인\n"
    "- 목표 비중 대비 ±5% 이상 벗어난 종목은 리밸런싱 검토\n"
    "- 중요 공시(유상증자·실적 발표) 발생 시 즉시 재검토"
)


def _render_single_card(card: dict) -> None:
    """인사이트 카드 1개 렌더 — 대응방안 포함."""
    st.markdown(
        insight_card(
            severity=card.get("severity", "info"),
            icon=card.get("icon", ""),
            title=card.get("title", ""),
            message=card.get("message", ""),
        ),
        unsafe_allow_html=True,
    )

    card_id = card.get("id", "")
    action = _ACTION_GUIDE.get(card_id, _DEFAULT_ACTION)
    btn_key = f"action_btn_{card_id}_{card.get('title', '')[:10]}"

    if st.button(
        "💬 어떻게 대응할까?",
        key=btn_key,
        help="이 상황에 대한 일반적인 대응 방안을 확인합니다.",
    ):
        st.session_state[f"show_action_{card_id}"] = not st.session_state.get(
            f"show_action_{card_id}", False
        )

    if st.session_state.get(f"show_action_{card_id}", False):
        with st.container():
            st.markdown(
                f"""<div style="background:rgba(59,130,246,0.08);border-left:3px solid #3B82F6;
                padding:12px 16px;border-radius:0 8px 8px 0;margin:8px 0;">
                {action.replace(chr(10), '<br>')}
                </div>""",
                unsafe_allow_html=True,
            )
            st.caption("⚠️ 위 내용은 일반적인 투자 원칙이며, 개인 상황에 따라 다를 수 있습니다.")


def render_insight_cards(cards: list[dict], max_display: int = 3) -> None:
    if not cards:
        st.info("현재 데이터에서 특별한 주의 사항은 감지되지 않았습니다.")
        return

    for card in cards[:max_display]:
        _render_single_card(card)

    if len(cards) > max_display:
        with st.expander(f"인사이트 {len(cards) - max_display}개 더 보기"):
            for card in cards[max_display:]:
                _render_single_card(card)
