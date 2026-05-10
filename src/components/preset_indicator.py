"""broker preset 인식 결과 카드 — 사이드바·리포트 상단에 표시.

Spec-1 Task 8: parser.py 의 ParseResult.matched_preset / matched_columns 를
사용자가 즉시 인지할 수 있는 카드 + expander 형태로 노출.
"""
from __future__ import annotations

from typing import Optional

import streamlit as st

PRESET_LABEL: dict[str, str] = {
    "kiwoom": "🟢 키움증권",
    "mirae_asset": "🟢 미래에셋증권",
    "samsung": "🟢 삼성증권",
    "toss": "🟢 토스증권",
    "korea_investment": "🟢 한국투자증권",
}


def render_preset_card(
    preset: Optional[str],
    matched_columns: dict[str, str],
    *,
    expand: bool = False,
) -> None:
    """preset 인식 결과 표시.

    - preset != None: 초록 success — broker key + 매핑 컬럼 수
    - preset is None: 노랑 info — 표준 양식 (preset 미일치)
    - matched_columns 가 비어있어도 카드는 노출 (사용자에게 인식 사실 자체가 신호)
    """
    if preset:
        label = PRESET_LABEL.get(preset, f"🟢 {preset}")
        n_cols = len(matched_columns)
        if n_cols:
            st.success(f"{label} 양식 자동 인식 — {n_cols}개 컬럼 매핑됨")
        else:
            st.success(f"{label} 양식 자동 인식")
    else:
        st.info("🟡 표준 양식 (preset 미일치) — 동의어 사전 매핑 적용")

    if matched_columns:
        with st.expander("매핑 결과 보기", expanded=expand):
            for orig, std in matched_columns.items():
                st.caption(f"`{orig}` → `{std}`")
