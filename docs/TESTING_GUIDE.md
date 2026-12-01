## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 독립 검산과 회귀 시험

테스트 전에 복구된 소스 strata-monitor/와 검산 자료 evidence/STL_Monthly_R_Acceptance/의 README와 실제 실행 스크립트 인자를 확인한다. DATA 배포 ZIP 해시 0a4202ed…에 대한 과거 팀 보고와 이번에 직접 재현한 결과를 다른 행으로 남긴다. 개발 소스의 스크립트와 동봉 런타임으로 실행한 Windows 시험도 별도로 기록한다.

| 사례 | 기대 결과 |
|---|---|
| 가상 R 모델과 월별 누적 SAS 최초 실행 | YYYYMM 평가월, 제품 버전, 점수와 원점수 해시 생성 |
| 같은 입력으로 재실행, 이어 과거 누락 월 추가 | 같은 월 추가 0개. 누락 월만 보완하며 최신월은 유지 |
| 같은 policy의 연간 exposure=1이 2개월 파일에 등장 | 최신 KPI는 최신 한 파일. 월별 추이는 스냅샷별 점. 비교기간 노출은 입력 근거를 확인 |
| Current/History에 예외 11건 적용 | 각 11/11. 저장 원점수·해시 11/11. 수치 및 상태·사유 대조 |
| Frequency 202611, Severity 202610 | 행마다 사용월 표시, 결합 MODEL_MONTH_MISMATCH, 마지막 공통월 latestCommon |
| 미등록 factor 또는 control 오류 | 새 월 게시 실패. 직전 정상본·성공 시각 보존. 정상 입력으로 복구 |
| 2025 마감 후 History 이동, 2027 활성 등록 | 2025 당시 상태·해시 보존. 2027년 1월 이후만 Current |
| 분기 회귀 | 노출 1,200 PY, 학습 평균 1,000 PY. A/E 1.050×, 0.997×, 1.091× |
| 브라우저 | Overview → Liability → General Liability → STL, D2 필터, 구간 A/E·모델 PSI 사유, 차트 축·단위·범례 |

기존 독립 검산은 259/259, 최종 브라우저는 72개 지표 표시와 분기 선택 6개가 보고됐다. UI 자동 테스트 12개는 이전 빌드 로그다. 보고된 통과를 이번 실행의 성적으로 복사하지 않는다.

Windows 실행 절차는 WINDOWS_SETUP.md에 있다. 테스트 증거에는 전체 SHA-256, 소스 버전, OS, 정확한 실행 명령, 입력월, 예상값, 실제값, 성공/실패/환경 미충족과 로그를 기록한다. 진단 시 원점수 파일 → result.json의 metricResults → 브라우저 순서로 비교해 실패 위치를 찾는다. 회사 운영 기준 승인에는 별도 백테스트가 필요하다.

## 이관 ZIP에서 바로 실행할 수 있는 검사

Node 20 이상에서 다음 코드를 저장소 루트 PowerShell에 입력한다. Python 3.10 이상과 base R의 Rscript가 PATH에 있으면 독립 월별 검산도 실행할 수 있다. 출력은 임시 폴더에 저장한다.

```powershell
Push-Location strata-monitor
node --test tests/monitoring.test.mjs tests/paired.test.mjs
Pop-Location
Push-Location evidence/STL_Monthly_R_Acceptance
py -3 verify_monthly.py --out (Join-Path $env:TEMP "stl-monthly-replay")
Pop-Location
```

Rscript가 PATH에 없으면 verify_monthly.py에 `--rscript`와 설치본의 실제 경로를 전달한다. 기대값은 expected/months.csv 및 expected/basis_cases.csv, 검산 상세는 출력 폴더의 monthly_comparisons.csv에서 찾는다. 사용된 RDS는 models/에 있는 가상 GLM이다. 이 독립 검사는 Windows 앱 시작 CMD의 통합 시험을 대체하지 않는다.

정적 화면 확인은 strata-monitor에서 `py -3 -m http.server 8000 --bind 127.0.0.1 --directory dist` 실행 후 http://127.0.0.1:8000/ 을 열고 Ctrl+C로 종료한다. 이 방법은 번들 R로 모델을 재예측하지 않는다.
