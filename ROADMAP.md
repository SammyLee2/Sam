## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 남은 개발 순서
1. DATA 원본 복구 후 기준 해시 대조, 소스·빌드 입력 파일 목록 비교. 인수 ZIP에서 누락된 운영 파일을 확인한다.
2. 회사 승인 후 private 저장소와 Release 권한 확인. 빌드 소스와 Windows 배포 바이너리를 분리한다.
3. Windows x64 합성 샘플을 일반 사용자·오프라인에서 시험한다. 수동 R 예측과 화면 A/E를 비교한다.
4. 실제 회사 모델과 SAS를 승인된 내부 환경에서 연결한다. 데이터 담당자와 평가일·노출·control을 승인한다.
5. 학습 외 과거 분기와 성숙 손해를 사용하여 경보의 오탐·미탐·지연을 평가한다. 운영 임계값을 승인한다.
6. 최종 유지보수 문서만으로 다른 분석가가 설치·재계산·복구하도록 독립 검증한다.
