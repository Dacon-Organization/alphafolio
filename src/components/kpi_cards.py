"""KPI 4-카드 그리드 — inline style + Stripe 배지.

스펙: docs/DESIGN.md §5.1
- 값 자리에 단어 금지 (숫자/통화만)
- delta는 Stripe식 배지로
- skill_badge 제거 → help 파라미터 + "계산 방식" dialog 버튼으로 대체
"""
from __future__ import annotations

import streamlit as st

from src.utils.formatting import format_currency, format_percent, kr_delta_class
from src.utils.theme import badge, currency_span, kpi_card


@st.dialog("💡 수익률 계산 방식", width="large")
def _how_return_calc() -> None:
    st.markdown("""
### 수익률 & 손익 계산

| 지표 | 계산식 |
|------|--------|
| **개별 수익률** | (현재가 − 매수평균가) ÷ 매수평균가 × 100 |
| **개별 평가금액** | 보유수량 × 현재가 |
| **개별 손익** | 보유수량 × (현재가 − 매수평균가) |
| **총 손익** | 모든 종목 손익 합산 |
| **포트폴리오 수익률** | 총 손익 ÷ 총 매수원가 × 100 |

> 💱 **통화 처리**: 미국 주식(USD)은 1달러 = 1,350원(고정 환율) 기준으로 환산하여 합산합니다.
> ⚠️ **세전 기준**: 증권거래세·양도세는 별도 계산이 필요합니다.
> 📌 **현재가**: 매 분석 시작 시 KRX/yfinance에서 실시간 조회합니다(5분 캐시).
""")


def render_kpi_cards(summary: dict) -> None:
    cols = st.columns(4)
    ret = summary["total_return_pct"]
    pl = summary["total_pl"]
    delta_variant = kr_delta_class(ret)

    with cols[0]:
        st.markdown(
            kpi_card(
                "총 수익률 (보유 기준·세전)",
                format_percent(ret, decimals=2),
                badge(format_currency(pl), delta_variant),
            ),
            unsafe_allow_html=True,
        )

    with cols[1]:
        st.markdown(
            kpi_card(
                "총 손익 (보유 기준·세전)",
                currency_span(format_currency(pl)),
                badge(format_percent(ret, decimals=2), delta_variant),
            ),
            unsafe_allow_html=True,
        )

    with cols[2]:
        st.markdown(
            kpi_card("보유 종목", f"{summary['stock_count']}종목", None),
            unsafe_allow_html=True,
        )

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

    # 계산 방식 안내 버튼 (한 줄, 우측 정렬)
    _, btn_col = st.columns([5, 1])
    with btn_col:
        if st.button("💡 계산 방식", key="kpi_how_btn", help="수익률·손익 계산 공식 확인"):
            _how_return_calc()
