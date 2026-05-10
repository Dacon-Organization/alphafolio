---
name: Spec-2 Skills 활용 가시화
description: skills_trace 엔진 + 사이드바 패널 + 뱃지 UI + MD export 보강으로 30개 Skill 활용 흐름을 런타임에 가시화
status: approved
created: 2026-05-10
target_completion: 2026-05-13 (D-0)
evaluation_impact: 바이브코딩 15점 + Skills.md 설계 25점 (총 40점 노출, 순이익 8~12점 추정)
---

# Spec-2 — Skills 활용 가시화

## 1. 배경 / 문제

현재(M8 시점) AlphaFolio의 `src/skills_loader.py`는 `investment-dashboard-hackathon/skills/` 하위의 30개 Skill .md 파일을 부팅 시 메모리에 로드한다. 그러나 **런타임 화면 어디에도 어떤 skill이 어느 분석에 쓰였는지 표시되지 않는다**. 이로 인해 4가지 결정적 갭이 발생한다:

1. **Skill 활용 흐름 불가시** — `analysis/basic-metrics.md`가 수익률 계산에 사용되고, `analysis/portfolio-metrics.md`가 샤프지수에 사용되나, 평가자는 이를 전혀 알 수 없다. `src/pipeline/analyzer.py`는 skill을 암묵적으로 따르기만 할 뿐 어떤 규칙을 참조했는지 추적 데이터가 없다.

2. **미사용 skill 검출 불가** — 등록된 30개 중 실제 호출된 개수를 세는 로직이 없다. 평가자에게 "30개 중 몇 개가 현 시연에서 활성인가"를 수치로 보여줄 방법이 없다.

3. **분석 근거 불투명** — KPI 카드·인사이트 카드·차트 캡션에 어떤 규칙을 적용해 해당 결과를 냈는지 표시되지 않는다. 평가자가 "이 수치는 어떤 기준으로 계산됐나?"를 즉시 알 수 없다.

4. **MD export에 Skill 흔적 부재** — 마크다운 리포트에 "사용된 Skill" 섹션이 없어, 심사위원 정성 평가 자료로 쓸 수 없다.

대회 평가 기준상 이 4가지는 **바이브코딩 15점의 "문서 기반 생성 구조, 수동 구현 최소화"** 와 **Skills.md 설계 25점의 "30개 skill 설계 완성도"** 에 직접 연결된다. 또한 *"확인이 어려운 기능은 심사에서 제외"* 룰에 의해 내부 skill 활용이 화면에 보이지 않으면 실질적 감점 요인이다.

## 2. 목표 / 비목표

### 목표
- 30개 skill 각각의 **런타임 활용 흐름**을 데이터로 추적 (데코레이터 + 명시 호출 양쪽 지원)
- 사이드바 하단에 "사용된 Skills (N/30)" 패널을 **항상 노출** — 도메인별 카운트 + 파일별 hit 수
- KPI 카드·인사이트 카드·차트 캡션에 **근거 skill 뱃지** 표시 (클릭 시 .md 원문 팝업)
- MD export 마지막 섹션에 "Skills usage" 자동 첨부 → 심사위원 정성 평가 직접 자료
- 미사용 skill은 회색으로 표시 → "N개 활성, 30-N개 대기" 정량 지표 제공

### 비목표
- skill .md 파일 내용 자체를 수정하지 않음 (계측 레이어만 추가)
- 신규 skill 2개 추가는 Spec-3에서 별도 처리
- 실시간 갱신 없음 — 한 분석 사이클 완료 후 1회 snapshot 업데이트
- skill 호출 이력의 영구 저장 없음 (session_state 휘발성)
- 데이터 입력 UX 개선 (Spec-1)
- 모바일 전용 UX 최적화 (대회 PC 시연 가정)

## 3. 사용자 시나리오 (3가지 관찰 경로)

