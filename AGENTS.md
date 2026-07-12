# AlphaFolio Agent 운영 규칙

이 저장소의 작업 정본은 이 파일입니다. 모든 변경은 최신 `main`에서 개인
브랜치를 만들고, 한 작업만 수행한 뒤 테스트·커밋·PR·필수 CI 순서로 진행합니다.

## Git 흐름

1. `main`을 fast-forward pull합니다.
2. `feature|fix|docs|refactor|test|chore|ci/<github-id>-<설명>` 브랜치를 만듭니다.
3. 관련 파일만 stage하고 한국어 커밋을 작성합니다.
4. PR을 만든 뒤 `CI / gate`, `PR Policy / gate`, `Dependency Review / gate`를 통과합니다.
5. Solo 모드는 승인 0명이지만 PR과 최종 diff 확인은 생략하지 않습니다.

`main` 직접 push와 강제 push는 금지합니다. 병합은 GitHub native squash merge를
기본으로 하며, 한 작업이 끝나면 `dev/dashboard/`를 기록하고 멈춥니다.

## 필수 검증

```powershell
python -m pip install --disable-pip-version-check -r requirements-ci.txt
python -m pytest -q
```

브라우저가 없는 CI에서는 Playwright E2E가 skip될 수 있으며, 별도 UI 변경 작업에서
브라우저 설치·실행 결과를 추가로 확인합니다.

## 데이터·보안

- `.env`, `.streamlit/secrets.toml`, 원시 업로드 자료와 cache는 커밋하지 않습니다.
- 저장소의 sample CSV, 테스트 fixture, ticker master와 공개 API cache는 재현용 예시입니다.
- 직접 작성한 코드·문서는 MIT, 제3자 API 응답·시장 데이터·브랜드 자산은 원 조건을 따릅니다.
- 외부 GitHub Action과 중앙 reusable workflow는 전체 commit SHA로 고정합니다.
- CI는 기본 `contents: read` 권한만 사용하고 secret을 전달하지 않습니다.

## 문서

대화·문서·주석·커밋·PR은 한국어로 작성합니다. 외부 링크와 대규모 레거시 설계
문서의 경로 정리는 별도 문서 정비 작업으로 추적합니다.
