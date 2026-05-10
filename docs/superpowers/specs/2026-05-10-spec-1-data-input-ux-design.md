---
name: Spec-1 데이터 입력 UX 통합
description: 샘플 3종 정상화 + 업로드 가이드 + 종목 직접 입력 + broker preset 자동 인식
status: approved
created: 2026-05-10
target_completion: 2026-05-12 (D-1)
evaluation_impact: 범용성 25점 + 실용성·창의성 10점 (총 35점 노출)
---

# Spec-1 — 데이터 입력 UX 통합

## 1. 배경 / 문제

현재(M8 시점) AlphaFolio 대시보드는 분석·시각화 파이프라인이 동작하지만 **입력 단계에서 4가지 결정적 갭**이 존재한다:

1. **샘플 3종 중 1종만 작동** — `src/components/sidebar.py:42-46`의 `SAMPLE_OPTIONS`에는 `sample_full.csv`·`sample_kr_basic.csv`·`sample_trades.csv` 세 옵션이 등록돼 있으나, `data/`에는 `sample_full.csv` 하나만 존재한다. `scripts/generate_samples.py:178`은 `kr_basic`·`trades`를 *"M3에서 구현 예정"* stub으로 남겨둔 상태.
2. **업로드 시 입력 스키마 안내 부재** — 화면 어디에도 필수/선택 컬럼, 인코딩, 예시 데이터가 표시되지 않는다. 평가자가 자체 데이터를 시도하면 "왜 안 되는지"를 알 수 없다.
3. **종목 직접 입력 기능 부재** — 사이드바는 파일 업로더 + 샘플 셀렉터뿐. 평가자가 자기 포트폴리오를 빠르게 만들어보는 경로가 없다.
4. **broker preset 활용 미가시** — `skills/parsing/broker-presets.md`가 존재하나 런타임에 인식 결과가 표시되지 않아 평가자에게 "키움/미래 등 5사 양식 자동 인식" 기능이 보이지 않는다.

대회 평가 기준상 이 4가지는 **범용성 25점 + 실용성·창의성 10점**, 총 **35점 노출 영역**과 정확히 일치한다. 또한 *"심사는 기본적으로 배포 URL 기준, 확인이 어려운 기능은 심사에서 제외"* 룰에 의해 깨진 샘플 옵션은 1차 투표·2차 심사 양쪽에서 즉각 감점 요인.

## 2. 목표 / 비목표

### 목표
- 평가자가 **어떤 시연 시나리오를 선택해도 100% 동작**하는 입력 표면 제공
- 4가지 입력 채널을 단일한 사이드바 UX로 통합 (파일 업로드 / 샘플 / 직접 입력 / preset 자동 인식 안내)
- 입력 데이터의 표준 스키마를 화면에서 **한 번에 학습 가능**하게 노출
- 외부 API 호출은 키 불필요한 것만 (pykrx/yfinance), DART는 빌드타임으로만 이동

### 비목표
- 종목 상세 화면 강화 (Spec-3에서 다룸)
- Skills 활용 가시화 (Spec-2에서 다룸)
- 모바일 전용 UX 최적화 (대회 PC 시연 가정)
- 다국어 지원 (한국어 우선)

## 3. 사용자 시나리오 (3가지 입력 경로)

### S1. 가장 빠른 데모 — 샘플 데이터
1. 사이드바에서 샘플 셀렉터 → 3종 중 선택 → "샘플 불러오기"
2. 1초 내 분석 완료 → 홈 KPI/차트 즉시 렌더
3. **변경**: `sample_kr_basic.csv`·`sample_trades.csv`도 빌드돼 있어 어떤 옵션을 골라도 동작

### S2. 평가자 자체 데이터 시연 — 파일 업로드
1. 사이드바 "📂 업로드" 위 ⓘ 클릭 → 가이드 패널 펼침
2. 필수 컬럼·예시·5사 preset 매칭 표 확인
3. 자기 CSV 드래그앤드롭 → 헤더 자동 매칭 → "키움증권 양식 인식 ✓" 토스트 → 분석 진입

