# 데이터 사전

실제 회사 SAS 변수는 product.json에 매핑한다. 아래 고정 인터페이스는 팀 보고에 근거하며 샘플 CSV 필드는 회수한 inputs/202611.csv에서 확인했다.

| 위치·키 | 의미와 단위 |
|---|---|
| product.json | 버전·상대경로·SAS 변수/자료형·factor 수준·모델 호출·노출 단위 |
| YYYYMM SAS | 해당 월말 기준 계약 누적 상태. 예제의 policy_id와 term_id는 계약·갱신 식별자. 같은 키가 다음 월에 다시 등장한다. |
| month / valuation_date | 평가월 / 실제 손해 평가일. 마지막 성공 갱신 시각과 별개 |
| annual_exposure / period_py | 계약 연간 노출 / 비교기간 policy-years. 샘플에서는 각각 1, 11/12 |
| frequency_kind / score_window_py / period_match / severity_match / basis_id | 샘플의 출력 단위·예측기간·기준 일치·산출 근거. 운영 매핑의 필드명과 근거는 별도 확인 |
| claims / actual_loss | 샘플의 관측 건수 / 실제 NZD 손해액. 실제 0과 미입수는 별도 상태 |
| expected_claims / conditional_expected_loss / expected_loss | 기대 건수 / 관측 건수 가중 기대손해 / 비교기간 예측 건수 가중 기대손해. 구체적인 source alias는 상품별 설정을 참조 |
| output/latest.json | 최근 정상 월별 출력에 대한 포인터. 평가시점과 재실행 시각을 혼동하지 않는다. |
| result.json의 metricResults | 지표별 사용월·A/E·상태·사유. Current와 History 모두 같은 기록을 표시 |
| scoresFile / scoresSha256 | 저장된 계약별 원점수 파일 참조 / 바이트 SHA-256 |
| latestCommon | Frequency와 Severity 양쪽의 마지막 공통 월 결과로 연결 |
| dist/data/registry.json의 factFile / pairedFile | 개별 모형·결합 셀을 읽는 레지스트리 참조 |
| modelId, quarter, bucket, weight, actual, expected | 기존 분기 모형 관측값. 샘플 Frequency 가중치는 earned PY, Severity는 관측 건수 |

분기 결합 셀 키는 freq_model × sev_model × quarter × freq_decile × sev_decile이다. 노출, 관측/기대 건수, 실제 손해액, 조건부 기대손해액, 예측 기대손해액 여섯 합계를 모델 쌍·분기별 독립 통제와 대사한다. 이 합산 규칙은 같은 평가기간의 셀에만 적용한다.
