"""숫자·통화 포맷터."""
from __future__ import annotations


def format_currency(amount: float, currency: str = "KRW") -> str:
    if currency == "USD":
        return f"${amount:,.2f}"
    if abs(amount) >= 1e8:
        return f"₩{amount/1e8:,.2f}억"
    if abs(amount) >= 1e4:
        return f"₩{amount/1e4:,.0f}만"
    return f"₩{amount:,.0f}"


def format_percent(value: float, signed: bool = True) -> str:
    sign = "+" if signed and value > 0 else ""
    return f"{sign}{value:.2f}%"