### S3. 즉석 포트폴리오 만들기 — 종목 직접 입력
1. 사이드바 "✏️ 직접 입력" 토글 또는 별도 모드
2. "+ 종목 추가" → 검색창에 "삼성" 입력 → 자동완성 드롭다운에서 선택
3. 수량·매수가 입력 → 현재가 자동 조회 (pykrx/yfinance) → 행 추가
4. 5~10개 누적 후 "분석 시작" 버튼 → 기존 파이프라인 진입

## 4. 시스템 아키텍처

### 4.1 빌드타임 산출물

```
scripts/build_ticker_master.py  (신규, Sprint 0)
  ├─ pykrx                KOSPI+KOSDAQ 전 종목 [code, name, market, sector]
  ├─ OpenDartReader      시총·PER·PBR·결산월·업종코드 보강
  ├─ yfinance             US ETF/주요주 [ticker, name, sector] 화이트리스트
  └─ 산출: data/ticker_master.sqlite (~30MB, git commit)
           data/ticker_master_meta.json  (빌드 시점, 버전, 통계)

scripts/build_broker_presets.py  (신규, Sprint 0)
  ├─ 키움/미래/삼성/NH/한국투자 5사 가이드 페이지 또는 정적 노트
  └─ 산출: data/broker_presets.yaml  (확장 — 기존 .md를 보강)
```

### 4.2 런타임 컴포넌트 추가

```
src/components/
  ├─ sidebar.py              (보강) 입력 모드 셀렉터 (업로드 / 샘플 / 직접 입력)
  ├─ upload_guide.py         (신규) 가이드 패널: 컬럼 표 + 예시 + 드라이런 검증
  ├─ manual_entry.py         (신규) 종목 직접 입력 폼: 자동완성 + 가격 조회
  └─ preset_indicator.py     (신규) broker preset 인식 결과 토스트·카드

src/pipeline/
  ├─ parser.py               (보강) preset 자동 매칭 결과를 metadata로 반환
  └─ ticker_master.py        (신규) ticker_master.sqlite 조회 인터페이스
                              - search(query, limit) → 자동완성
                              - get_by_ticker(ticker) → 메타 (시총·PER·섹터)
                              - get_current_price(ticker) → pykrx/yfinance 호출 + 캐시

src/utils/
  └─ price_provider.py       (신규) 통합 가격 조회 어댑터
                              - KR: pykrx.stock.get_market_ohlcv (or 최신가 단일 함수)
                              - US: yfinance.Ticker.fast_info
                              - @st.cache_data(ttl=300)
                              - 실패 시: 마지막 빌드타임 종가로 폴백
```

## 5. 컴포넌트 상세 명세

### 5.1 샘플 빌더 보강 (`scripts/generate_samples.py`)

**현재 stub**:
```python
if args.variant in ("kr_basic", "trades") and args.variant != "all":
    print(f"⚠️  '{args.variant}' 는 M3에서 구현 예정")
```

**구현 방향**:

| 산출 파일 | 시연 의도 | 컬럼 | 종목 수 |
|----------|----------|------|---------|
| `sample_full.csv` (기존) | 한국+미국 풀 포트폴리오 (full mode) | ticker, name, market, sector, currency, quantity, avg_price, current_price | 10 |
| `sample_kr_basic.csv` (신규) | 한국만, 최소 컬럼 (minimal mode 시연) | ticker, name, quantity, avg_price | 5 |
| `sample_trades.csv` (신규) | 매매 내역 중심 (trade history mode 시연) | trade_date, ticker, name, side(buy/sell), quantity, price, fee | 30~40 행 |

각 샘플은 `analyzer.detect_analysis_mode()`가 다른 모드를 반환하도록 의도적으로 설계 → 사이드바 "데이터 현황"에 다른 모드 뱃지 표시되어 **모드 자동 감지 기능을 평가자에게 시연**.

### 5.2 업로드 가이드 패널 (`src/components/upload_guide.py`)

**위치**: 사이드바 file_uploader 위 expander `📋 어떤 데이터를 올릴 수 있나요?`

