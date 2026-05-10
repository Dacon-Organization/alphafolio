# AlphaFolio 디자인 리뷰 (2026-05-10)

> 대상: `investment-dashboard-hackathon` (Streamlit 기반 AlphaFolio)
> 모드: Full · 5개 페이지 + 모바일 뷰 + 소스 + 벤치마크 8개 사이트
> 분석가: Claude (Opus 4.7) · /design-review 스킬

---

## 0. 한 줄 요약 (TL;DR)

**기능적으로는 성숙했으나, 디자인적으로는 "Streamlit 기본 + AI 슬롭 패턴"에 머물러 있습니다.**
다크 배경 + 그라데이션 헤더 + 컬러 left-border 카드 + 3-column 피처 그리드 + 어울리지 않는 파스텔 차트 팔레트 — 글로벌 투자 대시보드(Bloomberg / TradingView / Stripe / Linear)와 비교해도, 한국 사용자 친화 대시보드(토스증권 / 한국투자증권 미니)와 비교해도 모두 한 단계 아래입니다.

**가장 시급한 3가지:**
1. **런타임 에러 (StreamlitDuplicateElementId)** — 홈 첫 진입 시 `main()` 이중 호출로 사이드바가 두 번 그려지면서 즉시 깨집니다. 디자인 이전에 동작 자체가 안 됩니다.
2. **사이드바 업로드 UI가 모든 페이지에 노출되지만, 실제 처리 로직은 홈에만 있음** — `/포트폴리오`에서 샘플을 선택+버튼 클릭해도 아무 일도 일어나지 않습니다. 사용자 신뢰 즉시 상실.
3. **"AI 슬롭" 패턴 3종 세트** — 컬러 left-border 인사이트 카드 + 3-column 아이콘 피처 그리드 + 어두운 그라데이션 히어로 배너. 한 번에 봐도 "AI가 생성한 SaaS 템플릿" 인상을 줍니다.

---

## 1. First Impression (가슴이 뛰는가?)

처음 화면을 본 순간, 머릿속에 떠오른 단어:
> **"성실하지만 평범하다."**

