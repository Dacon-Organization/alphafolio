"""인사이트 카드 생성.

Spec:
- skills/insight/pattern-rules.md       — 패턴 정의 + 임계값
- skills/insight/display-rules.md       — 카드 우선순위·아이콘
- skills/insight/safety-disclaimer.md   — 면책 자동 첨부
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from src.pipeline import skills_trace as trace
from src.skills_loader import load_all_skills


def _skills() -> dict:
    return load_all_skills(Path(__file__).resolve().parent.parent.parent / "skills")


def detect_patterns(df: pd.DataFrame, summary: dict) -> list[dict[str, Any]]:
    """패턴 매칭 → 인사이트 카드 dict 리스트.

    각 카드: {id, severity, icon, title, message, disclaimer}
    """
    cards: list[dict[str, Any]] = []
    rules = _skills().get("insight", {}).get("pattern-rules", {})

    # Skills trace 기록 — 패턴 감지 및 카드 정렬 규칙 활용
    trace.record("insight/pattern-rules", f"패턴 감지 ({len(df)}종목)")
    trace.record("insight/display-rules", "인사이트 카드 정렬 규칙 적용")

    # 1) 집중 위험 — 단일 종목 > 30%
    top_weight = df["weight_pct"].max() if "weight_pct" in df.columns else 0
    threshold_concentration = (
        rules.get("patterns", {}).get("concentration_risk", {}).get("threshold_pct", 30)
    )
    if top_weight > threshold_concentration:
        top_name = df.loc[df["weight_pct"].idxmax(), "name"]
        cards.append({
            "id": "concentration_risk",
            "severity": "warning",
            "icon": "⚠️",
            "title": "집중 위험 감지",
            "message": f"{top_name} 비중이 {top_weight:.1f}%로 포트폴리오의 큰 부분을 차지합니다.",
        })

    # 2) 손실 종목 비율 > 60%
    if summary.get("stock_count", 0) > 0:
        losing_ratio = summary["losing_count"] / summary["stock_count"] * 100
        threshold_loss = (
            rules.get("patterns", {}).get("majority_loss", {}).get("threshold_pct", 60)
        )
        if losing_ratio > threshold_loss:
            cards.append({
                "id": "majority_loss",
                "severity": "danger",
                "icon": "📉",
                "title": "손실 종목이 우세",
                "message": f"보유 {summary['stock_count']}종목 중 {summary['losing_count']}종목({losing_ratio:.0f}%)이 손실 중입니다.",
            })

    # 3) 단일 종목 포트폴리오
    if summary.get("stock_count") == 1:
        cards.append({
            "id": "single_stock",
            "severity": "info",
            "icon": "🎯",
            "title": "단일 종목 포트폴리오",
            "message": "분산 효과가 매우 제한적입니다. 추가 종목 편입을 고려해보세요.",
        })

    # 4) 큰 평가이익
    if summary.get("total_return_pct", 0) > 30:
        cards.append({
            "id": "strong_gain",
            "severity": "success",
            "icon": "🚀",
            "title": "포트폴리오 호조",
            "message": f"총 수익률 {summary['total_return_pct']:.1f}%로 양호한 성과를 보이고 있습니다.",
        })

    # 5) 큰 평가손실
    if summary.get("total_return_pct", 0) < -20:
        cards.append({
            "id": "deep_drawdown",
            "severity": "danger",
            "icon": "⚠️",
            "title": "큰 폭의 평가손실",
            "message": f"총 수익률 {summary['total_return_pct']:.1f}%. 손절·재구성 검토가 필요할 수 있습니다.",
        })

    # 면책 부착
    disclaimer = (
        _skills().get("insight", {}).get("safety-disclaimer", {})
        .get("default_disclaimer", "본 분석은 투자 권유가 아니며 참고용입니다.")
    )
    for c in cards:
        c["disclaimer"] = disclaimer
    # 면책 자동 첨부 스킬 사용 기록
    trace.record("insight/safety-disclaimer", "면책 자동 첨부")

    return _prioritize(cards)


def _prioritize(cards: list[dict]) -> list[dict]:
    """Spec: skills/insight/display-rules.md#priority — danger > warning > info > success"""
    order = {"danger": 0, "warning": 1, "info": 2, "success": 3}
    return sorted(cards, key=lambda c: order.get(c["severity"], 99))