### S1. 심사위원 즉석 확인 — 사이드바 패널
1. 평가자가 샘플 데이터 불러오기 → "분석 시작" 버튼 클릭
2. 분석 완료 후 사이드바 하단 자동 갱신: `🧩 사용된 Skills (18/30) ▸`
3. expander 펼침 → 도메인별 바 차트: `parsing 4/5  analysis 8/10  viz 2/3 ...`
4. 각 파일명 열 → `analysis/basic-metrics.md (12회)` 클릭 → .md 원문 expander 표시
5. 미사용 항목은 `analysis/turnover-holding.md — (미사용)` 회색 표시 → "30개 전부 등록돼 있고 18개가 현 시연에서 활성"임을 즉시 인식

### S2. KPI 수치 근거 확인 — 뱃지 클릭
1. 홈 KPI 카드 "연환산 수익률 +23.4%" 아래 작은 뱃지 `📐 basic-metrics · portfolio-metrics`
2. 뱃지 클릭 → `analysis/basic-metrics.md` 원문 expander 팝업
3. 계산 공식과 대시보드 숫자가 일치함을 확인 → 기술 완성도 인정

### S3. 리포트 다운로드 — MD export 근거 보존
1. 5_📄_리포트.py 에서 "마크다운 다운로드" 클릭
2. 내려받은 .md 파일 맨 끝 섹션:
   ```
   ## 📐 본 분석에 사용된 Skills
   ### parsing (4/5)
   - parsing/file-detection.md — 파일 인코딩 자동 감지 (1회)
   ...
   ```
3. 심사위원이 오프라인으로 리포트 검토 시에도 skill 활용 근거 확인 가능

## 4. 시스템 아키텍처

### 4.1 계측 레이어 전체 흐름

```
┌─────────────────────────────────────────────────────────┐
│                   skills_loader.py                      │
│  부팅 시: 30개 .md 파일 → SkillMeta dict 빌드            │
│  {path, domain, display_name, description, content}     │
│  @st.cache_data (TTL=무제한, 파일 변경 없으므로)          │
└────────────────────┬────────────────────────────────────┘
                     │ 메타 조회
┌────────────────────▼────────────────────────────────────┐
│               skills_trace.py (신규)                    │
│                                                         │
│  @uses_skill("analysis/basic-metrics")  ← 데코레이터    │
│  trace.record(path, context)            ← 명시 호출     │
│                                                         │
│  session_state["skill_usages"] List[SkillUsage] 에 누적 │
└──────────┬──────────────────────────┬───────────────────┘
           │ 데코레이터               │ 명시 호출
┌──────────▼─────┐         ┌─────────▼──────────┐
│ analyzer.py    │         │ parser.py           │
│ visualizer.py  │         │ insight_engine.py   │
│ (보강)         │         │ (보강)              │
└──────────┬─────┘         └─────────┬───────────┘
           │                         │
           └────────────┬────────────┘
                        │ session_state 읽기
        ┌───────────────┼───────────────────┐
        │               │                   │
┌───────▼──────┐ ┌──────▼──────┐  ┌────────▼──────────┐
│skills_panel  │ │skills_badge │  │ MD export          │
│(사이드바)    │ │(카드·차트)  │  │ (리포트 섹션 추가) │
└──────────────┘ └─────────────┘  └───────────────────┘
```

### 4.2 핵심 데이터 구조

```python
@dataclass
class SkillMeta:
    skill_path: str        # "analysis/basic-metrics"
    domain: str            # "analysis"
    filename: str          # "basic-metrics.md"
    display_name: str      # "기본 수익률 지표"
    description: str       # 한 줄 설명 (첫 번째 ## description 태그)
    content: str           # .md 전체 내용 (모달 표시용)

@dataclass
class SkillUsage:
    skill_path: str        # "analysis/basic-metrics"
    domain: str            # "analysis"
    called_at: str         # "src/pipeline/analyzer.py:45"
    context_summary: str   # "수익률 계산 (10종목)"
    timestamp: float       # time.time()
    hit_count: int         # 누적 호출 횟수 (session 내)
```

### 4.3 session_state 키