**섹션**:
1. **필수/선택 컬럼 표**
   ```
   필수: ticker, quantity, avg_price
   선택: name, market, sector, currency, current_price, trade_date, side, price, fee
   인코딩: UTF-8 / EUC-KR (자동 감지, chardet)
   포맷: CSV / XLSX / TSV / TXT
   ```
2. **예시 행 3개** (코드 블록)
3. **5사 preset 매칭 표** — 각 증권사가 주로 사용하는 헤더와 우리 표준 매핑
4. **"내 파일 검증해보기" 드라이런 버튼** — 파일 업로드 후 분석 진입 전에 컬럼 매칭 결과만 토스트로 표시

**구현**: `parsing/column-mapping.md`의 동의어 사전을 동적으로 로드해 표 렌더 (Skills 활용 — Spec-2와 자연스러운 연계).

### 5.3 종목 직접 입력 폼 (`src/components/manual_entry.py`)

**진입**: 사이드바 라디오 `[📂 업로드] [🎯 샘플] [✏️ 직접 입력]`에서 "직접 입력" 선택

**UX 흐름**:
```
┌─────────────────────────────────────┐
│ ✏️ 직접 입력 (0/10 종목)            │
│ ┌─────────────────────────────────┐ │
│ │ 검색: 삼성_                     │ │
│ │ ─ 삼성전자 (005930) KOSPI       │ │
│ │ ─ 삼성SDI (006400) KOSPI        │ │
│ │ ─ 삼성바이오로직스 (207940)      │ │
│ └─────────────────────────────────┘ │
│ 수량: [   26]  매수가: [104,500]    │
│ 현재가: 자동 ⓘ  ☐ 수동 입력         │
│ [+ 추가]                            │
│ ─────────────────────────────────── │
│ 추가된 종목 (3건)                   │
│  • 삼성전자 26주 @104,500 → 자동가  │
│  • SK하이닉스 100주 @175,000 ✏️    │
│  • SPY 42주 @216.86 → 자동가        │
│ [분석 시작]  [전체 지우기]           │
└─────────────────────────────────────┘
```

**가격 조회 정책**:
- "자동" 모드(기본): `price_provider.get_current_price(ticker, market)` 호출
- 호출 실패 (네트워크/Rate limit/Ticker 미존재) → 자동으로 "수동 입력" 모드 전환 + 토스트 안내
- 응답 시간 1~3초 예상 → spinner 표시 ("📡 시세 조회 중…")
- 캐시 hit 시 < 100ms

**최종 산출**:
```python
df = pd.DataFrame([
    {"ticker": "005930", "name": "삼성전자", "market": "KR", "sector": "반도체",
     "currency": "KRW", "quantity": 26, "avg_price": 104500, "current_price": <조회값>},
    ...
])
# 기존 parse_uploaded() 가 받는 표준 스키마와 동일 → 파이프라인 진입
```

### 5.4 broker preset 자동 인식 (`src/pipeline/parser.py` 보강)

**현재**: `parse_uploaded()`가 컬럼 매핑은 수행하나 어느 preset이 매칭됐는지 메타데이터를 반환하지 않음.

**변경**:
```python
@dataclass
class ParseResult:
    df: pd.DataFrame
    matched_preset: Optional[str]  # "kiwoom" | "miraeasset" | ...
    matched_columns: dict[str, str]  # {"종목코드": "ticker", "수량": "quantity", ...}
    warnings: list[str]
```

**preset 정의** (`data/broker_presets.yaml`):
```yaml
kiwoom:
  display_name: "키움증권"
  required_headers: ["종목번호", "종목명", "보유수량"]
  alias_map:
    "종목번호": "ticker"
    "종목명": "name"
    "보유수량": "quantity"
    "평균단가": "avg_price"
    "현재가": "current_price"
miraeasset: ...
```

**런타임 표시** (`preset_indicator.py`):
- 인식 성공: 사이드바 상단 카드 `🟢 키움증권 양식 인식 — 5/7 컬럼 매핑 완료`
- 인식 실패: `🟡 표준 양식 (preset 미일치) — 기본 매핑 적용`

