"""디자인 토큰 — 단일 진실 공급원 (라이트/다크 동적).

스펙: docs/DESIGN.md
- 한국 관습: 상승=빨강, 하락=파랑 (양 테마 공통 유지)
- 다크/라이트 표면 3단계
- 차트 정성/정량 팔레트 분리

테마 전환 (2026-06-07):
- Streamlit 1.58 네이티브 듀얼 테마(.streamlit/config.toml 의 [theme.light]/[theme.dark])로
  본체·사이드바·위젯이 설정 메뉴에서 전환된다.
- 커스텀 inline 컴포넌트·Plotly 차트는 get_palette() (st.context.theme.type 기반)로
  현재 테마에 맞는 토큰을 런타임에 가져와 동기화한다.
- 모듈 최상위 SURFACE/TEXT/... 상수는 다크 기본값(하위 호환). 동적 코드는 get_palette() 사용.
"""
from __future__ import annotations

# ════════════════════════════════════════════════════════════════
# DARK 팔레트 (기본)
# ════════════════════════════════════════════════════════════════

# ─── 표면 (Surface) — 다크 모드 3단계 ───────────────────────────
SURFACE = {
    "base": "#0E1117",       # 페이지 배경 (Streamlit 기본)
    "elevated": "#161B22",   # 카드, KPI
    "overlay": "#1F2630",    # 호버, 모달
    "inset": "#0A0D12",      # 입력창, 코드
}

# ─── 텍스트 ────────────────────────────────────────────────────
TEXT = {
    "primary": "#F1F5F9",
    "secondary": "#94A3B8",
    "tertiary": "#64748B",
}

# ─── 시맨틱 (한국 관습: 상승=빨강, 하락=파랑) ─────────────────────
SEMANTIC = {
    "up": "#F04452",         # 상승/수익 (한국 빨강)
    "up_bg": "rgba(240,68,82,0.10)",
    "down": "#3B82F6",       # 하락/손실 (한국 파랑)
    "down_bg": "rgba(59,130,246,0.10)",
    "neutral": "#94A3B8",
    "neutral_bg": "rgba(148,163,184,0.10)",
}

# ─── 알림 (Severity) ────────────────────────────────────────────
SEVERITY = {
    "danger": "#EF4444",
    "danger_bg": "rgba(239,68,68,0.10)",
    "warning": "#F59E0B",
    "warning_bg": "rgba(245,158,11,0.10)",
    "info": "#3B82F6",
    "info_bg": "rgba(59,130,246,0.10)",
    "success": "#22C55E",
    "success_bg": "rgba(34,197,94,0.10)",
}

# ─── 차트 정성적 팔레트 (다크 전용, 명도 65~75%) ──────────────────
DARK_QUALITATIVE = [
    "#60A5FA",  # blue-400
    "#34D399",  # emerald-400
    "#FBBF24",  # amber-400
    "#F87171",  # red-400
    "#A78BFA",  # violet-400
    "#22D3EE",  # cyan-400
    "#FB923C",  # orange-400
    "#F472B6",  # pink-400
    "#A3E635",  # lime-400
    "#FCD34D",  # yellow-300
]

# ─── 차트 발산형 (수익률 컬러스케일, 한국 관습) ───────────────────
# Plotly colorscale: [position, color] 쌍 리스트
DIVERGING_KR = [
    [0.0, "#3B82F6"],   # 음수 = 파랑 (한국식 하락)
    [0.5, "#64748B"],   # 0 = 중립
    [1.0, "#F04452"],   # 양수 = 빨강 (한국식 상승)
]

# ─── 하위 호환 (deprecated) ────────────────────────────────────
# 기존 코드가 COLORS["primary"], COLORS["success"] 등 참조하므로 매핑 유지
COLORS = {
    "primary": "#3B82F6",
    "success": SEMANTIC["up"],      # 한국 관습: 수익 = 빨강
    "danger": SEMANTIC["down"],     # 한국 관습: 손실 = 파랑
    "warning": SEVERITY["warning"],
    "neutral": SEMANTIC["neutral"],
    "bg": SURFACE["base"],
    "bg_secondary": SURFACE["elevated"],
    "text": TEXT["primary"],
    # 신규 직접 참조
    "up": SEMANTIC["up"],
    "up_bg": SEMANTIC["up_bg"],
    "down": SEMANTIC["down"],
    "down_bg": SEMANTIC["down_bg"],
}