```python
st.session_state["skill_usages"]     # List[SkillUsage] — 분석 1회분 누적
st.session_state["skill_meta_all"]   # Dict[str, SkillMeta] — 30개 전체 (캐시)
st.session_state["skills_snapshot"]  # Dict[str, int] — {skill_path: hit_count}
                                     # 최근 분석 완료 시 frozen snapshot
```

## 5. 컴포넌트 상세 명세

### 5.1 skills_trace 엔진 (`src/pipeline/skills_trace.py` 신규)

**데코레이터 방식**:
```python
import functools, time, inspect, streamlit as st

def uses_skill(*skill_paths: str, context_fn=None):
    """
    @uses_skill("analysis/basic-metrics", "analysis/portfolio-metrics")
    def calculate_returns(df): ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            caller = f"{inspect.getfile(func)}:{inspect.getsourcelines(func)[1]}"
            context = context_fn(*args, **kwargs) if context_fn else f"{func.__name__}() 호출"
            for path in skill_paths:
                _record(path, caller, context)
            return result
        return wrapper
    return decorator

def _record(skill_path: str, called_at: str, context_summary: str):
    """session_state에 누적. 중복 skill_path는 hit_count 증가."""
    if "skill_usages" not in st.session_state:
        st.session_state["skill_usages"] = []
    existing = next(
        (u for u in st.session_state["skill_usages"] if u.skill_path == skill_path),
        None
    )
    if existing:
        existing.hit_count += 1
        existing.context_summary = context_summary  # 최신으로 갱신
    else:
        domain = skill_path.split("/")[0]
        st.session_state["skill_usages"].append(SkillUsage(
            skill_path=skill_path, domain=domain,
            called_at=called_at, context_summary=context_summary,
            timestamp=time.time(), hit_count=1
        ))

def record(skill_path: str, context_summary: str = ""):
    """명시적 호출 API: trace.record('viz/chart-selection', '도넛차트 선택')"""
    caller = _get_caller_location()
    _record(skill_path, caller, context_summary)

def reset():
    """새 분석 시작 전 초기화."""
    st.session_state["skill_usages"] = []

def snapshot() -> dict[str, int]:
    """현재 session_state 기반 {skill_path: hit_count} 반환."""
    return {u.skill_path: u.hit_count for u in st.session_state.get("skill_usages", [])}
```

**명시 호출 예시 (insight_engine.py)**:
```python
from src.pipeline import skills_trace as trace

def generate_insights(df):
    trace.record("insight/pattern-rules", f"패턴 감지 ({len(df)}종목)")
    trace.record("insight/display-rules", "인사이트 카드 정렬 규칙 적용")
    ...
```

### 5.2 기존 파이프라인 파일 데코레이터 적용 (`analyzer.py`, `parser.py`, `visualizer.py`)

**적용 대상 매핑**:

| 함수 | 추가 skill |
|------|------------|
| `analyzer.calculate_basic_metrics()` | `analysis/basic-metrics` |
| `analyzer.calculate_portfolio_metrics()` | `analysis/portfolio-metrics`, `analysis/benchmarks` |
| `analyzer.calculate_advanced_metrics()` | `analysis/advanced-metrics`, `analysis/correlation-diversification` |
| `analyzer.calculate_tax_fee()` | `analysis/tax-fee-impact`, `analysis/currency-rules` |
| `analyzer.calculate_income()` | `analysis/income-analysis` |
| `analyzer.calculate_turnover()` | `analysis/turnover-holding` |
| `parser.parse_uploaded()` | `parsing/file-detection`, `parsing/column-mapping`, `parsing/normalization` |
| `parser.detect_broker_preset()` | `parsing/broker-presets` |
| `parser.check_integrity()` | `parsing/data-integrity-check` |
| `visualizer.render_donut()` | `viz/chart-selection`, `viz/chart-style` |
| `visualizer.render_timeline()` | `viz/chart-selection`, `viz/layout` |
| `insight_engine.generate_insights()` | `insight/pattern-rules`, `insight/display-rules` |
| `insight_engine.generate_safety_note()` | `insight/safety-disclaimer` |

