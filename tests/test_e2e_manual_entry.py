"""Playwright E2E — 직접 입력 경로 + 페르소나 샘플 로드 검증.

PR #51 의 enrich_with_live_prices 가 어떤 입력 경로든 (CSV/샘플/직접입력)
보유 종목 현재가를 실시간 시세로 채운다는 사실을, 사용자가 실제로 가장
많이 쓸 시나리오(직접 입력)와 PR #55 의 페르소나 샘플로 검증한다.

실행:
    RUN_LIVE=1 pytest tests/test_e2e_manual_entry.py -v
"""
from __future__ import annotations

import os
import re

import pytest

if os.environ.get("RUN_LIVE") != "1":
    pytest.skip(
        "RUN_LIVE=1 미설정 — 네트워크 + Streamlit 서버 의존 E2E",
        allow_module_level=True,
    )

try:
    from playwright.sync_api import Page, expect
except ImportError:  # pragma: no cover
    pytest.skip("playwright 미설치", allow_module_level=True)


# ─── 헬퍼 ──────────────────────────────────────────────────────────


def _go_to_direct_entry_tab(page: Page) -> None:
    """홈 → '✏️ 직접 입력' 탭."""
    page.get_by_role("tab", name=re.compile("직접 입력")).click()
    expect(page.get_by_text("종목 검색")).to_be_visible(timeout=20_000)


def _add_holding(page: Page, query: str, expect_option: str) -> None:
    """검색 → 자동완성 결과 선택 → '➕ 추가' 클릭.

    Streamlit text_input 은 blur 시점에만 값이 서버로 전송되므로
    fill() 후 press("Tab") 으로 명시적 blur 트리거.
    """
    search_input = page.get_by_label(re.compile("종목 검색"))
    search_input.fill(query)
    search_input.press("Tab")  # blur → Streamlit 이 서버에 값 전송 + rerun
    # rerun 후 자동완성 selectbox 가 나타나길 대기
    page.get_by_label(re.compile("종목 선택")).wait_for(timeout=20_000)
    page.get_by_label(re.compile("종목 선택")).click()
    page.get_by_role("option", name=re.compile(expect_option)).first.click()

    # "➕ 추가" 버튼 클릭 — 시세 자동 조회는 기본 체크되어 있음
    page.get_by_role("button", name=re.compile("➕\\s*추가")).click()
    # 추가 후 "추가된 종목" 섹션이 보여야 함
    expect(page.get_by_text("추가된 종목")).to_be_visible(timeout=30_000)


def _load_persona_sample(page: Page, persona_label_pattern: str) -> None:
    """홈 → '🎯 샘플 데이터' 탭 → 페르소나 선택 → 불러오기.

    persona_label_pattern: SAMPLE_OPTIONS 라벨 부분 매칭 (예: "보수형")
    """
    page.get_by_role("tab", name=re.compile("샘플 데이터")).click()
    page.get_by_role("combobox").click()
    page.get_by_role("option", name=re.compile(persona_label_pattern)).click()
    page.get_by_role("button", name=re.compile("샘플 불러오기")).click()
    expect(page.get_by_text("📁 현재 데이터")).to_be_visible(timeout=30_000)


# ─── 시나리오 1: 직접 입력 단일 종목 → 분석 ─────────────────


def _sidebar(page: Page):
    """사이드바 영역으로 scope (strict-mode 위반 회피)."""
    return page.get_by_test_id("stSidebar")


class TestManualEntrySingleHolding:
    def test_add_one_holding_and_analyze(self, page: Page) -> None:
        """삼성전자 1종목 직접 추가 → '🚀 분석 시작' → 메인 화면 KPI 표시."""
        _go_to_direct_entry_tab(page)
        _add_holding(page, query="삼성전자", expect_option=r"삼성전자.*005930")

        # "🚀 분석 시작" 버튼
        analyze_btn = page.get_by_role("button", name=re.compile("분석 시작"))
        expect(analyze_btn).to_be_visible(timeout=10_000)
        analyze_btn.click()

        # 사이드바에 "📁 현재 데이터" + 1종목 표시
        expect(_sidebar(page).get_by_text("📁 현재 데이터")).to_be_visible(timeout=30_000)
        expect(_sidebar(page).get_by_text(re.compile(r"^1\s*종목$"))).to_be_visible()

        # 메인 페이지에 KPI/인사이트 섹션 노출
        expect(page.get_by_text(re.compile("핵심 인사이트"))).to_be_visible(timeout=20_000)


# ─── 시나리오 2: 직접 입력 다중 종목 → 비중 표시 ─────────


class TestManualEntryMultipleHoldings:
    def test_add_two_holdings_returns_visible(self, page: Page) -> None:
        """삼성전자 + 카카오 2종목 추가 → 분석 → 사이드바 2종목 인식."""
        _go_to_direct_entry_tab(page)
        _add_holding(page, query="삼성전자", expect_option=r"삼성전자.*005930")
        # 두 번째 추가 전 Streamlit rerun 안정화 대기
        page.wait_for_timeout(500)
        _add_holding(page, query="카카오", expect_option=r"카카오.*035720")

        # "🚀 분석 시작" → enrich → 사이드바에 2종목 인식
        page.get_by_role("button", name=re.compile("분석 시작")).click()
        sb = _sidebar(page)
        expect(sb.get_by_text("📁 현재 데이터")).to_be_visible(timeout=30_000)
        expect(sb.get_by_text(re.compile(r"^2\s*종목$"))).to_be_visible()
        # 분석 모드 격상 — 사이드바 배지로 확인 (enrich + analyze_basic 작동 증거)
        expect(sb.get_by_text(re.compile(r"(표준|전체|기본)\s*분석"))).to_be_visible()


# ─── 시나리오 3: 페르소나 샘플 — 보수형 로드 ─────────────


class TestPersonaConservativeSample:
    def test_load_conservative_persona(self, page: Page) -> None:
        """🛡️ 보수형 샘플 → 정확한 파일명 + 4종목 로드 + 분석 모드 진입."""
        _load_persona_sample(page, "보수형")

        sb = _sidebar(page)
        expect(sb.get_by_text("sample_conservative.csv")).to_be_visible(timeout=20_000)
        expect(sb.get_by_text(re.compile(r"^4\s*종목$"))).to_be_visible()
        # enrich 작동 시 standard_mode/full_mode 로 격상 → 분석 배지 노출
        expect(sb.get_by_text(re.compile(r"(표준|전체)\s*분석"))).to_be_visible()


# ─── 시나리오 4: 페르소나 샘플 — 공격형 차별화 ──────────


class TestPersonaAggressiveSample:
    def test_load_aggressive_persona(self, page: Page) -> None:
        """🚀 공격형 샘플 → 정확한 파일명 + 4종목 로드 + 분석 모드 진입."""
        _load_persona_sample(page, "공격형")

        sb = _sidebar(page)
        expect(sb.get_by_text("sample_aggressive.csv")).to_be_visible(timeout=20_000)
        expect(sb.get_by_text(re.compile(r"^4\s*종목$"))).to_be_visible()
        expect(sb.get_by_text(re.compile(r"(표준|전체)\s*분석"))).to_be_visible()
