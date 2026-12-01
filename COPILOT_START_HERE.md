## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# Copilot 초기 인수 프롬프트

프로젝트 루트를 회사 VS Code로 열고 회사 계정의 Copilot에서 Project Manager를 선택한 뒤 아래 블록을 붙여 넣으세요.

```text
Commercial Pricing Model Monitoring PM으로 현 상태를 인수하세요. 기존 코드를 보존하고 초기 진단이 끝날 때까지 대규모 변경과 재구현을 보류하세요.

1. 현재 경로·브랜치·커밋·Git 상태, 전체 구조, source/test/build/release 구분을 확인하세요. 마이그레이션 ZIP과 실행 ZIP의 해시를 별도로 기록하세요.
2. README·AGENTS·PROJECT_STATUS·ROADMAP 및 docs의 방법론, 계약, 인수 기록, Windows와 보안 지침을 읽고 프로젝트 관련 .github 설정을 확인하세요.
3. 실제 소스·출력·테스트와 문서를 대조하세요. Start_Monitor.cmd → SAS 월별 입력 → R 직접 예측 → 월별 결과·Current/History → 브라우저 경로를 파일과 필드로 추적하세요. 없는 파일은 복구 대상으로 분류하세요.
4. 승인된 합성 샘플을 사용해 기존 테스트를 실행하세요. 각 명령·환경·종료 코드·근거 경로를 적고 과거 팀 보고와 이번 결과를 구분하세요. 회사 데이터·기밀 모델을 Copilot 컨텍스트나 Git에 포함하지 마세요.
5. Windows x64 일반 사용자로 공백 경로에 배포본을 풀고 오프라인 Start_Monitor.cmd와 Verify_Monthly.cmd, 내장 R·DLL·브라우저, 새 SAS만 추가한 두 번째 월과 중복 없는 재실행을 확인하세요. 시설·파일이 없으면 미수행으로 남기세요.
6. 모델별 월 불일치와 latestCommon, 각 지표별 예외 11개, 저장 점수 해시, History 동결, 월별·분기 검산을 동일 배포 해시로 대조하세요.
7. PM이 DATA·Frontend·Actuarial·QA Release의 담당 범위와 완료 기준을 배정하세요. 실제 사용할 수 있는 하위 에이전트만 호출하고 비활성화됐으면 역할을 순차 수행하세요.
8. 이슈·미완성 기능·의존성과 비용 기준을 확인하고 우선순위순 인수 보고를 한국어로 작성하세요. 이번에 확인한 구현, 과거 보고, 불일치, 미수행, 다음 담당자를 구분하세요. 원격 전송·회사 반입은 별도 승인 범위에서만 수행하세요.
```