**보강 예시 (`analyzer.py`)**:
```python
from src.pipeline.skills_trace import uses_skill

@uses_skill("analysis/basic-metrics")
def calculate_basic_metrics(df: pd.DataFrame) -> dict:
    ...

@uses_skill(
    "analysis/portfolio-metrics",
    "analysis/benchmarks",
    context_fn=lambda df, bench: f"포트폴리오 {len(df)}종목, 벤치마크 {bench}"
)
def calculate_portfolio_metrics(df: pd.DataFrame, benchmark: str) -> dict:
    ...
```

### 5.3 사이드바 Skills 패널 (`src/components/skills_panel.py` 신규)

**위치**: `src/components/sidebar.py` 하단 `render_skills_panel()` 호출 추가

**렌더 의사코드**:
```python
def render_skills_panel():
    all_meta = skills_loader.get_all()          # 30개 SkillMeta
    usages   = snapshot()                        # {skill_path: hit_count}
    active   = {k: v for k, v in usages.items() if v > 0}
    total    = len(all_meta)
    used     = len(active)

    label = f"🧩 사용된 Skills ({used}/{total})"
    with st.expander(label, expanded=False):
        # 도메인별 진행 바
        domains = ["parsing", "analysis", "viz", "insight", "report"]
        for domain in domains:
            d_total = sum(1 for m in all_meta.values() if m.domain == domain)
            d_used  = sum(1 for p in active if p.startswith(domain))
            pct = int(d_used / d_total * 100) if d_total else 0
            st.markdown(f"`{domain}` {d_used}/{d_total}")
            st.progress(pct)

        st.divider()

        # 파일별 목록 (사용 내림차순, 미사용은 하단 회색)
        for meta in sorted(all_meta.values(), key=lambda m: -usages.get(m.skill_path, 0)):
            hit = usages.get(meta.skill_path, 0)
            if hit > 0:
                label_str = f"✅ `{meta.skill_path}` — {hit}회"
                with st.expander(label_str, expanded=False):
                    st.markdown(meta.content[:600] + "…")  # .md 원문 미리보기
            else:
                st.markdown(
                    f"<span style='color:#888'>⬜ {meta.skill_path} — 미사용</span>",
                    unsafe_allow_html=True
                )
```

**ASCII 레이아웃 (사이드바)**:
```
┌──────────────────────────────────┐
│  🧩 사용된 Skills (18/30)  ▸     │
├──────────────────────────────────┤
│  parsing   ████████░░  4/5       │
│  analysis  ████████░░  8/10      │
│  viz       ██████░░░░  2/3       │
│  insight   ████████░░  2/3       │
│  report    ██░░░░░░░░  1/4 (*)  │
│  ─────────────────────────────── │
│  ✅ analysis/basic-metrics (12회)│
│    ▸ 원문 미리보기                │
│  ✅ parsing/column-mapping (3회) │
│  ⬜ analysis/turnover-holding    │
│    (회색, 미사용)                 │
└──────────────────────────────────┘
(*) report: MD export 트리거 전까지 0
```

### 5.4 근거 skill 뱃지 (`src/components/skills_badge.py` 신규)

**함수 시그니처**:
```python
def skill_badge(skill_paths: list[str], prefix: str = "📐") -> None:
    """
    KPI 카드·인사이트 카드·차트 캡션 아래 인라인 뱃지 렌더.
    클릭(expander) 시 첫 번째 skill_path의 .md 원문 표시.
    """
    for path in skill_paths:
        meta = skills_loader.get(path)
        short = path.split("/")[1]
        with st.expander(f"{prefix} {short}", expanded=False):
            st.caption(f"**{meta.display_name}** — {meta.description}")
            st.markdown(meta.content[:800] + "…")
            st.caption(f"파일: `skills/{path}.md`")
```

**KPI 카드 적용 (`src/components/kpi_cards.py` 보강)**:
```python
# 연환산 수익률 카드
st.metric("연환산 수익률", f"{annualized:.1f}%")
skill_badge(["analysis/basic-metrics", "analysis/portfolio-metrics"])

# 샤프지수 카드
st.metric("샤프지수", f"{sharpe:.2f}")
skill_badge(["analysis/advanced-metrics"])

# 환율 영향 카드 (KR+US 혼합 포트폴리오)
if has_foreign:
    st.metric("환율 영향", f"{fx_impact:+.1f}%")
    skill_badge(["analysis/currency-rules"])
```