- 사이트가 전달하는 메시지: "투자 데이터를 업로드하면 분석을 해주는 도구입니다." → 기능 설명만 있고, **브랜드의 시각적 인격이 없습니다.**
- 시선이 가장 먼저 가는 곳 3가지:
  1. 하단 가운데 거대한 **노란 폴더 이모지 📂** (의도와 무관한 시선 강탈)
  2. 그 다음 "AlphaFolio" 타이틀 (하지만 가운데 정렬된 평범한 시스템 폰트)
  3. 그 다음 3-column 피처 카드 (icon-in-circle + 굵은 제목 — **AI 슬롭 패턴 #2**의 교과서)
- 한 단어로 묘사하면: **"초안(draft)"**.

**비교 — 토스증권/Stripe/Linear 첫 인상:** 고유 폰트 + 고유 색상 토큰 + 한 개의 명확한 시각적 앵커(자산 총액). AlphaFolio는 셋 중 어느 것도 갖고 있지 않습니다.

---

## 2. Inferred Design System (실제로 렌더링된 시스템)

| 항목 | 값 | 평가 |
|------|---|------|
| **다크 배경** | `#0E1117` (Streamlit 기본) | 흔함, 차별화 0 |
| **헤더 배너** | 그라데이션 `#1a1a2e → #16213e` | 본문 배경과 명도차 4% — 위계 약함 |
| **프라이머리** | `#3B82F6` (Tailwind blue-500) | 흔한 SaaS 블루 |
| **상승/수익** | `#639922` (탁한 olive) | 탁함. 보통 `#10B981` 또는 `#22C55E` |
| **하락/손실** | `#E24B4A` | OK |
| **차트 팔레트** | `px.colors.qualitative.Set2` (파스텔 6색) | **다크 배경과 부조화** — 채도가 들쭉날쭉 |
| **카드 left-border** | 4px 컬러 보더 | **AI 슬롭 패턴 #8** |
| **폰트** | Streamlit 기본 (Source Sans Pro) | 시스템 디폴트 — 브랜드 인격 0 |
| **숫자 폰트** | 일반 sans (등폭 아님) | KPI/테이블에서 자릿수 정렬 안됨 |
| **둥근 모서리** | 일관성 부족 (6px / 12px / 16px 혼재) | 위계 정의 없음 |

> **DESIGN.md 부재** — 프로젝트에 디자인 시스템 문서가 없어서, 색상/타이포/간격 토큰이 코드 6곳에 흩어져 있습니다 (`colors.py`, `header.py`, `insight_cards.py`, `visualizer.py` 안에서 중복 정의).

---

## 3. 카테고리별 평가 (10개 영역, 100점 만점 환산)

| # | 카테고리 | 점수 | Grade | 핵심 문제 |
|---|---|---|---|---|
| 1 | 시각적 위계 & 구성 | 55 | **D** | 헤더 배너와 본문 위계 약함, KPI에서 의미 없는 작은 수치(₩2만)가 큰 폰트로 강조 |
| 2 | 타이포그래피 | 50 | **D** | Streamlit 기본 폰트, 등폭 폰트 부재로 숫자 정렬 깨짐, 한글 줄바꿈(`word-break: keep-all`) 미적용 |
| 3 | 색상 & 대비 | 60 | **C** | 차트 파스텔 팔레트가 다크 배경과 부조화, 한국 관습(상승=빨강) 미반영, success(`#639922`)가 탁함 |
| 4 | 간격 & 레이아웃 | 65 | **C** | `st.divider()` 남용으로 리듬 단조로움, 모바일 좌우 패딩 부족, 도넛-테이블 [3:2] 비율 임의적 |
| 5 | 인터랙션 상태 | 70 | **C+** | Streamlit 기본 hover/focus는 OK이지만, 빈 상태(필터 결과 0)·로딩 상태 디자인 부재 |
| 6 | 반응형 | 50 | **D** | 한글 단어 단위 줄바꿈 깨짐("투자 데이터를 업로드 / 해 주세요"), 사이드바 모바일 자동 접힘은 OK |
| 7 | 모션 | 30 | **F** | 거의 없음. Plotly 기본 차트 호버만 있음. 페이지 전환 0초 |
| 8 | 콘텐츠 & 카피 | 70 | **C+** | 면책·툴팁은 잘 갖춰짐. 단 "수익 2"처럼 KPI value 자리에 단어 사용한 case에서 어색 |
| 9 | **AI 슬롭** | 35 | **F** | 3-column 피처 그리드, 컬러 left-border 카드, 다크 그라데이션 히어로 — **3종 세트 동시 보유** |
| 10 | 성능 체감 | 65 | **C** | 샘플 로드 후 첫 렌더 약 5초, 로딩 상태 표시 없음 (`st.status` 미사용) |

### 종합 점수
- **Design Score: 55 / D+** (가중평균)
- **AI Slop Score: 35 / F** ← 가장 시급한 영역

---

## 4. 카테고리별 상세 발견사항 + 벤치마크 비교

### 4.1 시각적 위계 (Visual Hierarchy)

#### 발견 H-01 [High]: KPI 카드의 "값" 자리에 의미 없는 텍스트가 큰 폰트로 들어감
- 종목상세 페이지: `c1.metric(f"전체 {total}종목", f"수익 {prof}", delta=...)` → "수익 2"가 36px 굵은 글씨로 표시되지만, 실제 의미는 그냥 "10종목 중 2개 수익".
- 리포트 페이지: KPI에 "₩2만" (총 손익 18,354원)이 KPI value 자리에 강조됨. 9,177만원 포트폴리오 대비 0.02% 수치가 시각적으로 가장 눈에 띔.
- **벤치마크 (Personal Capital):** "이번 달 변동액 + 퍼센트" 동시 표기로 규모 차이를 즉시 인지 가능. AlphaFolio는 perc만 작은 글씨로 sub.

**권고:** `st.metric`을 헤더 자체로 사용 금지. 정보 카드(label/value/delta) 컴포넌트를 별도 정의해서 일관 적용. value는 항상 "주된 수치(통화 또는 %)" 만 들어가도록.

#### 발견 H-02 [High]: 헤더 배너와 본문 명도차 부족
- 헤더: `linear-gradient(135deg, #1a1a2e, #16213e)` → 평균 명도 약 9%
- 본문 배경: `#0E1117` → 명도 6%
- 명도차 3%로 헤더가 "강조"가 아니라 "약간 더 어두운 박스"로 보임.
- **벤치마크 (Stripe Dashboard):** 헤더는 본문보다 **밝은** 표면(`bg-800` vs `bg-900`)을 사용해 elevation 표현. AlphaFolio는 거꾸로 더 어둡게 처리.

**권고:** 헤더 = 본문보다 1단계 밝은 표면(예: `#1A1F2E`) + 좌측 5px 컬러 액센트, 또는 그라데이션 제거하고 단색 + 우측에 미니 스파크라인.

---

### 4.2 타이포그래피

#### 발견 T-01 [High]: 시스템 기본 폰트 사용 — 브랜드 인격 0
- Streamlit 기본 Source Sans Pro 그대로. AlphaFolio라는 브랜드의 시각적 정체성이 없음.
- **벤치마크 (Linear):** Inter Variable + letter-spacing -0.22px → 단순한데 "Linear답다" 인식.

**권고:** `streamlit_app.py` 상단에 `st.markdown("<style>@import url(...)</style>")` 로 Pretendard Variable 또는 Spoqa Han Sans (한글 + 영문 조화) 강제 로드. 숫자 컬럼은 등폭 변형(JetBrains Mono Variable, Geist Mono).

#### 발견 T-02 [High]: 한글 줄바꿈 깨짐
- 모바일 (390px) 화면에서 "투자 데이터를 업로드 / 해 주세요" 처럼 단어 중간에서 끊김.
- 사이드바 "🟢 표준 분석 모드"가 "표준 / 분석 / 모드" 세 줄로 깨짐.
- 원인: `word-break: keep-all` 미적용.

**권고:** 글로벌 CSS에 `body { word-break: keep-all; line-break: strict; }` 한 줄 추가.

#### 발견 T-03 [Medium]: 등폭 폰트 미사용 → 테이블 숫자 정렬 깨짐
- 종목상세 평가금액 컬럼: ₩27,811,524 / ₩2,719,843 / ₩30,726 / ₩1,041 등 자릿수 다양. 시선이 자릿수마다 좌우로 흔들림.
- **벤치마크 (Bloomberg Terminal):** 등폭 폰트로 소수점 정렬. 토스증권도 숫자에 `font-variant-numeric: tabular-nums`.

**권고:** 숫자 컬럼에 CSS `font-variant-numeric: tabular-nums` 또는 `font-family: 'JetBrains Mono', monospace` 적용.

---

### 4.3 색상 & 대비

#### 발견 C-01 [High]: 차트 팔레트가 다크 배경과 부조화
- `px.colors.qualitative.Set2` → 파스텔 청록/살구/연보라/연분홍/연두. 채도가 들쭉날쭉, 다크 배경에서 대비 부족.
- 도넛 차트 (포트폴리오 구성): NAVER(민트), SK하이닉스(살구) — 두 색의 채도 차이로 SK하이닉스가 더 강조되어 보임 (실제 비중은 비슷).
- **벤치마크 (TradingView):** 다크 배경용 정성적 팔레트는 채도 일관성이 핵심.

**권고:** 다크 모드 전용 팔레트 정의 (예시):
```python
DARK_QUALITATIVE = ["#60A5FA","#34D399","#FBBF24","#F87171","#A78BFA","#F472B6","#22D3EE","#FB923C"]
```
모두 명도 65-75% 대역으로 통일.

#### 발견 C-02 [High]: 한국 관습(상승=빨강, 하락=파랑) 미반영
- 현재 코드: `success="#639922"` (초록=수익), `danger="#E24B4A"` (빨강=손실) — 미국식.
- 한국 증권사 (토스/한국투자/미래에셋) 모두 빨강=상승, 파랑=하락.
- **벤치마크:** 토스증권은 빨강 `#F04452` (상승) / 파랑 `#3B82F6` (하락) 일관 적용.

**권고:** 코드에 `LANG_KR_COLOR_CONVENTION = True` 토글 + 다국어 지원 시 활용. 기본은 한국 관습으로 전환.

#### 발견 C-03 [Medium]: success 색상 (`#639922`)이 탁함
- 명도 35%, 채도 70%의 olive green. 다크 배경에서 "긍정"보다 "낡은" 느낌.

**권고:** `#22C55E` (Tailwind green-500) 또는 `#10B981` (emerald-500)로 교체.

---

### 4.4 간격 & 레이아웃

#### 발견 L-01 [Medium]: `st.divider()` 남용
- 모든 페이지가 섹션마다 `st.divider()`. 시각적으로 단조로움.
- **벤치마크 (Stripe):** 섹션 구분은 1) 더 큰 여백 2) 색상 다른 배경 3) 카드 컨테이너 — 셋 중 하나. divider line은 최소화.

