# AlphaFolio 디자인 시스템 (DESIGN.md)

> **목표**: 한국 투자자가 친숙한 시각 언어 + 글로벌 대시보드(Stripe/Linear/TradingView) 수준의 다크 모드 완성도.
> **버전**: 1.0 (2026-05-10) — `/design-review` 결과 반영, Sprint 0~3 적용.

---

## 1. 핵심 원칙

1. **한국 사용자 관습 우선** — 상승=빨강, 하락=파랑, 통화는 "만/억" 단위 분리.
2. **데이터가 주인공** — 장식(그라데이션, 컬러 left-border, 이모지)을 줄이고 숫자가 말하게 한다.
3. **표면 3단계로 위계 표현** — border 의존도를 낮추고 `bg-base / bg-elevated / bg-overlay` 세 단계 명도차로 카드/모달/호버 구분.
4. **AI 슬롭 패턴 회피** — 3-column 피처 그리드, 컬러 left-border 카드, 다크 그라데이션 히어로 등 SaaS 템플릿 패턴 금지.

---

## 2. 색상 토큰

### 2.1 표면 (Surface) — 다크 모드 3단계
| 토큰 | HEX | 용도 |
|------|-----|------|
| `surface_base` | `#0E1117` | 페이지 배경 (Streamlit 기본 유지) |
| `surface_elevated` | `#161B22` | 카드, KPI 컨테이너 (한 단계 밝음) |
| `surface_overlay` | `#1F2630` | 호버 상태, 모달, 강조 카드 |
| `surface_inset` | `#0A0D12` | 입력창, 코드 블록 (반대로 어두움) |

### 2.2 텍스트
| 토큰 | HEX | 용도 |
|------|-----|------|
| `text_primary` | `#F1F5F9` | 본문, 헤딩 |
| `text_secondary` | `#94A3B8` | 캡션, 라벨 |
| `text_tertiary` | `#64748B` | placeholder, disabled |

### 2.3 시맨틱 (한국 관습)
| 토큰 | HEX | 용도 |
|------|-----|------|
| `up` (상승/수익) | `#F04452` | 한국 증권 관습: **빨강** |
| `up_bg` | `rgba(240,68,82,0.10)` | 상승 배지 배경 |
| `down` (하락/손실) | `#3B82F6` | 한국 증권 관습: **파랑** |
| `down_bg` | `rgba(59,130,246,0.10)` | 하락 배지 배경 |
| `neutral` | `#94A3B8` | 변동 없음 |

> **주의**: Plotly 차트의 막대 색상도 동일 토큰 적용. `success/danger`라는 추상 이름 대신 `up/down` 사용.

### 2.4 알림 (Severity)
| 토큰 | HEX | 용도 |
|------|-----|------|
| `severity_danger` | `#EF4444` | 위험 인사이트 |
| `severity_warning` | `#F59E0B` | 주의 인사이트 |
| `severity_info` | `#3B82F6` | 정보 |
| `severity_success` | `#22C55E` | 양호 — 미국식 초록 (인사이트는 한국 관습 적용 X, 일반 UX 관습) |

### 2.5 차트 정성적 팔레트 (다크 전용)
모두 명도 65~75%, 채도 60~75% 대역으로 통일.

```python
DARK_QUALITATIVE = [
    "#60A5FA",  # blue-400
    "#34D399",  # emerald-400
    "#FBBF24",  # amber-400
    "#F87171",  # red-400
    "#A78BFA",  # violet-400
    "#22D3EE",  # cyan-400
    "#FB923C",  # orange-400
    "#F472B6",  # pink-400
]
```

### 2.6 차트 발산형 (수익률 컬러스케일)
- 음수: `#3B82F6` (한국식 파랑)
- 0: `#64748B` (중립)
- 양수: `#F04452` (한국식 빨강)

---

## 3. 타이포그래피

### 3.1 폰트 스택
- **본문/헤딩**: `'Pretendard Variable', Pretendard, -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif`
- **숫자/등폭**: `'JetBrains Mono', 'D2Coding', ui-monospace, monospace`

### 3.2 한글 줄바꿈 규칙
글로벌 CSS:
```css
body, .block-container { word-break: keep-all; line-break: strict; }
```

### 3.3 등폭 숫자
KPI 값, 테이블 숫자 컬럼에 항상:
```css
font-variant-numeric: tabular-nums;
```

