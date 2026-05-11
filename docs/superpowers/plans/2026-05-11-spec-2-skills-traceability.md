# Spec-2 Skills 활용 가시화 — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL — Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** AlphaFolio 25개 Skill .md 의 런타임 활용 흐름을 데이터로 추적해 평가자에게 가시화한다 — 데코레이터/명시 호출 기반 계측, 사이드바 패널, 카드·차트 뱃지, MD 리포트 Skills 섹션.

**Architecture:** `skills_trace.py` 가 단일 진입점. `@uses_skill(*paths)` 데코레이터로 파이프라인 함수 자동 계측, `trace.record(path, ctx)` 로 명시 호출. session_state(또는 테스트 환경 로컬 리스트)에 `SkillUsage` 누적. 사이드바 `skills_panel`, 인라인 `skills_badge`, 리포트 `build_skills_section()` 이 동일 snapshot 을 소비.

**Tech Stack:** Python 3.10+, Streamlit ≥ 1.44, `dataclasses`/`functools`/`inspect`/`time` (표준 라이브러리), 기존 `skills_loader.py`, pytest, Playwright (smoke).

**Spec source:** [`docs/superpowers/specs/2026-05-10-spec-2-skills-traceability-design.md`](../specs/2026-05-10-spec-2-skills-traceability-design.md)

**Workflow per task:** `git fetch origin && git checkout -b <branch> origin/main` → 코드 → 테스트 → commit → push → `gh pr create` → `gh pr merge --auto --squash`. 매 task 별 PR. (CLAUDE.md / skills/git-workflow 규칙 준수)

**Hybrid model 전략:**
- Plan/설계 검토 = Opus
- 단순 데코레이터 부착·뱃지 호출 추가 = Sonnet
- 분석 로직/E2E 시나리오 = Opus

---

## 0. 진행 상황 스냅샷 (2026-05-11 기준)

`commit 17238e1 — feat(spec2): Skills 활용 가시화 + 데이터 입력 탭 UI 이동 (#35)` 으로 핵심 구조는 완료. 본 plan 은 design 체크리스트 잔여분을 완성한다.

| 항목 | 상태 |
|------|------|
| `skills_trace.py` 엔진 (uses_skill / record / reset / snapshot) | ✅ |
| `skills_panel.py` (사이드바 패널) | ✅ |
| `skills_badge.py` (인라인 뱃지) | ✅ |
| `analyzer.py` @uses_skill — 2/10 함수 | 🟡 잔여 8 |
| `parser.py` @uses_skill — 0/5 함수 | ❌ |
| `visualizer.py` @uses_skill — 0/3 함수 | ❌ |
| `insight_engine.py` trace.record — 3/3 | ✅ |
| KPI 카드 뱃지 (basic-metrics, portfolio-metrics) | 🟡 잔여 advanced/currency/tax/income |
| Insight 카드 뱃지 (pattern/display-rules) | ✅ |
| `5_📄_리포트.py` build_skills_section() | ✅ |
| `5_📄_리포트.py` report domain trace.record | ❌ |
| smoke E2E — 사이드바 패널 N/25 ≥ 10 검증 | 🟡 현재 5/25 |
| README M9.2 Skills 가시화 섹션 | ❌ |

**목표 활성도:** 5/25 → **≥ 20/25** (parser 5 + analyzer 잔여 8 + viz 3 + report 4 추가).

---

## File Structure

### Create
| 경로 | 책임 |
|------|------|
| `investment-dashboard-hackathon/docs/superpowers/plans/2026-05-11-spec-2-skills-traceability.md` | 본 plan 문서 (Task 0) |
| `investment-dashboard-hackathon/tests/test_skills_trace_coverage.py` | 도메인별 커버리지 검증 (Task 6) |

### Modify
| 경로 | 변경 |
|------|------|
| `src/pipeline/parser.py` | 5개 함수에 `@uses_skill` (Task 1) |
| `src/pipeline/visualizer.py` | 3개 차트 함수에 `@uses_skill` 또는 `trace.record` (Task 2) |
| `src/pipeline/analyzer.py` | 잔여 8개 함수에 `@uses_skill` (Task 3) |
| `src/components/kpi_cards.py` | advanced-metrics / currency-rules / tax-fee-impact / income-analysis 뱃지 추가 (Task 4) |
| `src/components/insight_cards.py` | safety-disclaimer 뱃지 추가 (Task 4) |
| `pages/5_📄_리포트.py` | report-flow / section-specs / export-rules / error-handling `trace.record` (Task 5) |
| `tests/smoke_e2e.py` 또는 `tests/test_e2e_smoke.py` | 패널 카운트 ≥ 20 검증 (Task 6) |
| `investment-dashboard-hackathon/README.md` | M9.2 Skills 가시화 섹션 (Task 6) |

---

## Pre-flight Checks

작업 시작 전 1회 확인:

- [ ] **현 main 동기화**
  ```powershell
  git fetch origin
  git log origin/main --oneline -5
  ```
- [ ] **테스트 베이스라인**
  ```powershell
  pytest investment-dashboard-hackathon/tests -q
  ```
  Expected: 75 passed, 2 skipped (#35 시점)
- [ ] **GitHub CLI 인증**
  ```powershell
  gh auth status
  ```

---

## Task 0: Spec-2 Plan 문서 작성 (본 PR)

**Files:** Create `docs/superpowers/plans/2026-05-11-spec-2-skills-traceability.md`

- [x] Step 0.1: 브랜치 `feature/hackathon/m9.2-spec2-plan` 생성
- [x] Step 0.2: 본 plan 문서 작성
- [ ] Step 0.3: commit + push + PR `docs(spec2): 잔여 작업 plan 문서` + Auto Merge

---

## Task 1: parser.py @uses_skill 적용

**Files:** Modify `src/pipeline/parser.py`

**적용 매핑 (design §5.2):**

| 함수 | skill_paths |
|------|-------------|
| `parse_uploaded()` (또는 동등 엔트리) | `parsing/file-detection`, `parsing/column-mapping`, `parsing/normalization` |
| `detect_broker_preset()` (또는 ParseResult.preset_id 결정 지점) | `parsing/broker-presets` |
| `check_integrity()` (또는 무결성 검증 지점) | `parsing/data-integrity-check` |

**Steps:**

- [ ] Step 1.1: 브랜치 `feature/hackathon/m9.2-parser-trace` 생성
- [ ] Step 1.2: parser.py 상단 `from src.pipeline.skills_trace import uses_skill` import
- [ ] Step 1.3: 매핑된 5개 함수에 데코레이터 부착. 함수가 메서드/내부 함수면 모듈 레벨 트레이서 1회 호출로 대체 (record(path, ctx))
- [ ] Step 1.4: `pytest investment-dashboard-hackathon/tests -q` 통과 확인
- [ ] Step 1.5: commit `feat(spec2): parser.py @uses_skill 5종` + push + PR + Auto Merge

**Verify:** 분석 1회 후 snapshot 에 `parsing/*` 5종 모두 등장.

---

## Task 2: visualizer.py @uses_skill 적용

**Files:** Modify `src/pipeline/visualizer.py`

**적용 매핑:**

| 차트 함수 | skill_paths |
|----------|-------------|
| 도넛/섹터 차트 | `viz/chart-selection`, `viz/chart-style` |
| 타임라인/누적수익 차트 | `viz/chart-selection`, `viz/layout` |
| 히트맵·기타 | `viz/chart-style` |

**Steps:**

- [ ] Step 2.1: 브랜치 `feature/hackathon/m9.2-visualizer-trace` 생성
- [ ] Step 2.2: visualizer 모듈의 차트 함수 식별 (`render_donut`, `render_timeline`, `render_heatmap` 등 실제 이름 확인)
- [ ] Step 2.3: 각 함수에 `@uses_skill(...)` 또는 함수 진입부 `trace.record(...)`
- [ ] Step 2.4: pytest 통과 + Streamlit 수동 1회 시동 (선택)
- [ ] Step 2.5: commit `feat(spec2): visualizer @uses_skill 3종` + push + PR + Auto Merge

**Verify:** 분석 1회 후 snapshot 에 `viz/*` 3종 등장.

---

## Task 3: analyzer.py 잔여 함수 @uses_skill 적용

**Files:** Modify `src/pipeline/analyzer.py`

**적용 매핑 (이미 적용된 basic/portfolio 외):**

| 함수 | skill_paths |
|------|-------------|
| `calculate_advanced_metrics()` | `analysis/advanced-metrics`, `analysis/correlation-diversification` |
| `calculate_tax_fee()` | `analysis/tax-fee-impact`, `analysis/currency-rules` |
| `calculate_income()` | `analysis/income-analysis` |
| `calculate_turnover()` | `analysis/turnover-holding` |
| `calculate_benchmark()` 또는 벤치마크 결정 지점 | `analysis/benchmarks`, `analysis/benchmark-selection` |
| 환율 적용 지점 | `analysis/currency-rules` (이미 tax-fee 에 포함 가능) |

**Steps:**

- [ ] Step 3.1: 브랜치 `feature/hackathon/m9.2-analyzer-trace`
- [ ] Step 3.2: 실제 analyzer.py 의 함수 시그니처 확인 후 매핑 조정
- [ ] Step 3.3: `@uses_skill(...)` 부착. 함수 미존재 항목은 가장 가까운 캐스케이드 진입부에 `trace.record()`
- [ ] Step 3.4: pytest 통과
- [ ] Step 3.5: commit `feat(spec2): analyzer.py 잔여 8종 @uses_skill` + push + PR + Auto Merge

**Verify:** snapshot 에 `analysis/*` 10개(이미 등록된 2 포함) 등장.

---

## Task 4: KPI/Insight 카드 뱃지 확장

**Files:** Modify `src/components/kpi_cards.py`, `src/components/insight_cards.py`

**적용:**

- 샤프 비율 KPI 카드: `skill_badge(["analysis/advanced-metrics"])`
- 환율 영향 KPI 카드 (조건부): `skill_badge(["analysis/currency-rules"])`
- 세금·수수료 KPI 카드: `skill_badge(["analysis/tax-fee-impact"])`
- 배당 수익 KPI 카드: `skill_badge(["analysis/income-analysis"])`
- 면책 인사이트 카드: `skill_badge(["insight/safety-disclaimer"], prefix="⚠️")`

**Steps:**

- [ ] Step 4.1: 브랜치 `feature/hackathon/m9.2-kpi-badges`
- [ ] Step 4.2: 각 KPI st.metric 직후 skill_badge 호출 삽입
- [ ] Step 4.3: pytest + 수동 시동
- [ ] Step 4.4: commit `feat(spec2): KPI/Insight 카드 뱃지 확장` + push + PR + Auto Merge

---

## Task 5: 리포트 페이지에 report domain trace.record

**Files:** Modify `pages/5_📄_리포트.py`

**적용 매핑:**

| 트리거 | skill_paths |
|--------|-------------|
| 리포트 페이지 진입 (렌더 직전) | `report/report-flow` |
| 섹션 빌더 (KPI·인사이트·테이블) | `report/section-specs` |
| 마크다운 다운로드 클릭 (build 직전) | `report/export-rules` |
| 빈 데이터/오류 시 안내 메시지 | `report/error-handling` |

**Steps:**

- [ ] Step 5.1: 브랜치 `feature/hackathon/m9.2-report-trace`
- [ ] Step 5.2: 페이지 상단에서 `trace.record("report/report-flow", "리포트 페이지 진입")`
- [ ] Step 5.3: build/section 함수마다 trace.record
- [ ] Step 5.4: download_button 클릭 분기에서 trace.record (export-rules)
- [ ] Step 5.5: error 분기에서 trace.record (error-handling)
- [ ] Step 5.6: pytest + 수동 시동
- [ ] Step 5.7: commit `feat(spec2): 리포트 페이지 report domain trace` + push + PR + Auto Merge

---

## Task 6: README M9.2 + smoke E2E 확장

**Files:** Modify `investment-dashboard-hackathon/README.md`, smoke E2E 테스트 파일

**Steps:**

- [ ] Step 6.1: 브랜치 `feature/hackathon/m9.2-readme-e2e`
- [ ] Step 6.2: README 에 "M9.2 — Skills 활용 가시화" 섹션 추가
  - 25개 skill 자동 추적 구조 설명
  - 사이드바 패널·뱃지·MD 리포트 섹션 스크린샷 자리
  - 평가 매핑 (바이브코딩 15 + Skills.md 25)
- [ ] Step 6.3: smoke E2E 또는 `tests/test_skills_trace_coverage.py` 신규
  - 샘플 데이터 → 분석 1회 후 `snapshot()` 호출
  - assertion: `len([v for v in snap.values() if v > 0]) >= 20`
  - 도메인별: parsing ≥ 5, analysis ≥ 10, viz ≥ 3, insight ≥ 3, report ≥ 1 (report 는 페이지 진입 전이라 0 가능 — 페이지 fixture 별도 처리)
- [ ] Step 6.4: pytest 전체 통과
- [ ] Step 6.5: commit `docs+test(spec2): README M9.2 + skills 커버리지 E2E` + push + PR + Auto Merge

---

## 완료 기준

- [ ] 사이드바 패널 "사용된 Skills (N/25)" 에서 N ≥ 20
- [ ] 도메인별 progress bar 가 4개 도메인에서 ≥ 80% (report 도메인은 리포트 진입 시점 의존)
- [ ] KPI 카드 5개 이상에 skill_badge 노출
- [ ] MD export 파일 내 `## 📐 본 분석에 사용된 Skills` 섹션 25개 항목 전수 표시 (used + 미사용)
- [ ] pytest 통과, smoke E2E 통과
- [ ] README M9.2 섹션 머지 완료

---

## Risk / Rollback

- **위험:** parser 내부 함수가 모듈 레벨이 아닌 클래스 메서드일 경우 `@uses_skill` 데코레이터의 `inspect.getfile` 이 실패할 수 있음 → 이미 `skills_trace.py` 가 fallback `f"{module}.{qualname}"` 처리하므로 안전.
- **위험:** visualizer 가 Plotly figure builder 만 반환하고 실제 호출이 다른 곳일 수 있음 → 실제 호출되는 진입 함수 위주 적용. 차트별 builder 가 명확하지 않으면 `chart_selection` 만이라도 record.
- **롤백:** task 별 PR 이므로 문제 시 해당 PR revert. trace 누락은 점수만 영향, 기능 중단 위험 없음 (예외 silently swallow).