**권고:** divider 대신 `mt-12` 정도의 여백 + 섹션 헤더의 시각적 무게로 구분.

#### 발견 L-02 [Medium]: 도넛-테이블 [3:2] 비율 임의적
- 포트폴리오 페이지 `st.columns([3, 2])` — 도넛이 너무 크고 테이블이 좁아서 종목명 일부 잘림.

**권고:** [1:1] 또는 [2:3] (테이블이 더 넓게) 시도. 또는 도넛은 좌측 320px 고정, 테이블은 잔여 영역.

#### 발견 L-03 [Medium]: 인사이트 카드 컬러 left-border (AI 슬롭 패턴 #8)
- `border-left: 4px solid {severity_color}` → SaaS 스타터 템플릿 인상.
- **벤치마크 (Linear):** 알림은 작은 컬러 dot + 텍스트, 또는 배경색 옅게.

**권고:** Left border 제거. 대신 (a) 좌측 작은 컬러 dot 8x8px + (b) 카드 배경에 `severity_bg` 8% 적용 + (c) 우측에 "→" 액션 화살표.

---

### 4.5 인터랙션 상태

#### 발견 I-01 [High]: 로딩 상태 표시 부재
- 샘플 로드 시 약 5초 동안 화면 변화 없음. 사용자는 "버튼 클릭이 먹혔나?" 의심.
- 디자인 스펙(`phase4_dashboard_design.md` §3.1 state_loading)에는 `st.status('포트폴리오 분석 중...')` 단계별 표시가 명시되어 있으나 **구현 안 됨.**

