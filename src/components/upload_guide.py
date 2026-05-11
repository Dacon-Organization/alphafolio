"""업로드 가이드 expander — 필수/선택 컬럼·예시·5사 자동 인식 표.

Spec-1 Task 8: 사이드바 파일 업로드 모드에 함께 표시되어 평가자가 어떤
컬럼을 가진 파일을 올려야 하는지 즉시 파악.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

REQUIRED: list[str] = ["ticker", "quantity", "avg_price"]
# Spec-3 보강: current_price 는 시스템이 실시간 조회로 자동 채우므로
# CSV 선택 컬럼에서 제거. 사용자가 입력해도 무시된다.
OPTIONAL: list[str] = [
    "name",
    "market",
    "sector",
    "currency",
    "trade_date",
    "side",
    "price",
    "fee",
]

EXAMPLE_ROWS: list[dict] = [
    {
        "ticker": "005930",
        "name": "삼성전자",
        "quantity": 26,
        "avg_price": 104500,
    },
    {
        "ticker": "SPY",
        "name": "SPDR S&P 500",
        "quantity": 42,
        "avg_price": 216.85,
    },
]

BROKER_PRESETS: list[tuple[str, str]] = [
    ("키움증권", "`종목번호`, `종목명`, `보유수량`, `매입단가`, `현재가`"),
    ("미래에셋증권", "`종목코드`, `종목명`, `잔고수량`, `평균매입가`, `현재가`"),
    ("삼성증권", "`종목코드`, `종목`, `보유주수`, `매수평균가`, `종가`"),
    ("토스증권", "`종목코드`, `종목명`, `보유수량`, `평균단가`, `현재가`"),
    ("한국투자증권", "`종목번호`, `종목명`, `잔고`, `매입평균가`, `현재가`"),
]


def render_upload_guide(*, expanded: bool = False) -> None:
    """업로드 가이드 expander 1개 — 필수/선택/예시/5사 매핑."""
    with st.expander("📋 어떤 데이터를 올릴 수 있나요?", expanded=expanded):
        st.markdown("**필수 컬럼**: " + ", ".join(f"`{c}`" for c in REQUIRED))
        st.markdown("**선택 컬럼**: " + ", ".join(f"`{c}`" for c in OPTIONAL))
        st.caption(
            "인코딩: UTF-8 / EUC-KR / CP949 (자동 감지) · "
            "포맷: CSV / XLSX / TSV / TXT"
        )
        st.info("💡 `current_price`(현재가) 컬럼은 KRX/yfinance 실시간 조회로 자동 채워집니다.")

        st.markdown("**예시 (2행)**")
        st.dataframe(
            pd.DataFrame(EXAMPLE_ROWS),
            hide_index=True,
            use_container_width=True,
        )

        st.markdown("**자동 인식되는 증권사 양식 (5종)**")
        for label, columns in BROKER_PRESETS:
            st.markdown(f"- **{label}** — {columns}")