**인사이트 카드 적용 (`src/components/insight_cards.py` 보강)**:
```python
for card in insight_cards:
    st.info(card.message)
    skill_badge(["insight/pattern-rules", "insight/display-rules"], prefix="🔍")
```

**차트 캡션 적용 (`src/pipeline/visualizer.py` 보강)**:
```python
# 도넛 차트 아래
st.caption("섹터 배분 현황")
skill_badge(["viz/chart-selection", "viz/chart-style"], prefix="🎨")
```

### 5.5 MD export 보강 (`pages/5_📄_리포트.py` 보강)

**추가 함수**:
```python
def build_skills_section() -> str:
    """skills snapshot → 마크다운 섹션 문자열 반환."""
    all_meta  = skills_loader.get_all()
    usages    = snapshot()
    domains   = ["parsing", "analysis", "viz", "insight", "report"]
    lines     = ["## 📐 본 분석에 사용된 Skills\n"]

    for domain in domains:
        metas_d = [m for m in all_meta.values() if m.domain == domain]
        used_d  = [m for m in metas_d if usages.get(m.skill_path, 0) > 0]
        lines.append(f"### {domain} ({len(used_d)}/{len(metas_d)})\n")
        for meta in sorted(metas_d, key=lambda m: -usages.get(m.skill_path, 0)):
            hit = usages.get(meta.skill_path, 0)
            if hit > 0:
                lines.append(
                    f"- `{meta.skill_path}.md` — {meta.description} ({hit}회)\n"
                )
            else:
                lines.append(
                    f"- ~~`{meta.skill_path}.md`~~ (미사용)\n"
                )
        lines.append("\n")

    total  = len(all_meta)
    used   = sum(1 for v in usages.values() if v > 0)
    lines.append(f"> 총 {total}개 Skills 중 **{used}개** 활용됨\n")
    return "".join(lines)
```

**export 흐름**:
```python
md_body = build_report_markdown()   # 기존 리포트 내용
md_body += "\n\n" + build_skills_section()
st.download_button("📥 마크다운 다운로드", md_body, file_name="alphafolio_report.md")
```

## 6. 외부 의존성 / 라이선스

| 패키지/모듈 | 사용 시점 | 추가 필요? | 비고 |
|-------------|----------|-----------|------|
| `streamlit` | 런타임 (session_state, expander, progress) | ❌ | 이미 사용 중 |
| `dataclasses` | 런타임 | ❌ | 표준 라이브러리 |
| `functools`, `inspect`, `time` | 런타임 (데코레이터) | ❌ | 표준 라이브러리 |
| `skills_loader.py` | 런타임 | ❌ | 기존 모듈 (보강만) |

신규 패키지 추가 없음. 순수 Python 표준 라이브러리 + 기존 의존성만 사용.

## 7. 에러 처리 / 폴백 전략

| 시나리오 | 처리 |
|----------|------|
| `session_state["skill_usages"]` 미초기화 | `skills_trace._record()` 에서 `setdefault([])` 자동 초기화 |
| skills_loader에 없는 path 기록 시도 | `_record()` 에서 `path not in all_meta` 체크 → 경고 로그 + 무시 (패널에 표시 안 함) |
| skills_loader .md 파일 파싱 실패 | `SkillMeta.description = "(설명 없음)"`, `content = "(파일 읽기 실패)"` 폴백 |
| 분석 미실행 상태에서 패널 렌더 | `usages = {}` → "아직 분석을 실행하지 않았습니다" 안내 문구 |
| MD export 시 snapshot 비어있음 | `build_skills_section()` → "분석 미실행 — Skills 데이터 없음" 한 줄 섹션 |
| 데코레이터 적용 함수 예외 발생 | `try/except` 로 trace 기록 실패를 삼켜도 원본 함수 결과는 반환 (`reraise=False`) |

