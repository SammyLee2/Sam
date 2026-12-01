# 인수 증거와 판정 범위

제공된 인수 보고와 회수한 STL_Actuarial_Retest의 STL_Retest_KO.md, STL_Frontend_Acceptance_0a4202ed의 README_KO.txt, 월별 합성 입력을 대조했다. 증빙의 해시가 일치하는 사실은 원본 프로그램 ZIP 바이트가 이번 인계에 포함됐거나 Windows에서 다시 실행됐다는 뜻이 아니다.

| 근거 | 기록된 결과 |
|---|---|
| 수정 전 DATA 배포 | 29ce78017454213ed9daaebd048412ae3a72d39759f1a71a555e40d1614805c7. Current 3/11. |
| 수정 후 DATA 배포 | 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04. FRONTEND README와 ACTUARIAL 보고서가 같은 전체 해시를 명시한다. DATA 보고의 화면 인수 대기는 후속 FRONTEND 기록으로 해소된다. |
| 계리 | 독립 R 259/259, Current 11/11·History 11/11·원점수 및 해시 11/11, 5개월 및 회귀 통과. 과거 8건의 원인은 기간 입력 월 전체 강제 5건, 실제 미입수 분리 실패 2건, 손해 기준 보류 누락 1건이었다. |
| 화면 | macOS 15.3.2 arm64/Chrome 158.0.8127.88에서 72개 표시 대조, 분기 필터 선택 6건, 126개 보관 파일 바이트 유지. 자동 테스트 12건은 이전 통과 기록이다. |
| 분기 독립 기준 | STL 2027.1 · 2027 Q1 최신 1,200 PY, 학습 평균 1,000 PY, Frequency/Severity/Pure Premium 1.050×/0.997×/1.091× |
| 모델 월 불일치 | 11월 Frequency 1.818×, 10월 Severity 0.900×, 결합 MODEL_MONTH_MISMATCH, 마지막 공통 10월 P 0.900× |
| 미검증 | 회사 Windows x64 일반 계정·오프라인 실행, 실제 R 모델/필드·손해 기준 및 허용범위 승인 |

회수한 각 검산 ZIP의 결과는 별도 버전에 대한 기록일 수 있다. STL_Actuarial_Retest의 evidence/tested.json과 STL_Edge_Retest.csv를 수정 후 근거로 사용한다. DATA_Raw_Score_Check.md는 6d776918… 중간 후보에 대한 결함 기록이다. 성공한 최종 릴리스와 혼동하지 않는다. 원본과 재포장된 인계 ZIP은 각각 해시를 비교한다.

Windows에서는 합성 자료로 Start_Monitor.cmd의 R/DLL 로딩·예측·브라우저 열림과 Verify_Monthly.cmd를 표준 사용자로 한 번씩 실행한다. 첫 실행, 재시도, 정상 결과 해시, 비정상 factor/대사 실패 후 정상본 유지, 복구, History 동결을 기록한다. 기대값과 화면 값, 사용 릴리스·환경, 실패 후 조치를 남긴다. 배포본에 필요한 원본이 없으면 출처와 해시를 확인해 복구한 뒤 이 시험을 한다.
