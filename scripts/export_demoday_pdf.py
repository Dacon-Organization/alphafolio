"""demoday/presentation.html → AlphaFolio_DemoDay.pdf 내보내기.

사용법 (프로젝트 루트에서):
    python scripts/export_demoday_pdf.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "demoday" / "presentation.html"
OUT = ROOT / "demoday" / "AlphaFolio_DemoDay.pdf"


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(SRC.resolve().as_uri(), wait_until="networkidle")
        page.emulate_media(media="print")
        page.pdf(
            path=str(OUT),
            width="1280px",
            height="720px",
            print_background=True,
        )
        browser.close()
    print(f"PDF 생성 완료: {OUT} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