## 8. 테스트 전략

| 레벨 | 대상 | 도구 |
|------|------|------|
| 유닛 | `skills_trace.uses_skill` 데코레이터 — 함수 1회 호출 후 session_state에 정확히 1개 누적 | pytest + st.testing |
| 유닛 | `skills_trace.record()` 동일 path 3회 호출 → hit_count=3 | pytest |
| 유닛 | 미사용 skill 검출 — 30개 meta vs snapshot 차집합 → 미사용 목록 일치 | pytest |
| 유닛 | `build_skills_section()` — snapshot 고정 입력 → 마크다운 문자열 내 경로·횟수 포함 확인 | pytest |
| 통합 | 샘플 데이터 분석 1회 → 사이드바 패널 카운트 ≥ 10 | pytest + Streamlit testing API |
| 통합 | KPI 카드 렌더 후 skill_badge expander 존재 확인 | pytest + Streamlit testing API |
| E2E | 샘플 데이터 → 분석 → MD export → 파일 내 `## 📐 본 분석에 사용된 Skills` 섹션 존재 | playwright (smoke) |
| E2E | 사이드바 패널 expander 클릭 → .md 원문 미리보기 렌더 확인 | playwright (smoke) |

CI: `tests/test_skills_trace.py` (신규), `tests/smoke_e2e.py` 확장.

**테스트 픽스처**:
```python
# tests/conftest.py 추가
@pytest.fixture
def mock_skill_meta():
    return {
        "analysis/basic-metrics": SkillMeta(
            skill_path="analysis/basic-metrics",
            domain="analysis",
            filename="basic-metrics.md",
            display_name="기본 수익률 지표",
            description="수익률·수익금 계산 규칙",
            content="# 기본 수익률 지표\n..."
        ),
        # ... 30개 전체 또는 대표 subset
    }
```

## 9. 배포·운영 고려사항

- **Streamlit Cloud 메모리**: `session_state["skill_usages"]`는 분석 1회당 최대 30개 SkillUsage 오브젝트. 용량 < 1KB, 메모리 이슈 없음.
- **콜드스타트**: `skills_loader.get_all()`은 `@st.cache_data` 적용. 30개 .md 파일 합산 ≈ 300KB → 최초 1회 로드 후 캐시 hit. 부팅 오버헤드 +100ms 이내.
- **skills_panel 렌더 비용**: expander 내부 30개 항목 렌더. Streamlit diffing으로 분석 결과 변경 시만 재렌더. 체감 지연 없음.
- **분석 재실행 시 초기화**: `trace.reset()`을 분석 파이프라인 진입 직전(`1_🏠_홈.py` 또는 `sidebar.py`의 "분석 시작" 버튼 onClick)에 호출. 이전 분석 흔적 없이 새 snapshot 생성.
- **다중 탭 세션**: Streamlit session_state는 탭별 격리. 다중 탭 환경에서도 skill 계측 데이터 충돌 없음.

## 10. Out of scope / Future work

- skill 호출 이력 영구 저장 (DB·파일) — 대회는 단발 데모, 불필요
- 신규 skill 2개 추가 (`analysis/benchmark-selection`, `analysis/correlation-diversification` 강화) — Spec-3에서 처리
- skill 간 의존 그래프 시각화 (DAG 렌더) — 대회 이후 탐색
- 사용자 정의 skill 업로드 (평가 외 기능)
- 실시간 분석 진행 중 live 갱신 (현재: 완료 후 1회 업데이트)
- API 엔드포인트 노출 (`GET /skills/usage`) — 대회는 Streamlit 단독 배포

## 11. 일정·산출물 체크리스트