### 5.5 종목 마스터 빌드 (`scripts/build_ticker_master.py`)

**Sprint 0 사전 작업**. 1회 빌드 후 산출물만 git commit, 런타임은 SQLite 읽기만.

```python
# 의사코드
def build():
    db = sqlite3.connect("data/ticker_master.sqlite")
    db.execute("CREATE TABLE tickers (ticker TEXT PRIMARY KEY, name TEXT, market TEXT, sector TEXT, currency TEXT, market_cap REAL, per REAL, pbr REAL, fiscal_month INT, industry_code TEXT)")

    # 1. KRX
    for market in ["KOSPI", "KOSDAQ"]:
        for ticker in pykrx.stock.get_market_ticker_list(market=market):
            name = pykrx.stock.get_market_ticker_name(ticker)
            sector = pykrx.stock.get_market_sector_classifications(...)  # 섹터 보강
            db.execute("INSERT OR REPLACE ...", (ticker, name, "KR", sector, "KRW"))

    # 2. DART 보강 (시총/PER 등)
    dart = OpenDartReader(api_key=os.environ["DART_API_KEY"])
    for ticker in db_tickers:
        try:
            meta = dart.company(ticker)  # 또는 적절한 엔드포인트
            db.execute("UPDATE tickers SET ... WHERE ticker=?", (...))
            time.sleep(0.1)  # rate limit 보호
        except Exception:
            continue

    # 3. US 화이트리스트 (S&P 500 + 주요 ETF)
    for ticker in US_WHITELIST:
        info = yfinance.Ticker(ticker).fast_info
        db.execute(...)
```

**산출 검증**:
- `SELECT COUNT(*) FROM tickers WHERE market='KR'` ≈ 2700+
- `SELECT COUNT(*) FROM tickers WHERE market='US'` ≈ 50~100 (화이트리스트)
- `SELECT * FROM tickers WHERE ticker='005930'` → 시총·PER 채워짐

**rate limit 처리**: 분당 1000건. 전 종목 빌드 ≈ 30~60분 예상. incremental 모드 (`--since 2026-05-09`) 지원으로 재실행 시 변경분만.

## 6. 외부 의존성 / 라이선스

| 패키지 | 사용 시점 | 키 필요? | 비고 |
|--------|----------|---------|------|
| pykrx | 빌드타임 + 런타임 | ❌ | 이미 requirements.txt |
| yfinance | 빌드타임 + 런타임 | ❌ | 이미 requirements.txt |
| OpenDartReader | **빌드타임만** | ✅ (사용자만) | requirements.txt 에 추가, dev-only |
| sqlite3 | 런타임 | - | 표준 라이브러리 |

`requirements.txt` 추가:
```
OpenDartReader>=0.2.6  # 빌드타임 전용
```

`.env` (gitignore) 에 `DART_API_KEY` 보관.

## 7. 에러 처리·폴백 전략

| 시나리오 | 처리 |
|----------|------|
| pykrx 호출 실패 (네트워크) | 1회 재시도 → 실패 시 빌드타임 캐시된 `last_close` 반환 + 경고 토스트 |
| yfinance Ticker.info 빈 응답 | 정적 메타 폴백 (티커·섹터만, 가격은 0 또는 매수가 동일) |
| ticker_master.sqlite 누락 | 빌드 안내 메시지 + 직접 입력 자동완성만 비활성, 다른 채널은 정상 |
| broker preset 매칭 실패 | "표준 양식으로 처리" 토스트 → 기본 column-mapping 적용 |
| 사용자 입력 형식 오류 (음수 수량 등) | parse 단계에서 검증 → 행 단위 경고 표시, 유효 행만 진입 |

## 8. 테스트 전략

| 레벨 | 대상 | 도구 |
|------|------|------|
| 유닛 | `_generate_kr_basic`, `_generate_trades` 빌더 산출물 스키마 | pytest |
| 유닛 | `price_provider.get_current_price()` 캐시·폴백 동작 | pytest + monkeypatch (네트워크 모킹) |
| 유닛 | `parser.parse_uploaded()` preset 매칭 결과 | pytest, 5사 더미 CSV fixture |
| 통합 | 직접 입력 폼 → 분석 파이프라인 진입까지 | pytest + Streamlit testing API |
| E2E | 3가지 입력 경로 모두 홈 KPI 렌더 | playwright (smoke) |

