"""디자인 토큰 — 단일 진실 공급원.

스펙: docs/DESIGN.md
- 한국 관습: 상승=빨강, 하락=파랑
- 다크 모드 표면 3단계
- 차트 정성/정량 팔레트 분리
"""
from __future__ import annotations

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