### 3.4 위계
| 역할 | 크기 | 굵기 | 자간 |
|------|------|------|------|
| H1 (페이지 타이틀) | 28px | 700 | -0.02em |
| H2 (섹션 헤더) | 20px | 600 | -0.01em |
| KPI 값 | 32px | 700 | -0.02em (등폭) |
| KPI 라벨 | 12px | 500 | 0.05em (uppercase) |
| 본문 | 14px | 400 | 0 |
| 캡션 | 12px | 400 | 0 |

---

## 4. 간격 (Spacing Scale)

8px 기반 스케일: `0, 4, 8, 12, 16, 24, 32, 48, 64`

- 카드 내부 padding: 20px
- 섹션 간 여백: 32px (divider 대신)
- KPI 카드 사이: 16px

---

## 5. 컴포넌트

### 5.1 KPICard
- 라벨 (12px, secondary) → 값 (32px bold, primary, 등폭) → delta (배지)
- 값 자리에는 **숫자만** 들어감 (단어 금지)

### 5.2 InsightDot (Linear 스타일)
- Left-border **금지**
- 좌측 8x8px 컬러 dot + 카드 배경 severity_bg 8% + 우측 화살표
- `border-left: 4px solid` 패턴 금지

### 5.3 Badge (Stripe 스타일)
- KPI delta 표현
- `▲ +3.2%` 텍스트 → 컬러 필 배지로
- 상승: bg=`up_bg`, text=`up`
- 하락: bg=`down_bg`, text=`down`

### 5.4 헤더 배너 (재디자인)
- 그라데이션 **제거**
- `surface_elevated` 단색 + 좌측 4px 액센트 바
- 우측 미니 스파크라인 영역 확보 (선택)

### 5.5 빈 상태 (Empty State)
- 큰 이모지 (이모지 1개만, 시각적 무게)
- 헤딩 (왜 비었는지)
- 다음 액션 2개 (primary + secondary)

### 5.6 로딩 상태 (Loading)
- `st.status` 단계별 표시: 파일 읽기 → 정규화 → 지표 계산 → 차트 → 인사이트

---

## 6. 통화/숫자 표기 (한국식)

### 6.1 통화
- **9,177만원** ← 만 단위 (1만 ≤ x < 1억)
- **1억 2,345만원** ← 억+만 단위 (1억 ≤ x)
- **₩3,200** ← 1만 미만은 원 단위
- **소수점 이하 원 생략**
- **줄바꿈 시 단위 앞에서 끊지 않음** (`white-space: nowrap` on currency span)

### 6.2 비율
- `+3.25%` (소수 둘째 자리)
- 0에 가까운 수치(<0.01%)는 `≈0%` 또는 표기 생략

### 6.3 빈도/카운트
- `2 / 10 종목` → "2개 (10종목 중)" 보다는 비율(20%)을 강조

---

## 7. 모션 / 트랜지션

- 차트 업데이트: `duration: 250ms, ease: cubic-bezier(0.4, 0, 0.2, 1)`
- 카드 hover: `transition: transform 150ms ease-out, background 150ms ease-out`
- 페이지 전환: Streamlit 기본 (감속 X)
- `prefers-reduced-motion` 준수

---

## 8. 금지 패턴 (AI 슬롭 블랙리스트)

다음 패턴은 절대 사용하지 않습니다:

1. ❌ 컬러 left-border 카드 (`border-left: 4px solid <color>`)
2. ❌ 3-column 피처 그리드 (icon + bold + 2-line desc, 대칭 3개)
3. ❌ 다크 그라데이션 히어로 배너
4. ❌ 점선 dashed border 업로더 박스
5. ❌ 이모지를 디자인 요소로 사용 (제목 옆 이모지는 OK, 단독 장식 NG)
6. ❌ 모든 텍스트 가운데 정렬
7. ❌ 컬러 원형 아이콘(icon-in-colored-circle) — SaaS 템플릿 룩
8. ❌ 데코 블롭, 떠다니는 원, 웨이브 SVG 디바이더

---

## 9. 사용자 관습 체크리스트

- ✅ 상승/이익은 **빨강** (한국 증권사 관습)
- ✅ 하락/손실은 **파랑**
- ✅ 통화 단위 분리 ("9,177만원" vs "91,770,000")
- ✅ 한글 줄바꿈 단어 단위 (`word-break: keep-all`)
- ✅ 면책 카피 KST 기준 명시

---

## 10. 변경 이력

| 버전 | 날짜 | 내용 |
|------|------|------|
| 1.0 | 2026-05-10 | 초기 버전 — `/design-review` 결과 반영 |
