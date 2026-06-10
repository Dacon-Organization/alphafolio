"""Skills 근거 뱃지 — dialog 기반 (Spec-2 리팩터).

변경: expander(raw MD 노출) → 작은 chip 버튼 + @st.dialog 상세 팝업.
메인 콘텐츠에서는 skill 이름을 chip으로만 표시하고,
클릭 시 한국어 요약 + 원문 탭 구성의 dialog를 보여준다.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

_SKILLS_ROOT = Path(__file__).resolve().parent.parent.parent / "skills"

_KO_SUMMARIES: dict[str, dict[str, str]] = {
    "analysis/basic-metrics": {
        "name": "기본 지표 계산",
        "summary": "수익률 = (현재가 - 매수가) / 매수가 × 100\n평가금액 = 보유수량 × 현재가\n포트폴리오 비중 = 개별 평가금액 / 총 평가금액",
        "when": "데이터 로드 즉시 모든 종목에 적용",
    },
    "analysis/portfolio-metrics": {
        "name": "포트폴리오 통합 지표",
        "summary": "총 손익, 가중평균 수익률, 수익/손실 종목 분류 등 포트폴리오 전체 수준의 지표를 계산합니다.",
        "when": "기본 지표 계산 완료 후 집계",
    },
    "analysis/currency-rules": {
        "name": "통화 처리 규칙",
        "summary": "KRW·USD 혼합 포트폴리오는 USD 평가금액을 원화 환산(고정 1,350원/달러)하여 합산합니다.",
        "when": "한국·미국 종목 혼합 시 자동 적용",
    },
    "analysis/advanced-metrics": {
        "name": "고급 리스크 지표",
        "summary": "샤프지수(위험 대비 초과수익), MDD(최대 낙폭), 베타(시장 민감도), 변동성(수익률 표준편차)을 계산합니다.",
        "when": "충분한 수익률 데이터(≥5종목) 존재 시",
    },
    "analysis/tax-fee-impact": {
        "name": "세금·수수료 영향",
        "summary": "증권거래세(0.2%), 매매수수료(0.015%), 양도소득세 기준을 적용해 세후 실질 수익률을 추정합니다.",
        "when": "손익 계산 시 세전/세후 구분 표시",
    },
    "analysis/correlation-diversification": {
        "name": "상관관계 & 분산도",
        "summary": "종목 간 수익률 상관관계를 분석해 포트폴리오 분산 효과를 측정합니다. 상관계수가 낮을수록 분산 효과가 큽니다.",
        "when": "수익률 데이터가 있는 종목 ≥3개",
    },
    "analysis/fundamental-metrics": {
        "name": "재무 핵심 지표",
        "summary": "PER(주가수익비율), PBR(주가순자산비율), ROE(자기자본이익률), 부채비율을 재무제표에서 계산합니다.",
        "when": "종목 상세 탭 — 빌드타임 캐시 데이터 사용",
    },
    "insight/pattern-rules": {
        "name": "패턴 감지 규칙",
        "summary": "집중 위험(HHI≥2500), 큰 평가손실(-30% 이하), 섹터 편중 등 포트폴리오의 주요 패턴을 자동 감지합니다.",
        "when": "포트폴리오 분석 완료 후 즉시 실행",
    },
    "insight/display-rules": {
        "name": "인사이트 표시 규칙",
        "summary": "위험도(danger→warning→info→success) 순으로 인사이트를 정렬하고 최대 3개를 우선 표시합니다.",
        "when": "모든 패턴 감지 완료 후",
    },
    "insight/safety-disclaimer": {
        "name": "투자 안전 고지",
        "summary": "모든 인사이트는 참고 정보이며 투자 판단을 보장하지 않습니다. 최종 판단은 본인의 책임입니다.",
        "when": "항상 표시",
    },
    "insight/disclosure-anomaly": {
        "name": "공시 이상 감지",
        "summary": "유상증자(희석 위험), 자기주식 취득/처분, 임원·주요주주 거래 등 주의 공시를 자동 분류합니다.",
        "when": "종목상세 — 공시 탭 접근 시",
    },
    "parsing/file-detection": {
        "name": "파일 자동 인식",
        "summary": "CSV/XLSX/TSV 파일의 인코딩(UTF-8/CP949)과 구분자를 자동 감지해 오류 없이 파싱합니다.",
        "when": "파일 업로드 직후",
    },
    "parsing/column-mapping": {
        "name": "컬럼 동의어 매핑",
        "summary": "증권사마다 다른 컬럼명(종목코드/티커, 평균단가/매수가 등)을 표준 컬럼명으로 자동 변환합니다.",
        "when": "파일 인식 직후",
    },
    "viz/chart-selection": {
        "name": "차트 자동 선택",
        "summary": "데이터 특성(종목 수, 컬럼 종류)에 따라 최적 차트 유형을 자동으로 선택합니다.",
        "when": "각 분석 섹션 렌더링 시",
    },
    "report/report-flow": {
        "name": "리포트 생성 흐름",
        "summary": "핵심 지표 → 인사이트 요약 → 종목 테이블 → 차트 순서로 마크다운/CSV 리포트를 생성합니다.",
        "when": "리포트 페이지 방문 시",
    },
}


@st.cache_data(show_spinner=False)
def _read_skill_content(skill_path: str) -> tuple[str, str, str]:
    """(display_name, description, full_content) 반환."""
    try:
        md_file = _SKILLS_ROOT / f"{skill_path}.md"
        content = md_file.read_text(encoding="utf-8")
        display_name = skill_path.split("/")[-1]
        for line in content.splitlines():
            line = line.strip()
            if line.startswith("# "):
                display_name = line[2:].strip()
                break
        ko = _KO_SUMMARIES.get(skill_path, {})
        description = ko.get("summary", content[:120].replace("\n", " "))
        return display_name, description, content
    except Exception:
        stem = skill_path.split("/")[-1]
        ko = _KO_SUMMARIES.get(skill_path, {})
        return ko.get("name", stem), ko.get("summary", "(설명 없음)"), ""


@st.dialog("📐 분석 방법 상세", width="large")
def _skill_detail_dialog() -> None:
    """dialog 내부 — session_state._skill_dialog_ctx 에서 내용 로드."""
    ctx = st.session_state.get("_skill_dialog_ctx", {})
    ko = _KO_SUMMARIES.get(ctx.get("path", ""), {})

    st.markdown(f"### {ctx.get('name', '')}")
    if ko.get("when"):
        st.caption(f"🕐 **실행 시점:** {ko['when']}")
    st.divider()

    tab_ko, tab_raw = st.tabs(["🇰🇷 한국어 요약", "📄 원문 (Skills.md)"])
    with tab_ko:
        st.markdown(ko.get("summary", ctx.get("description", "(요약 없음)")))
    with tab_raw:
        content = ctx.get("content", "")
        if content:
            with st.container(height=380):
                st.markdown(content)
        else:
            st.caption("(원문 파일 없음)")
    st.caption(f"파일: `skills/{ctx.get('path', '')}.md`")


def skill_badge(skill_paths: list[str], prefix: str = "📐") -> None:
    """skill chip 버튼 렌더 — 클릭 시 dialog 팝업.

    메인 콘텐츠에서는 가로로 배열된 chip 버튼만 표시.
    각 chip 클릭 → @st.dialog 로 한국어 요약 + 원문 팝업.
    """
    if not skill_paths:
        return
    cols = st.columns(len(skill_paths))
    for col, path in zip(cols, skill_paths):
        stem = path.split("/")[-1]
        ko = _KO_SUMMARIES.get(path, {})
        label = ko.get("name", stem)
        with col:
            if st.button(
                f"{prefix} {label}",
                key=f"skb_{path.replace('/', '_')}",
                help=ko.get("summary", "클릭하면 분석 방법 상세를 확인합니다."),
                use_container_width=True,
            ):
                display_name, description, content = _read_skill_content(path)
                st.session_state["_skill_dialog_ctx"] = {
                    "name": ko.get("name", display_name),
                    "description": description,
                    "content": content,
                    "path": path,
                }
                _skill_detail_dialog()