# ════════════════════════════════════════════════════════════════
# LIGHT 팔레트 — 흰 배경에서 WCAG 대비 확보, 한국 관습 색 유지
# ════════════════════════════════════════════════════════════════

LIGHT_SURFACE = {
    "base": "#FFFFFF",       # 페이지 배경
    "elevated": "#F6F8FA",   # 카드, KPI
    "overlay": "#EAEEF2",    # 호버, 모달, 그리드선
    "inset": "#EEF1F4",      # 입력창, 코드
}

LIGHT_TEXT = {
    "primary": "#1F2328",
    "secondary": "#57606A",
    "tertiary": "#8B949E",
}

LIGHT_SEMANTIC = {
    "up": "#E5484D",         # 상승/수익 — 흰 배경용으로 살짝 진한 빨강
    "up_bg": "rgba(229,72,77,0.10)",
    "down": "#2563EB",       # 하락/손실 — 진한 파랑
    "down_bg": "rgba(37,99,235,0.10)",
    "neutral": "#57606A",
    "neutral_bg": "rgba(87,96,106,0.10)",
}

LIGHT_SEVERITY = {
    "danger": "#CF222E",
    "danger_bg": "rgba(207,34,46,0.10)",
    "warning": "#BF8700",
    "warning_bg": "rgba(191,135,0,0.10)",
    "info": "#2563EB",
    "info_bg": "rgba(37,99,235,0.10)",
    "success": "#1A7F37",
    "success_bg": "rgba(26,127,55,0.10)",
}

# 흰 배경 친화 — 채도 높은 600번대 톤
LIGHT_QUALITATIVE = [
    "#2563EB",  # blue-600
    "#059669",  # emerald-600
    "#D97706",  # amber-600
    "#DC2626",  # red-600
    "#7C3AED",  # violet-600
    "#0891B2",  # cyan-600
    "#EA580C",  # orange-600
    "#DB2777",  # pink-600
    "#65A30D",  # lime-600
    "#CA8A04",  # yellow-600
]

LIGHT_DIVERGING_KR = [
    [0.0, "#2563EB"],   # 음수 = 파랑
    [0.5, "#94A3B8"],   # 0 = 중립
    [1.0, "#E5484D"],   # 양수 = 빨강
]

LIGHT_COLORS = {
    "primary": "#2563EB",
    "success": LIGHT_SEMANTIC["up"],
    "danger": LIGHT_SEMANTIC["down"],
    "warning": LIGHT_SEVERITY["warning"],
    "neutral": LIGHT_SEMANTIC["neutral"],
    "bg": LIGHT_SURFACE["base"],
    "bg_secondary": LIGHT_SURFACE["elevated"],
    "text": LIGHT_TEXT["primary"],
    "up": LIGHT_SEMANTIC["up"],
    "up_bg": LIGHT_SEMANTIC["up_bg"],
    "down": LIGHT_SEMANTIC["down"],
    "down_bg": LIGHT_SEMANTIC["down_bg"],
}


# ════════════════════════════════════════════════════════════════
# 팔레트 패키지 + 런타임 선택
# ════════════════════════════════════════════════════════════════

_PALETTES: dict[str, dict] = {
    "dark": {
        "surface": SURFACE,
        "text": TEXT,
        "semantic": SEMANTIC,
        "severity": SEVERITY,
        "qualitative": DARK_QUALITATIVE,
        "diverging": DIVERGING_KR,
        "colors": COLORS,
    },
    "light": {
        "surface": LIGHT_SURFACE,
        "text": LIGHT_TEXT,
        "semantic": LIGHT_SEMANTIC,
        "severity": LIGHT_SEVERITY,
        "qualitative": LIGHT_QUALITATIVE,
        "diverging": LIGHT_DIVERGING_KR,
        "colors": LIGHT_COLORS,
    },
}


def active_theme() -> str:
    """현재 활성 테마("light"|"dark"). 기본값 dark.

    Streamlit 1.46+ 의 st.context.theme.type 를 읽는다. 컨텍스트가 없거나
    (스크립트 외부 호출 등) 예외 시 다크로 폴백한다.
    """
    try:
        import streamlit as st

        ctx = getattr(st, "context", None)
        theme = getattr(ctx, "theme", None) if ctx is not None else None
        if theme is not None and getattr(theme, "type", None) == "light":
            return "light"
    except Exception:
        pass
    return "dark"


def get_palette() -> dict:
    """현재 테마의 토큰 묶음을 반환.

    keys: surface, text, semantic, severity, qualitative, diverging, colors
    """
    return _PALETTES[active_theme()]
