"""숫자·통화 포맷터 — 한국식 단위 분리.

스펙: docs/DESIGN.md §6
- 1억 이상: "1억 2,345만원" (억+만)
- 1만 이상 1억 미만: "9,177만원"
- 1만 미만: "₩3,200"
- 소수점 이하 원 생략
"""
from __future__ import annotations


def format_currency(amount: float, currency: str = "KRW") -> str:
    """한국식 통화 포맷.

    Examples:
        >>> format_currency(91_770_000)
        '9,177만원'
        >>> format_currency(123_450_000)
        '1억 2,345만원'
        >>> format_currency(3200)
        '₩3,200'
        >>> format_currency(-50_000)
        '-5만원'
    """
    if currency == "USD":
        return f"${amount:,.2f}"

    if amount == 0:
        return "₩0"

    sign = "-" if amount < 0 else ""
    abs_amount = abs(amount)

    # 1억 이상: 억+만 분리
    if abs_amount >= 1e8:
        eok = int(abs_amount // 1e8)
        man_remainder = int((abs_amount % 1e8) // 1e4)
        if man_remainder > 0:
            return f"{sign}{eok}억 {man_remainder:,}만원"
        return f"{sign}{eok}억원"

    # 1만 이상 1억 미만: 만 단위
    if abs_amount >= 1e4:
        man = int(abs_amount // 1e4)
        return f"{sign}{man:,}만원"

    # 1만 미만: 원 단위
    return f"{sign}₩{int(abs_amount):,}"


def format_currency_compact(amount: float, currency: str = "KRW") -> str:
    """차트 축 등 폭 좁은 곳에서 사용 — '9,177만' (원 생략)."""
    if currency == "USD":
        return f"${amount/1e3:,.1f}K" if abs(amount) >= 1e3 else f"${amount:,.0f}"
    if amount == 0:
        return "0"
    sign = "-" if amount < 0 else ""
    a = abs(amount)
    if a >= 1e8:
        return f"{sign}{a/1e8:,.1f}억"
    if a >= 1e4:
        return f"{sign}{int(a/1e4):,}만"
    return f"{sign}{int(a):,}원"


def format_percent(value: float, signed: bool = True, decimals: int = 2) -> str:
    """퍼센트 포맷. 0에 가까운 값은 '≈0%'."""
    if abs(value) < 0.01:
        return "≈0%"
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{value:.{decimals}f}%"


def kr_delta_class(value: float) -> str:
    """수익률에 대한 한국 관습 색상 토큰 키 반환.

    >>> kr_delta_class(3.2)
    'up'
    >>> kr_delta_class(-1.5)
    'down'
    >>> kr_delta_class(0)
    'neutral'
    """
    if value > 0:
        return "up"
    if value < 0:
        return "down"
    return "neutral"
