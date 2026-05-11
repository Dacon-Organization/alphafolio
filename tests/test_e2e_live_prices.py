"""Playwright E2E — Spec-3 보유 종목 실시간 시세 주입 검증.

이 테스트는 실제 KRX/yfinance 네트워크 호출이 발생하므로 RUN_LIVE=1 가드.
실행:
    pip install pytest-playwright
    playwright install chromium
    RUN_LIVE=1 pytest tests/test_e2e_live_prices.py -v

시나리오 (PR #51 + #52 설계):
    1. 빈 current_price CSV(=샘플) 로드 → 보유 종목 테이블에 현재가가
       모두 채워지고 수익률이 숫자로 표시되는지
    2. 사이드바 "🔄 시세 새로고침" 클릭 → 캐시 비워지고 재조회되는지
    3. 메인 테이블의 005930 현재가 == 종목상세 가격 탭 마지막 종가
       (PR #52 의 캐시 공유로 정합화)
"""
from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterator

import pytest

if os.environ.get("RUN_LIVE") != "1":
    pytest.skip(
        "RUN_LIVE=1 미설정 — 네트워크 + Streamlit 서버 의존 E2E",
        allow_module_level=True,
    )

try:
    from playwright.sync_api import Page, expect, sync_playwright
except ImportError:  # pragma: no cover
    pytest.skip(
        "playwright 미설치: `pip install pytest-playwright && playwright install chromium`",
        allow_module_level=True,
    )


ROOT = Path(__file__).resolve().parent.parent
ENTRY = ROOT / "streamlit_app.py"
_PORT_RANGE = (8701, 8720)
_BOOT_TIMEOUT_S = 45


def _find_free_port() -> int:
    """Streamlit 가 쓸 사용 가능한 포트 1개."""
    for port in range(*_PORT_RANGE):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError(f"포트 사용 가능 범위 {_PORT_RANGE} 모두 점유됨")


def _wait_until_responsive(host: str, port: int, timeout_s: float) -> None:
    """Streamlit 서버가 응답하기 시작할 때까지 polling."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            if s.connect_ex((host, port)) == 0:
                return
        time.sleep(0.5)
    raise TimeoutError(f"Streamlit @ {host}:{port} {timeout_s}s 내 미응답")


@pytest.fixture(scope="session")
def streamlit_server() -> Iterator[str]:
    """Streamlit 서버를 별도 프로세스로 띄우고 URL 반환."""
    port = _find_free_port()
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ENTRY),
            "--server.port", str(port),
            "--server.headless", "true",
            "--server.runOnSave", "false",
            "--browser.gatherUsageStats", "false",
            "--logger.level", "error",
        ],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_until_responsive("127.0.0.1", port, _BOOT_TIMEOUT_S)
        # Streamlit 은 TCP open 후에도 첫 페이지 build 에 1~2초 더 필요
        time.sleep(2.0)
        yield f"http://127.0.0.1:{port}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture
def page(streamlit_server: str) -> Iterator[Page]:
    """매 테스트마다 새 브라우저 컨텍스트."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 900})
        page = ctx.new_page()
        page.set_default_timeout(15_000)
        page.goto(streamlit_server, wait_until="networkidle")
        try:
            yield page
        finally:
            ctx.close()
            browser.close()


# ─── 헬퍼: 샘플 로드 ──────────────────────────────────────────────


def _load_kr_basic_sample(page: Page) -> None:
    """홈 → '🎯 샘플 데이터' 탭 → '간소 한국' 선택 → 불러오기.

    sample_kr_basic.csv 는 current_price 컬럼이 아예 없으므로,
    enrich 가 채워야만 수익률이 표시된다. (검증 핵심)
    """
    # Streamlit 의 탭은 role="tab"
    page.get_by_role("tab", name=re.compile("샘플 데이터")).click()
    # selectbox 클릭 → '간소' 옵션
    page.get_by_role("combobox").click()
    page.get_by_role("option", name=re.compile("간소.*한국")).click()
    page.get_by_role("button", name=re.compile("샘플 불러오기")).click()
    # 사이드바에 "현재 데이터" 가 보이면 로드 완료
    expect(page.get_by_text("📁 현재 데이터")).to_be_visible(timeout=30_000)