**권고:** `parse_uploaded` 호출을 `with st.status("분석 중...") as s: s.update(label="📄 파일 읽는 중"); ... ; s.update(state="complete")` 로 감싸기.

#### 발견 I-02 [Medium]: 빈 상태(empty state) 디자인 빈약
- 필터 결과 0 → `st.warning("선택한 필터 조건에 맞는 종목이 없습니다.")` + 초기화 버튼만.
- **벤치마크 (Stripe):** 빈 상태 = 일러스트 + 친근한 메시지 + 다음 액션.

**권고:** 페이지별 빈 상태 컴포넌트 정의. 일러스트 대신 큰 이모지 + "왜 비었는지" 설명 + "이렇게 해보세요" 액션 2개.

---

### 4.6 반응형

#### 발견 R-01 [Medium]: 모바일 좌우 패딩 부족
- 390px 폭에서 본문이 화면 끝에 거의 닿음.

**권고:** 모바일에서 `padding: 0 16px` 강제 (Streamlit 기본 8px → 16px).

#### 발견 R-02 [Low]: 사이드바 자동 접힘 → OK, 그러나 토글 버튼 위치가 우측 상단
- iOS Safari 노치 영역과 충돌 가능.

**권고:** `padding-top: env(safe-area-inset-top)` 적용.

---

### 4.7 모션

#### 발견 M-01 [Medium]: 거의 모든 트랜지션 부재
- 페이지 전환, 필터 변경, 차트 업데이트 모두 즉시 점프.
- **벤치마크 (Vercel Analytics):** 차트 업데이트 시 200ms 부드러운 이징.

**권고:** Plotly `transition={"duration": 250, "easing": "cubic-out"}` 적용. 카드 hover에 `transition: transform 150ms ease-out`.

---

### 4.8 콘텐츠 & 카피

#### 발견 W-01 [Low]: KPI 라벨에 단위가 두 번 표기됨
- "총 평가금액" → 값 자리 `₩9,177만` → caption 자리 ` 표준 분석 모드 · 10종목` — 단위는 깔끔.
- 그러나 "수익 종목 비율" → 값 `2/10 (20%)` 처럼 한 셀 안에 분수+퍼센트 두 표현 혼용.

**권고:** 한 KPI에는 한 표현만. value=20%, delta="2/10 종목".

