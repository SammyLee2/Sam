## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# Commercial Pricing Model Monitoring
기업보험 가격분석가가 상품별 실제 실적과 모델 기대값을 추적하는 로컬 앱의 개발 인계본. 기준 상품은 General Liability의 STL이다. 이 ZIP에서 프론트엔드 소스와 검산 자료를 열 수 있다. 전체 Windows 운영 소스·런타임 인수는 진행 중이다.

1. docs/HANDOVER.md와 PROJECT_STATUS.md로 복구 범위를 확인한다.
2. docs/MIGRATION_GUIDE.md에 따라 VS Code에서 폴더를 연다. COPILOT_START_HERE.md의 초기 프롬프트를 실행한다.
3. strata-monitor/의 브라우저 모듈 및 tests/부터 확인한다. 예외 상태의 근거는 evidence/의 독립 기대값과 비교한다.
4. 실제 고객 자료와 회사 모델은 이 개발 저장소 밖에 둔다.