CI: 기존 `tests/` 디렉토리 + `tests/smoke_e2e.py` 확장.

## 9. 배포·운영 고려사항

- **Streamlit Cloud 콜드스타트**: 첫 진입 시 ticker_master.sqlite 로딩 + 가격 조회 → 3~5초 가능. 진입 화면에 spinner + 단계별 status 메시지로 인지부하 완화.
- **DART 키 노출 방지**: 빌드 산출물(SQLite)에는 키가 들어가지 않음. `.env`는 gitignore 유지. Streamlit secrets 사용 시에도 빌드 결과만 의존하므로 secrets 미설정해도 런타임 OK.
- **데이터 freshness 표시**: 사이드바 하단에 `티커 마스터: 2026-05-10 18:00 빌드 (KOSPI/KOSDAQ 2,698종 + US 78종)` 캡션.

## 10. Out of scope / Future work

- 실시간 분봉 차트 (현재 일봉만)
- 종목 상세 페이지 재무·공시 탭 (Spec-3)
- Skills 활용 가시화 (Spec-2)
- 다국가(일본/유럽) 시장 확장
- 사용자 계정·포트폴리오 저장 (대회는 무인증 단발 데모)

## 11. 일정·산출물 체크리스트

**Sprint 0 (5/10 오후~저녁)**
- [ ] (i) 5사 증권사 가이드 페이지 크롤링 → `docs/research/broker-formats.md`
- [ ] (ii) DART/KRX 표준 스키마 노트 → `docs/research/dart-schema.md`
- [ ] (iii) 다른 참가작 1차 조사 (공개분만) → `docs/research/competitors.md`
- [ ] `scripts/build_ticker_master.py` 작성 + 1회 실행 → SQLite 산출
- [ ] `scripts/build_broker_presets.py` 작성 + YAML 산출
- [ ] `requirements.txt` 에 `OpenDartReader>=0.2.6` 추가

**5/11 (구현)**
- [ ] `src/components/upload_guide.py` 신규
- [ ] `src/components/manual_entry.py` 신규
- [ ] `src/components/preset_indicator.py` 신규
- [ ] `src/pipeline/ticker_master.py` 신규
- [ ] `src/utils/price_provider.py` 신규
- [ ] `src/components/sidebar.py` 보강 (입력 모드 라디오)
- [ ] `src/pipeline/parser.py` 보강 (ParseResult 메타)
- [ ] `scripts/generate_samples.py` `_generate_kr_basic`·`_generate_trades` 구현

**5/12 (QA + 배포 검증)**
- [ ] pytest + smoke_e2e 통과
- [ ] 3가지 입력 경로 수동 시연 통과
- [ ] Streamlit Cloud 배포 URL 검증 (alphafolio.streamlit.app)
- [ ] README "M9 — 데이터 입력 UX 통합" 섹션 업데이트
- [ ] 변경 PR 생성 → Auto Merge

## 12. 평가 기준 매핑

| 기능 | 직결 항목 | 효과 |
|------|----------|------|
| 샘플 3종 정상화 | 범용성 25 + 자동 생성 25 | 깨진 옵션 제거 → 1차 투표 신뢰도 |
| 업로드 가이드 패널 | 범용성 25 | 평가자가 자체 데이터로 시연 가능 |
| 종목 직접 입력 | 범용성 25 + 실용성 10 | 시연 시나리오 +1, 확장 기능 |
| broker preset 자동 인식 | 범용성 25 | 5사 양식 자동 처리 시연 |
| 모드 자동 감지 시연 | 자동 생성 25 | 다른 데이터 → 다른 분석 모드 |

**예상 점수 보강**: 3종 깨짐 제거(-5점 위험 제거) + 가이드·직접입력 신규(+8~12점 추정) ≈ **순이익 13~17점**.
