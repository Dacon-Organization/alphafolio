# 데이터와 외부 서비스 출처

## 저장소 포함 예시 데이터

- `data/sample_*.csv`, `data/test_uploads/`: 프로젝트가 직접 만든 데모·테스트 fixture
- `data/ticker_master.sqlite`, `data/ticker_master_meta.json`: 애플리케이션의 종목 검색 재현용 snapshot
- `data/disclosures/`, `data/financials/`, `data/news_us/`: 기능 테스트용 최소 cache

예시 데이터에는 개인 식별 정보나 실제 사용자 포트폴리오를 포함하지 않습니다.

## 외부 제공자

- 한국거래소(KRX): 종목·시장 정보
- 금융감독원 DART: 공시·재무 정보
- Yahoo Finance: 해외 시세·기본 정보

외부 데이터의 공개 접근 가능 여부와 재배포 권리는 별개입니다. 실제 서비스나
재배포 시에는 각 제공자의 최신 약관·API 정책을 확인해야 합니다.