# ─── 시나리오 1: current_price 자동 채움 ─────────────────────────


class TestEnrichFillsMissingCurrentPrice:
    def test_table_shows_numeric_returns(self, page: Page) -> None:
        _load_kr_basic_sample(page)

        # 포트폴리오 페이지로 이동 (사이드바 page_link)
        page.get_by_role("link", name=re.compile("포트폴리오")).first.click()
        # 분석이 끝나길 기다림 (수익률 헤더 또는 차트)
        expect(page.get_by_text("종목별 비중")).to_be_visible(timeout=30_000)

        # 페이지 본문에 수익률 % 패턴이 1개 이상 보여야 함
        # (모든 row 가 NaN이면 "-" 만 나오고 매치 없음)
        body_text = page.locator("body").inner_text()
        percent_matches = re.findall(r"[-+]?\d+\.\d+%", body_text)
        assert len(percent_matches) >= 1, (
            f"수익률 % 표시 없음 — enrich 미작동 의심. body 발췌:\n{body_text[:500]}"
        )


# ─── 시나리오 2: 시세 새로고침 버튼 ─────────────────────────────


class TestSidebarRefreshButton:
    def test_refresh_button_triggers_reload(self, page: Page) -> None:
        _load_kr_basic_sample(page)

        refresh_btn = page.get_by_role("button", name=re.compile("시세 새로고침"))
        expect(refresh_btn).to_be_visible()

        # 클릭 → st.rerun 발생 → 페이지가 다시 렌더링
        refresh_btn.click()
        # 다시 사이드바 "현재 데이터" 가 보이면 rerun 성공
        expect(page.get_by_text("📁 현재 데이터")).to_be_visible(timeout=20_000)
        # 클릭 후에도 데이터가 유지되어야 함 (reset 이 아니라 refresh)
        expect(refresh_btn).to_be_visible()


# ─── 시나리오 3: 메인 테이블 ↔ 종목상세 일관성 ───────────────


class TestMainTableMatchesStockDetail:
    """PR #52 의 OHLCV 캐시 공유로 정합화된 동작.

    완전 검증은 종목상세 페이지의 가격 탭 마지막 종가를 추출해야 하나,
    Plotly 캔들스틱 차트의 마지막 close 를 DOM 으로 읽기는 어려우므로
    여기서는 종목상세 패널 헤더 캡션 "현재가: X원" 이 노출되고
    그 값이 합리적인 범위에 있는지만 검증한다.

    더 엄밀한 검증은 단위 테스트(test_price_provider.TestOhlcvCacheSharing)
    가 이미 보장 — 동일 캐시 키로 둘 다 같은 값을 본다.
    """

    def test_stock_detail_caption_shows_price(self, page: Page) -> None:
        _load_kr_basic_sample(page)

        # 종목상세 페이지로 이동
        page.get_by_role("link", name=re.compile("종목상세")).first.click()
        # 페이지 본문이 렌더되길 대기
        expect(page.get_by_text("종목 상세 패널")).to_be_visible(timeout=30_000)

        # "분석할 종목을 선택하세요" label 의 selectbox 는 페이지 안 마지막 combobox
        # (앞의 정렬용 selectbox 와 구분). 옵션 형식은 "삼성전자 (005930)".
        page.get_by_label(re.compile("분석할 종목")).click()
        page.get_by_role("option", name=re.compile(r"\(005930\)")).click()

        # 패널 헤더 캡션 "현재가: N원" — 1만원~1000만원 범위
        caption = page.get_by_text(re.compile(r"현재가:\s*[\d,]+\s*원"))
        expect(caption).to_be_visible(timeout=30_000)
        text = caption.inner_text()
        m = re.search(r"([\d,]+)\s*원", text)
        assert m, f"현재가 패턴 매치 실패: {text}"
        price = int(m.group(1).replace(",", ""))
        assert 10_000 <= price <= 10_000_000, f"비정상 가격: {price}"