#### 발견 W-02 [Low]: 면책 카피 잘 작성됨 — 그대로 유지
- 리스크/리포트 페이지 면책: 명확하고 한국어 톤 일관. **이건 잘된 부분.**

---

### 4.9 AI 슬롭 (가장 시급)

#### 발견 S-01 [High]: 3-column 피처 그리드 (AI Slop #2)
- 홈 idle: `📊 자동 시각화 / 🤖 AI 인사이트 / 🔄 범용 파서` — 이모지 + 굵은 제목 + 2줄 설명, 3개 대칭. **AI 슬롭 교과서.**
- **벤치마크 (Linear, Vercel 랜딩):** 단일 강력한 가치 제안 + 데모 영상/스크린샷. Feature grid 없음.

**권고:** 이 섹션을 통째로 제거하거나, **샘플 데이터 미리보기 영상/움짤** 1개로 대체.

#### 발견 S-02 [High]: 컬러 left-border 인사이트 카드 (AI Slop #8)
- 위 4.4 L-03과 동일.

#### 발견 S-03 [Medium]: 다크 그라데이션 히어로 배너 (AI Slop 변형)
- `linear-gradient(135deg, #1a1a2e, #16213e)` → SaaS landing page에 흔한 패턴.

**권고:** 그라데이션 제거. 단색 표면 + 좌측 액센트 바 또는 우측 미니 트렌드 차트.

#### 발견 S-04 [Medium]: 점선 테두리 업로드 박스 (AI Slop 변형)
- `border: 2px dashed #444` → 모든 SaaS 업로더가 똑같이 사용. 차별화 0.

**권고:** dashed border 대신 (a) 솔리드 1px 보더 + (b) 호버 시 액센트 색상 + (c) 드래그-앤-드롭 시 배경 transition.

---

### 4.10 성능 체감

#### 발견 P-01 [Medium]: 첫 렌더 5초 + 로딩 표시 0
- 샘플 로드 후 화면 갱신까지 약 5초 (캐시 후 1초). 그동안 백지.

**권고:** I-01 권고와 동일. 더불어 `@st.cache_data` 데코레이터를 `parse_uploaded`에 적용하면 두 번째 로드부터 0.1초 미만.

---

## 5. 🚨 디자인 외 발견 (블로커 수준)

### B-01 [BLOCKER]: 홈 첫 진입 시 `StreamlitDuplicateElementId` 런타임 에러
- 원인: `streamlit_app.py`에서 `from src.main import main; main()` 호출 + `src/main.py` 끝부분 `if __name__ == "__main__": main() else: main()` → **`main()` 두 번 호출** → `render_sidebar()` 내부의 `st.file_uploader`가 같은 자동 ID로 두 번 등록됨.
- 위치: [src/main.py:128-129](investment-dashboard-hackathon/src/main.py:128)
- **수정 1줄:** `src/main.py` 마지막 4줄 삭제 (entrypoint는 `streamlit_app.py`만 책임).

### B-02 [BLOCKER]: 페이지별 사이드바의 "샘플 불러오기" 버튼이 홈 외에서 동작 안 함
- 원인: 업로드 처리 로직이 `src/main.py`에만 있음. `pages/*.py`는 `_page_guard()`로 df 없으면 `st.stop()`만 함.
- 사용자가 `/포트폴리오` URL 직링 후 사이드바에서 샘플을 선택+로드해도 영영 데이터가 안 들어옴.
- 위치: [src/components/sidebar.py:60-64](investment-dashboard-hackathon/src/components/sidebar.py:60), [pages/1_📊_포트폴리오.py:39-44](investment-dashboard-hackathon/pages/1_📊_포트폴리오.py:39)
- **수정 방향:** (a) 페이지에서도 actions["sample_path"] 처리하거나, (b) 사이드바 업로드 UI를 홈에서만 노출하도록 변경.

### B-03 [Medium]: `_page_guard()` 후 사이드바에 업로드 UI 노출 = 모순
- 가드가 "홈에서 업로드해 주세요" 메시지를 띄우면서 동시에 사이드바에는 업로드 UI를 노출 → 사용자 혼란.
- 사이드바 코드는 `if st.session_state.get("df") is None: 업로드 UI` 분기를 가지지만, 페이지 가드 직전이라 결국 모든 페이지에서 같은 UI가 보임.

