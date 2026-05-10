"""inline 스타일 헬퍼 — Streamlit 1.57+ 의 <style> sanitize 우회.

Streamlit 1.57.0 의 unsafe_allow_html 은 <style>/<script> 태그를 strip 합니다.
따라서 모든 컴포넌트는 inline style="..." 로 디자인 토큰을 적용합니다.

스펙: docs/DESIGN.md
"""
from __future__ import annotations

from src.utils.colors import SEMANTIC, SEVERITY, SURFACE, TEXT


# ─── 자주 쓰는 inline style 조각 (모듈 import 시 1회 평가) ────────
FONT_STACK = (
    "'Pretendard Variable', Pretendard, -apple-system, BlinkMacSystemFont, "
    "system-ui, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif"
)
MONO_STACK = "'JetBrains Mono', 'D2Coding', ui-monospace, monospace"

CARD_STYLE = (
    f"background:{SURFACE['elevated']};"
    f"border-radius:12px;padding:18px 20px;"
    f"font-family:{FONT_STACK};"
    f"word-break:keep-all;"
)
CURRENCY_STYLE = (
    f"font-family:{FONT_STACK};"
    f"font-variant-numeric:tabular-nums;"
    f"white-space:nowrap;"
)


def inject_global_css() -> None:
    """no-op (Streamlit 1.57 의 <style> sanitize 정책상 글로벌 CSS 불가).

    page set_page_config 직후 호출 보존 — 향후 Streamlit 버전에 따라
    config.toml [theme] 매핑이나 components.v1.html 트릭으로 확장 가능.
    """
    return None


def badge(text: str, variant: str = "neutral") -> str:
    """Stripe 스타일 배지 — inline style.

    Args:
        text: 표시 텍스트 (예: "+3.2%")
        variant: "up" | "down" | "neutral"
    """
    if variant == "up":
        bg, fg = SEMANTIC["up_bg"], SEMANTIC["up"]
    elif variant == "down":
        bg, fg = SEMANTIC["down_bg"], SEMANTIC["down"]
    else:
        bg, fg = SEMANTIC["neutral_bg"], SEMANTIC["neutral"]
    return (
        f'<span style="display:inline-block;padding:3px 10px;border-radius:999px;'
        f'font-size:12px;font-weight:600;font-variant-numeric:tabular-nums;'
        f'background:{bg};color:{fg};font-family:{FONT_STACK};">{text}</span>'
    )


def currency_span(text: str) -> str:
    """통화 텍스트 — nowrap + 등폭 숫자."""
    return f'<span style="{CURRENCY_STYLE}">{text}</span>'


def insight_card(severity: str, icon: str, title: str, message: str) -> str:
    """Linear 스타일 인사이트 카드 — left-border 없이 dot+bg.

    Args:
        severity: "danger" | "warning" | "info" | "success"
    """
    sev_bg = SEVERITY.get(f"{severity}_bg", SEVERITY["info_bg"])
    sev_fg = SEVERITY.get(severity, SEVERITY["info"])
    return (
        f'<div style="display:flex;align-items:flex-start;gap:12px;'
        f'background:{sev_bg};border-radius:10px;padding:14px 18px;'
        f'margin-bottom:10px;font-family:{FONT_STACK};word-break:keep-all;">'
        f'<div style="width:8px;height:8px;border-radius:50%;margin-top:8px;'
        f'flex-shrink:0;background:{sev_fg};"></div>'
        f'<div style="flex:1;">'
        f'<div style="font-weight:600;font-size:14px;color:{TEXT["primary"]};margin-bottom:4px;">'
        f'{icon} {title}'
        f'</div>'
        f'<div style="font-size:13px;color:{TEXT["secondary"]};line-height:1.5;">'
        f'{message}'
        f'</div>'
        f'</div>'
        f'</div>'
    )


def kpi_card(label: str, value: str, delta_html: str | None = None) -> str:
    """KPI 카드 — 라벨/값/delta 위계.

    Args:
        label: 카드 상단 라벨
        value: 큰 숫자 또는 통화 (HTML 가능)
        delta_html: 하단 보조 정보 (배지 또는 텍스트, HTML)
    """
    delta_block = f'<div style="margin-top:8px;">{delta_html}</div>' if delta_html else ""
    return (
        f'<div style="background:{SURFACE["elevated"]};border-radius:12px;'
        f'padding:16px 18px;font-family:{FONT_STACK};word-break:keep-all;">'
        f'<div style="font-size:12px;color:{TEXT["secondary"]};letter-spacing:0.04em;">'
        f'{label}'
        f'</div>'
        f'<div style="font-size:28px;font-weight:700;color:{TEXT["primary"]};'
        f'margin-top:6px;font-variant-numeric:tabular-nums;white-space:nowrap;">'
        f'{value}'
        f'</div>'
        f'{delta_block}'
        f'</div>'
    )


def hero(title: str = "AlphaFolio", tagline: str = "") -> str:
    """idle landing hero — 단일 강한 hero."""
    return (
        f'<div style="text-align:center;padding:32px 0 16px 0;'
        f'font-family:{FONT_STACK};">'
        f'<div style="display:inline-block;font-size:44px;font-weight:800;'
        f'letter-spacing:-0.03em;color:{SEMANTIC["up"]};margin:0;">{title}</div>'
        f'<p style="font-size:16px;color:{TEXT["secondary"]};margin:12px 0 0 0;'
        f'word-break:keep-all;">{tagline}</p>'
        f'</div>'
    )


def uploader_box(icon: str, title: str, sub: str) -> str:
    """업로더 안내 박스 — solid border (dashed AI 슬롭 회피)."""
    return (
        f'<div style="background:{SURFACE["elevated"]};'
        f'border:1px solid {SURFACE["overlay"]};border-radius:16px;'
        f'padding:36px 24px;text-align:center;font-family:{FONT_STACK};'
        f'word-break:keep-all;">'
        f'<div style="font-size:36px;margin-bottom:8px;">{icon}</div>'
        f'<div style="font-size:18px;font-weight:600;color:{TEXT["primary"]};'
        f'margin:8px 0 4px 0;">{title}</div>'
        f'<p style="font-size:13px;color:{TEXT["secondary"]};margin:0;">{sub}</p>'
        f'</div>'
    )


def banner(label: str, value_html: str, meta: str) -> str:
    """헤더 배너 — 그라데이션 제거, 단색 + 좌측 액센트."""
    return (
        f'<div style="background:{SURFACE["elevated"]};'
        f'border-left:4px solid {SEMANTIC["up"]};'
        f'padding:24px 28px;border-radius:12px;margin-bottom:16px;'
        f'font-family:{FONT_STACK};word-break:keep-all;">'
        f'<p style="font-size:12px;color:{TEXT["secondary"]};margin:0 0 8px 0;'
        f'letter-spacing:0.05em;">{label}</p>'
        f'<p style="font-size:36px;font-weight:700;color:{TEXT["primary"]};'
        f'margin:0;letter-spacing:-0.02em;font-variant-numeric:tabular-nums;'
        f'white-space:nowrap;">{value_html}</p>'
        f'<p style="font-size:13px;color:{TEXT["secondary"]};margin:8px 0 0 0;">{meta}</p>'
        f'</div>'
    )
