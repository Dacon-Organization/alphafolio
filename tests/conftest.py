"""pytest 공통 설정.

- src/ 를 import 경로에 추가
- Spec-3 보강: Streamlit subprocess + Playwright Page fixture 공용화
  → RUN_LIVE=1 일 때만 실제 사용되며 fixture 정의 자체는 비용 0
  → playwright 는 page fixture 안에서 lazy import (미설치 환경 안전)
"""
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Iterator

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))


_ENTRY = ROOT / "streamlit_app.py"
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
    """Streamlit 서버를 별도 프로세스로 띄우고 URL 반환 (session-scope).

    RUN_LIVE=1 인 테스트들이 공유. 한 번 띄워서 여러 테스트 재사용.
    """
    port = _find_free_port()
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(_ENTRY),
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
def page(streamlit_server: str):
    """매 테스트마다 새 브라우저 컨텍스트.

    Playwright 는 여기서 lazy import — 미설치 환경에서도 conftest 로딩은 OK.
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 900})
        pg = ctx.new_page()
        pg.set_default_timeout(15_000)
        pg.goto(streamlit_server, wait_until="networkidle")
        try:
            yield pg
        finally:
            ctx.close()
            browser.close()