---

## 6. 🎯 빠른 수정 (Quick Wins, 각 30분 이내)

| # | 작업 | 파일 | 효과 | 예상시간 |
|---|------|------|-----|---------|
| Q1 | `src/main.py` 끝 4줄 삭제 (B-01 수정) | [src/main.py:126-129](investment-dashboard-hackathon/src/main.py:126) | **블로커 해소 — 즉시 동작** | 1분 |
| Q2 | 모든 `pages/*.py` 끝 `else: main()` 제거 | `pages/1~5_*.py` | 같은 패턴, 잠재 버그 제거 | 5분 |
| Q3 | 글로벌 CSS `word-break: keep-all` 추가 | `streamlit_app.py` 상단 | 한글 줄바꿈 정상화 | 5분 |
| Q4 | Pretendard Variable 폰트 import | `streamlit_app.py` 상단 | 브랜드 인격 +1단계 | 10분 |
| Q5 | 차트 팔레트 다크 전용으로 교체 | `src/pipeline/visualizer.py:51` 외 | 일관성 즉시 개선 | 15분 |
| Q6 | success 색상 `#639922 → #22C55E` | `src/utils/colors.py`, `visualizer.py` | 색상 톤 정상화 | 5분 |
| Q7 | 인사이트 카드 left-border 제거, dot+bg 패턴 | `src/components/insight_cards.py` | AI 슬롭 #8 제거 | 20분 |
| Q8 | 3-column 피처 그리드 제거 또는 1줄 데모 GIF로 교체 | `src/main.py:_idle_landing` | AI 슬롭 #2 제거 | 30분 |
| Q9 | `st.metric` value 자리에 단어 사용 금지, 통화/% 만 | `pages/4_📋_종목상세.py:55` | KPI 위계 정상화 | 15분 |
| Q10 | `st.status` 로딩 상태 추가 | `src/main.py` data load 블록 | 체감 성능 +50% | 20분 |

**합계: 약 2시간 — 디자인 점수 D+ → C+ 도약 가능.**

---

## 7. 🌍 벤치마크 — "이 사이트를 본받으세요"

### 7.1 한국 사용자 친화 측면 → **토스증권** (https://tossinvest.com)
- **베끼기 좋은 1가지:** 통화 표기 ("1억 2,345만 원" 단위 분리, 소수점 생략, 줄바꿈 시 단위 앞에서 끊기 — `white-space: nowrap` + 만/억 경계만 break point).
- AlphaFolio도 `format_currency`에서 `1e8` 이상은 "억"이지만, 9,177만은 "9,177만" 한 단어로 표기. 토스 식: "9,177만원".

### 7.2 다크 모드 디자인 시스템 → **Linear** (https://linear.app)
- **베끼기 좋은 1가지:** 표면 색상 3단계(`bg-900 / bg-800 / bg-700`)로 elevation 표현. Border 없이도 위계 명확.
- AlphaFolio는 모든 카드가 같은 배경에 dashed/colored border로 구분 → border 의존도 높음.

### 7.3 KPI 카드 → **Stripe Dashboard**
- **베끼기 좋은 1가지:** 델타를 텍스트 대신 **배지(badge)** 컴포넌트로 표현 (예: `▲ +3.2%`를 초록 필 배지로). 긴 테이블에서 시선 포착 속도 향상.
- AlphaFolio의 `st.metric` 델타는 단순 텍스트 + 화살표 (delta_color="off" 일 때 회색 → 정보가 거의 없음).

### 7.4 차트 디자인 → **TradingView**
- **베끼기 좋은 1가지:** 사이드 툴바는 아이콘만(텍스트 없음), 호버 시 툴팁 → 차트 가시 폭 최대화.
- AlphaFolio는 차트 옆에 큰 테이블/카드를 두어 차트가 좁아짐.

### 7.5 AI 슬롭 회피 → **Vercel Analytics 랜딩**
- **베끼기 좋은 1가지:** Feature grid 없음. 단일 hero + 1개 데모 GIF.
- AlphaFolio idle 랜딩의 3-column 피처 그리드 → 데모 GIF 1개로 교체 권장.

