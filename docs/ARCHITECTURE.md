## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 아키텍처
상품별 SAS 전처리는 학습 때의 입력을 재현한다. 월별 선택·검증 단계가 R 모델별 예측 호출을 실행하고 원점수와 월별 result.json을 보존한다. product.json이 입력과 실행 계약을 제공한다. output/latest.json은 최신 정상 평가를 가리킨다. 화면은 registry.json과 factFile·pairedFile 등을 읽는다. Node 기반 테스트, .mjs 브라우저 모듈, HTML/CSS를 사용한다. Python에는 SAS 변환 및 패키징·검산 코드가 있다. 모델 예측에는 R을 사용한다. Shiny로 전환하는 결정은 없었다.
브라우저 코드의 portfolio/는 Current와 History, detail/은 진단 화면이다. 모델별 역할과 응답척도는 모델 등록 시 결정한다. 독립 검산 score.R과 실제 운영 실행 코드는 구분한다. 번들 런타임 버전·로더 전체는 기준 배포 원본으로 확인한다.
