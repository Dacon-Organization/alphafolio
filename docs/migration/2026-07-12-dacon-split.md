# AlphaFolio 모노레포 분리 증적

- 원본: `Dacon-Organization/Dacon`
- 원본 기준 main: `958174478f10dfca58ee5a740b81066007e02def`
- 원본 경로: `investment-dashboard-hackathon/`
- 대상: `Dacon-Organization/alphafolio`

`git filter-repo --path investment-dashboard-hackathon/ --path-rename investment-dashboard-hackathon/:`
으로 별도 mirror에서 이관했습니다. 사용자 변경이 있는 원본 worktree는 수정하지
않았습니다.

| 항목 | 결과 |
| --- | --- |
| 원본 subtree tree SHA | `c97929052394300081e52c6748bfb59f83afb7b0` |
| 필터된 main root tree SHA | `c97929052394300081e52c6748bfb59f83afb7b0` |
| tree 일치 | PASS |
| 원본/필터 main 커밋 | 74 / 82 |
| 추적 파일 | 255 |
| LFS 객체 | 0 |
| 50MiB 이상 추적 파일 | 0 |
| 역사적 AlphaFolio 작업 브랜치 | 37개 |

필터 커밋 수가 main 경로 관련 커밋 수보다 많은 것은, 경로가 포함된 병합 조상과
독립적인 역사적 작업 ref를 보존했기 때문입니다. 새 개발의 기준은 `main`이며,
과거 PR 객체는 umbrella 저장소에 보존됩니다.

초기 운영 PR에서 공통 Python·문서·PR 정책·dependency review workflow와 MIT,
데이터 출처, CODEOWNERS, Dependabot을 적용했습니다. CI run `29182400423`의 필수
gate 3개가 통과했고, Python CodeQL default setup과 승인 0명의 solo active Ruleset을
활성화했습니다. 레거시 설계 문서의 상대 링크 정비와 Streamlit 배포 연결은 별도
작업으로 추적합니다.