### 7.6 도넛 차트 처리 → **Mint / YNAB**
- **베끼기 좋은 1가지:** 슬라이스 5% 미만은 "기타"로 통합 + 도넛 중앙 홀에 호버된 항목의 금액 표시.
- AlphaFolio는 이미 `others_threshold=2.0` 적용 중 → 임계값을 5%로 올리면 라벨 겹침 즉시 해결. 중앙 홀 활용은 미구현.

---

## 8. 📋 우선순위별 실행 로드맵

### Sprint 0 — 블로커 해소 (당일, 30분)
- [ ] B-01: `src/main.py` 이중 호출 제거
- [ ] B-02: 사이드바 업로드 UI를 홈에서만 노출 (또는 페이지에서도 처리)
- [ ] B-03: 가드와 사이드바 UI 일관화

### Sprint 1 — Quick Wins (반나절, 2시간)
- [ ] Q1~Q10 (위 표 참조)

### Sprint 2 — 디자인 시스템 정착 (1일, 8시간)
- [ ] DESIGN.md 작성 (색상/타이포/간격 토큰 정의)
- [ ] `src/components/` 에 KPICard, InsightDot, EmptyState, LoadingStatus 컴포넌트 정의 (현재 매 페이지에서 인라인 markdown HTML)
- [ ] 한국 관습 색상 토글 (상승=빨강) 적용
- [ ] 차트 다크 팔레트 일관 적용
- [ ] 모션: 차트 트랜지션 250ms ease-out, 카드 hover transform

### Sprint 3 — 벤치마크 차용 (2일, 16시간)
- [ ] 헤더 배너 → Stripe식 카드 (밝은 표면 + 우측 미니 스파크라인)
- [ ] 인사이트 카드 → Linear식 dot + 배경 8%
- [ ] 도넛 차트 → Mint식 중앙 홀 인터랙션
- [ ] KPI delta → Stripe식 배지 컴포넌트
- [ ] 통화 표기 → 토스식 ("9,177만원")
- [ ] idle 랜딩 → Vercel식 단일 hero + 샘플 GIF

---

## 9. 점수 추이 (예상)

| 시점 | Design Score | AI Slop Score | 비고 |
|------|---|---|------|
| 현재 | D+ (55) | F (35) | — |
| Sprint 0 후 | D+ (55) | F (35) | 동작은 되지만 디자인 동일 |
| Sprint 1 후 | C+ (68) | D (50) | Quick wins로 슬롭 패턴 일부 제거 |
| Sprint 2 후 | B (78) | C (62) | 컴포넌트화 + 한국화 |
| Sprint 3 후 | B+ (85) | B (78) | 벤치마크 차용으로 차별화 |

---

## 10. 마지막 한 마디

**"성실한 분석 도구가 90%, 매력적인 제품이 10%."**

코드 품질은 훌륭합니다 — 분석 모드 자동 감지, 면책 처리, 빈 상태 가드, 모듈 분리 모두 단단합니다. 하지만 **사용자가 처음 5초에 "쓰고 싶다"고 느끼게 만드는 디자인 인격**이 부재합니다.

Sprint 0 + Sprint 1 (총 2.5시간) 만 투자해도 "동작은 되지만 평범" → "동작도 되고 모던하다" 단계로 점프할 수 있습니다. 해커톤 제출 전 반드시 시간을 내시기 바랍니다.

---

### 부록: 캡처 스크린샷
- [01-home-idle.png](01-home-idle.png) — 첫 진입 시 런타임 에러
- [04-home-with-error.png](04-home-with-error.png) — 정상 idle 랜딩 (3-column 슬롭)
- [05-home-overview.png](05-home-overview.png) — overview 상단 (헤더+KPI+인사이트)
- [08-portfolio-loaded.png](08-portfolio-loaded.png) — 포트폴리오 페이지 (도넛+테이블)
- [10-performance-page.png](10-performance-page.png) — 성과분석 (수평 막대)
- [11-risk-page.png](11-risk-page.png) — 리스크 (이중축 차트)
- [12-detail-page.png](12-detail-page.png) — 종목상세 (테이블 + KPI 위계 깨짐)
- [13-report-page.png](13-report-page.png) — 리포트 (다운로드 버튼 위치 문제)
- [14-mobile-home.png](14-mobile-home.png) — 모바일 (한글 줄바꿈 깨짐)

**리뷰 종료** · 분석 시간 약 30분 · 발견사항 30+ · 벤치마크 8개 사이트
