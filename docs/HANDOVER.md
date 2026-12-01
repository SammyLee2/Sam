## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# PM 인계 보고 · 2026-12-01 (뉴질랜드)
**판정: 부분 복구된 개발 인계본.** 다음 담당자는 기존 구현을 재작성하기 전에 최신 DATA 배포본 및 개발 폴더를 회수한다.

| 담당 | 구현 및 수집 증거 | 남은 일 |
|---|---|---|
| DATA | product.json에 R 호출·변수·단위 등록, 누적 SAS 독립 월평가, latest.json과 직전 정상본 보존, 폴더 보관·신규 상품 등록은 macOS 팀 보고와 인수 자료에 기록됨 | 운영 코드 전체 및 재패키징 원본 확보. 회사 모델 DLL·패키지·offset 및 승인 control 확인 |
| FRONTEND | 현재 배포 화면에 포함된 소스 아카이브를 회수. Current 상품 비교표, 버전별 History, 모델별 사용월과 latestCommon. 72개 지표 표시 대조 기록 | 목표 Windows 기본 브라우저 확인 |
| ACTUARIAL | 월별 가상 R 모델·SAS·독립 기대값과 수정 전후 결과 회수. 독립 259/259, Current·History·원점수 각 11/11, 월별 5개월, 분기 회귀 통과 기록 | 실제 손해 구성·성숙도·경과 노출 정의 및 기준 승인 |
| QA/Release | DATA가 릴리스, FRONTEND가 브라우저, ACTUARIAL이 독립 검산을 담당. 별도 Windows 승인 기록 없음 | Windows 일반 사용자·오프라인에서 두 CMD, 실패 복구, 동결 History, 회사 모델 수동 예측 대조 |
| PM | 증거와 미확정 항목 분리, 역할·환경·로드맵 통합 | 원본과 승인된 비공개 목적지 확보, 회사 계정 다운로드 확인 |

## 회수할 원본
PricingModelMonitor.zip의 당시 기록 크기는 182,544,732바이트, SHA-256은 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04다. DATA 채팅 첨부 또는 당시 Mac 프로젝트의 배포 ZIP과 별도 소스·빌드 스크립트를 요청한다. 배포본에 없는 개발 파일은 개발 트리와 대조한다. 이번 ZIP의 해시는 별도다. 원본의 운영 시작 CMD를 임의로 복제하지 않았다.

## 보고가 달랐던 부분
수정 전 29ce7801…에서 3/11이 맞았던 결과와 수정 후 0a4202ed…의 11/11을 구분한다. 미해결 8건은 과거 상태였다. DATA의 브라우저 인수 대기는 이후 FRONTEND의 macOS 검증으로 해소됐다. Windows 현장 시험은 계속 미확인이다. 기존 분기 검산 파일명에 남은 SCL은 호환 식별자이고 공식 표기는 STL이다.

## 이번 인계 환경에서 직접 확인한 범위
렌더링된 Current HTML에서 추출한 프론트엔드 소스 중 배포 매니페스트 대상 16개가 일치했다. Linux의 Node에서 기존 테스트 12/12를 재실행했다. 이 환경에는 Rscript와 Windows CMD가 없어 R 259개 판정 및 Windows 프로그램 실행은 다시 수행하지 않았다. 259개 결과는 기존 합성 자료와 macOS 보고에 근거한다.