**5/12 오후 — trace 엔진 + 데코레이터 적용**
- [ ] `src/pipeline/skills_trace.py` 신규 작성 (SkillUsage, uses_skill, record, reset, snapshot)
- [ ] `src/pipeline/analyzer.py` 보강 — 10개 함수에 `@uses_skill` 추가
- [ ] `src/pipeline/parser.py` 보강 — 5개 함수에 `@uses_skill` 추가
- [ ] `src/pipeline/visualizer.py` 보강 — 3개 함수에 `@uses_skill` 또는 `trace.record`
- [ ] `src/pipeline/insight_engine.py` 보강 — 3개 함수에 `trace.record`
- [ ] `tests/test_skills_trace.py` 신규 (유닛 4개)
- [ ] pytest 통과 확인

**5/12 저녁 — 패널·뱃지 UI**
- [ ] `src/components/skills_panel.py` 신규 (render_skills_panel)
- [ ] `src/components/skills_badge.py` 신규 (skill_badge)
- [ ] `src/components/sidebar.py` 보강 — 하단 `render_skills_panel()` 호출 추가
- [ ] `src/components/kpi_cards.py` 보강 — 주요 KPI 카드 아래 skill_badge 추가
- [ ] `src/components/insight_cards.py` 보강 — 인사이트 카드에 skill_badge 추가
- [ ] 통합 테스트: 분석 1회 후 패널 카운트 ≥ 10 확인

**5/13 오전 — MD export 보강 + QA + 배포 검증**
- [ ] `pages/5_📄_리포트.py` 보강 — `build_skills_section()` 추가 + download_button 연결
- [ ] E2E smoke: 샘플 데이터 → 분석 → MD export → "Skills usage" 섹션 존재
- [ ] Streamlit Cloud 배포 URL 검증 (alphafolio.streamlit.app)
- [ ] 사이드바 패널 수동 시연 통과 (패널 펼침 → .md 원문 확인)
- [ ] README "M9 — Skills 활용 가시화" 섹션 업데이트
- [ ] 변경 PR 생성 → Auto Merge (마감 21:00 KST 전)

## 12. 평가 기준 매핑

| 기능 | 직결 항목 | 효과 |
|------|----------|------|
| skills_trace 엔진 (데코레이터) | 바이브코딩 15점 "수동 구현 최소화" | skill 30개를 자동 계측 → 문서 기반 생성 구조 직접 시연 |
| 사이드바 패널 (N/30 카운트) | Skills.md 설계 25점 | 30개 중 활성 N개 정량 지표 → 설계 완성도 즉시 확인 |
| 미사용 skill 회색 표시 | Skills.md 설계 25점 | "30개 전부 있고 N개 활성" 시각적 증거 |
| 뱃지 클릭 → .md 원문 팝업 | 바이브코딩 15점 "문서 기반 생성" | skill 문서와 결과물 직결 → 바이브코딩 구조 심사 자료 |
| MD export Skills 섹션 | 바이브코딩 15점 + Skills.md 설계 25점 | 오프라인 심사위원도 skill 활용 근거 확인 |

**예상 점수 보강**:
- 바이브코딩 15점: 수동 구현 없이 데코레이터로 계측 + 문서 직결 시연 → **+5~7점** 추정
- Skills.md 설계 25점: 30개 활용도 정량 지표 + 미사용 가시화 → **+3~5점** 추정
- **합계: 약 8~12점 순이익**

**기능 단위 체크리스트 (최종 배포 전 수동 확인)**:
- [ ] 사이드바 패널 `사용된 Skills (N/30)` 숫자가 분석 후 10 이상
- [ ] expander 펼침 → 도메인별 progress bar 렌더
- [ ] ✅ 항목 클릭 → .md 원문 미리보기 600자 이상 표시
- [ ] ⬜ 미사용 항목 회색 렌더 (html unsafe 포함)
- [ ] KPI 카드 아래 `📐 basic-metrics` 뱃지 표시
- [ ] 뱃지 클릭 → description + 원문 표시
- [ ] MD 다운로드 파일 내 `## 📐 본 분석에 사용된 Skills` 섹션 존재
- [ ] 섹션 내 domain별 (used/total) 카운트 일치
- [ ] 재분석 시 패널 카운트 리셋 후 재누적 (초기화 동작)
- [ ] Streamlit Cloud 콜드스타트 5초 이내 패널 렌더
