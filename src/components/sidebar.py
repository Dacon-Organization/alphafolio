"""공통 사이드바 — 데이터 현황, 필터.

스펙: docs/phase4_dashboard_design.md §2 + docs/DESIGN.md
- Spec-1 Task 11: 데이터 입력 UI 제거 (메인 화면 탭으로 이동)
- 데이터 현황은 모든 페이지에서, preset_indicator 카드 노출
- 필터는 show_filters=True 일 때만
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

from src.components.preset_indicator import render_preset_card
from src.utils.colors import active_theme, get_palette
from src.utils.theme import flat_html

ROOT = Path(__file__).resolve().parent.parent.parent  # 프로젝트 루트 (참조용)


# ─── 테마 토글 CCv2 컴포넌트 (모듈 1회 등록) ─────────────────────
# Streamlit 은 프로그래매틱 테마 변경 API 가 없다. 사용자 테마 선택은
# 브라우저 localStorage 의 `stActiveTheme-{path}-v2` 키에 저장되므로,
# CCv2(메인 페이지 컨텍스트 JS)로 이 키를 직접 바꾸고 reload 한다.
_THEME_TOGGLE = st.components.v2.component(
    "theme_toggle",
    html="<button id='theme-btn' type='button'></button>",
    css="""
#theme-btn {
  width: 100%;
  padding: 0.4rem 0.75rem;
  border: 1px solid var(--st-color-border, rgba(128,128,128,0.35));
  border-radius: 8px;
  background: transparent;
  color: var(--st-color-text, inherit);
  font-size: 0.875rem;
  font-family: inherit;
  cursor: pointer;
}
#theme-btn:hover {
  border-color: var(--st-color-primary, #E5484D);
  color: var(--st-color-primary, #E5484D);
}
""",
    js="""
export default function (component) {
  const { data, parentElement } = component
  const btn = parentElement.querySelector("#theme-btn")
  if (!btn) return
  btn.textContent = data?.label ?? "테마 전환"
  btn.onclick = () => {
    const next = data?.next ?? "Dark"
    // 현재 경로 + 기존에 저장된 모든 페이지 키를 일괄 갱신
    const key = `stActiveTheme-${window.location.pathname}-v2`
    localStorage.setItem(key, JSON.stringify(next))
    Object.keys(localStorage)
      .filter((k) => k.startsWith("stActiveTheme-"))
      .forEach((k) => localStorage.setItem(k, JSON.stringify(next)))
    window.location.reload()
  }
}
""",
)


def _render_theme_toggle() -> None:
    """다크/라이트 전환 토글 버튼 (사이드바 하단 공통)."""
    _is_light = active_theme() == "light"
    _THEME_TOGGLE(
        data={
            "label": "🌙 다크 모드로 전환" if _is_light else "☀️ 라이트 모드로 전환",
            "next": "Dark" if _is_light else "Light",
        },
        key="theme_toggle",
    )


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """세션 필터(시장·섹터·수익률 범위)를 DataFrame에 적용."""
    result = df.copy()

    sel_markets = st.session_state.get("filter_markets")
    if sel_markets is not None and "market" in result.columns:
        result = result[result["market"].isin(sel_markets)]

    sel_sectors = st.session_state.get("filter_sectors")
    if sel_sectors is not None and "sector" in result.columns:
        result = result[result["sector"].isin(sel_sectors)]

    sel_return = st.session_state.get("filter_return_range")
    if sel_return is not None and "return_rate" in result.columns:
        r_min, r_max = sel_return
        result = result[
            result["return_rate"].isna()
            | ((result["return_rate"] >= r_min) & (result["return_rate"] <= r_max))
        ]

    return result


MODE_BADGES = {
    "full_mode": ("🟢", "전체 분석"),
    "standard_mode": ("🔵", "표준 분석"),
    "minimal_mode": ("🟡", "기본 분석"),
    "trade_history_mode": ("🟣", "거래 내역 분석"),
}


def render_sidebar(*, show_filters: bool = False, home_mode: bool = False) -> dict:
    """사이드바 렌더 + 사용자 액션 dict 반환.

    Args:
        show_filters: 필터 섹션 표시 여부 (포트폴리오/성과/종목상세)
        home_mode: 홈 페이지에서 호출 시 True. 업로드 UI 노출.
                   다른 페이지에서는 False (업로드 처리 로직이 없으므로).
    """
    actions: dict = {
        "uploaded": None,
        "sample_path": None,
        "manual_df": None,
        "reset": False,
    }

    with st.sidebar:
        df_loaded = st.session_state.get("df") is not None

        # ── 1. 홈 모드 안내 (데이터 미로드 시) ─────────────────────────
        if home_mode and not df_loaded:
            st.info("📋 메인 화면에서 데이터를 입력해 주세요.")

        # ── 2. 데이터 현황 (데이터 로드 후, 모든 페이지) ───────────
        elif df_loaded:
            st.subheader("📁 현재 데이터")
            filename = st.session_state.get("filename", "(unknown)")
            mode = st.session_state.get("analysis_mode", "minimal_mode")
            badge_icon, badge_label = MODE_BADGES.get(mode, ("⚪", "분석"))
            st.markdown(f"**{filename}**")
            st.markdown(f"{badge_icon} `{badge_label}` 모드")
            st.caption(f"{st.session_state.get('stock_count', 0)}종목")

            # parse_meta 가 있으면 broker preset 인식 결과 카드
            parse_meta: Optional[dict] = st.session_state.get("parse_meta")
            if parse_meta:
                render_preset_card(
                    parse_meta.get("preset"),
                    parse_meta.get("columns") or {},
                )

            # Spec-3 보강: 보유 종목 현재가 5분 TTL 캐시 강제 무효화.
            # 클릭 시 _process_data() 가 다음 cycle 에 force_refresh=True 로 enrich.
            if st.button(
                "🔄 시세 새로고침",
                use_container_width=True,
                help="현재가 캐시(5분 TTL)를 즉시 비우고 다시 조회합니다.",
            ):
                from src.utils.price_provider import clear_cache

                clear_cache()
                st.session_state["force_price_refresh"] = True
                st.rerun()

            if st.button("🔄 다른 데이터 업로드", use_container_width=True):
                actions["reset"] = True

            # ── 목표 수익률 설정 ─────────────────────────────────────
            st.divider()
            st.markdown("🎯 **목표 수익률**")
            target_ret = st.number_input(
                "목표 (%)",
                min_value=-50.0,
                max_value=200.0,
                value=st.session_state.get("target_return", 15.0),
                step=1.0,
                format="%.1f",
                label_visibility="collapsed",
                key="sidebar_target_ret",
            )
            st.session_state["target_return"] = target_ret

            # 목표 달성률 게이지
            current_ret = st.session_state.get("last_total_return", 0.0)
            if target_ret != 0:
                achievement = min(100.0, max(0.0, current_ret / target_ret * 100))
            else:
                achievement = 100.0 if current_ret >= 0 else 0.0

            # 테마-인지 색상 (라이트/다크 동기화)
            _pal = get_palette()
            _sev, _txt, _sem = _pal["severity"], _pal["text"], _pal["semantic"]
            ach_color = _sev["success"] if achievement >= 100 else (
                _sev["warning"] if achievement >= 50 else _sev["danger"]
            )
            st.markdown(
                flat_html(f"""<div style="margin:6px 0">
                <div style="display:flex;justify-content:space-between;font-size:0.8rem;color:{_txt['secondary']}">
                  <span>달성률</span><span style="color:{ach_color}">{achievement:.0f}%</span>
                </div>
                <div style="background:{_sem['neutral_bg']};border-radius:4px;height:8px;margin-top:4px">
                  <div style="width:{achievement}%;background:{ach_color};border-radius:4px;height:8px"></div>
                </div>
                <div style="font-size:0.78rem;color:{_txt['secondary']};margin-top:3px">
                  현재 {current_ret:+.1f}% / 목표 {target_ret:+.1f}%
                </div>
                </div>"""),
                unsafe_allow_html=True,
            )

        # ── 3. 데이터 없는데 홈도 아니면 — 홈으로 안내 ───────────
        else:
            st.info("🏠 홈에서 데이터를 업로드해 주세요.")
            st.page_link("home.py", label="홈으로 이동", icon="🏠")

        # ── 4. 필터 (포트폴리오/성과/종목상세) ─────────────────────
        if show_filters and df_loaded:
            st.divider()
            st.subheader("🔍 필터")
            df: pd.DataFrame = st.session_state.df

            # 시장 필터
            if "market" in df.columns:
                markets = sorted(df["market"].dropna().unique().tolist())
            else:
                markets = ["KR"]
            sel_markets = st.multiselect("시장", markets, default=markets)
            st.session_state["filter_markets"] = sel_markets

            # 섹터 필터 (섹터 2개 이상일 때만 표시)
            sel_sectors: list[str] = []
            if "sector" in df.columns:
                sectors = sorted(df["sector"].dropna().unique().tolist())
                if len(sectors) >= 2:
                    sel_sectors = st.multiselect("섹터", sectors, default=sectors)
            st.session_state["filter_sectors"] = sel_sectors

            # 수익률 범위 필터
            if "return_rate" in df.columns and df["return_rate"].notna().any():
                r_min = float(df["return_rate"].min())
                r_max = float(df["return_rate"].max())
                if r_min < r_max:
                    prev = st.session_state.get("filter_return_range", (r_min, r_max))
                    prev = (max(prev[0], r_min), min(prev[1], r_max))
                    sel_return = st.slider(
                        "수익률 범위 (%)",
                        min_value=round(r_min, 1),
                        max_value=round(r_max, 1),
                        value=(round(prev[0], 1), round(prev[1], 1)),
                        step=0.1,
                        format="%.1f%%",
                    )
                    st.session_state["filter_return_range"] = sel_return

            if st.button("필터 초기화", use_container_width=True):
                for _k in ("filter_markets", "filter_sectors", "filter_return_range"):
                    st.session_state.pop(_k, None)
                st.rerun()

        # ── 5. 테마 전환 토글 (모든 페이지 공통, 하단 고정) ─────────
        st.divider()
        _render_theme_toggle()

    return actions
