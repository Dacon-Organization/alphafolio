# AlphaFolio — PLAF Demo Day 산출물

발표·심사 준비용 결과물 모음. 모두 정적 파일로 브라우저에서 바로 열 수 있습니다.

| # | 파일 | 용도 | 여는 법 |
|---|------|------|---------|
| 1 | `feature_guide.html` | **기능 & 계산 공식 가이드** — 전체 기능·동작·공식(수익률/HHI/샤프/MDD/베타/FIFO실현손익/배당 등)을 쉽고 자세히 | 브라우저로 열기 |
| 2 | `presentation.html` → `AlphaFolio_DemoDay.pdf` | **발표 덱(15슬라이드, 16:9)** — 아이디어·완성도·디자인 + 계산 근거 부록·로드맵 | PDF 바로 사용 / HTML 인쇄로 재생성 |
| 3 | `thumbnail.html` → `AlphaFolio_thumbnail.png` | **썸네일(1200×750, 2x)** — PPT 첫 화면·갤러리 카드 | PNG 바로 사용 |
| 4 | `qna.html` | **심사위원 예상 Q&A** — 6개 카테고리 + 30초 피치 | 브라우저로 열기 |

## PDF / PNG 재생성

HTML을 수정한 뒤 아래로 다시 내보낼 수 있습니다(Playwright chromium 필요).

```powershell
# 발표 PDF (1280x720, 15p)
python -c "from playwright.sync_api import sync_playwright; from pathlib import Path; \
import sys; \
[ (lambda p: (lambda pg: (pg.goto(Path('demoday/presentation.html').resolve().as_uri(), wait_until='networkidle'), pg.emulate_media(media='print'), pg.pdf(path='demoday/AlphaFolio_DemoDay.pdf', width='1280px', height='720px', print_background=True, page_ranges='1-15')))(p.chromium.launch().new_page()))(sync_playwright().start()) ]"
```

> 실무에서는 위 한 줄 대신 `scripts/` 에 export 스크립트를 두는 것을 권장.
> 간단히는 각 HTML 을 크롬에서 열고 **인쇄 → PDF로 저장**(배경 그래픽 켜기)해도 됩니다.

## 시연 핵심 수치 (데모 풀 시나리오 기준, 2026-06-11 환율 정합성 수정 반영)

- 자산곡선 **+21.1%** · 샤프 **1.98** · MDD **−6.3%**
- 포트폴리오 121.1 vs 코스피 119.2 vs S&P 119.8 → **시장 대비 초과**
- 매매 승률 **74%** · 손익비 **2.34** · 평균보유 58일
- 배당 연환산 **1,179만원** (수익률 2.31%) · 평균 종목 상관 **0.01**
- 보유 기준: 총 평가 **4억 4,088만원** (US 13.4% 포함, 1,350원/$) · 총 수익률 **−13.59%**
- 리밸런싱 시뮬레이터: SK하이닉스 43.2→20% 시 **HHI 2601→1858** (분산 개선)
- 테스트 **159 passed**

## 10분 발표 타임라인 (권장)

| 시간 | 슬라이드 | 내용 |
|------|----------|------|
| 0:00–0:30 | 01 | 타이틀 — 한 줄 소개 |
| 0:30–1:30 | 02 | 문제 — 엑셀과 싸우는 개인 투자자 |
| 1:30–2:30 | 03 | 솔루션 — 파일 한 장 → 5초 대시보드 |
| 2:30–5:00 | 04 + 라이브 데모 | 온보딩 원클릭 데모 → 홈 KPI → 성과분석 → 리스크(리밸런싱 시뮬레이터) → 매매일지 |
| 5:00–7:00 | 05–07 | 차별점 3종 — Skills.md · 시간축 · 매매일지 |
| 7:00–8:00 | 08–09 | 완성도(159 tests) · 아키텍처 |
| 8:00–9:00 | 10–11 | 디자인(테마 토글) · 확장성 |
| 9:00–10:00 | 14–15 | 로드맵 · 클로징 |

> 슬라이드 12–13(계산 공식 부록)은 본 발표에서 **스킵**하고 Q&A 때 근거 자료로 사용.
> 모든 분석은 통계 요약이며 투자 자문이 아닙니다.
