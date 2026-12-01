## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 미확정 사항
최신 운영 DATA 배포본, 소스 및 전체 런타임 의존성 목록 미확보. Windows 오프라인·표준 사용자 실기 미수행. 실제 회사 모델의 출력·패키지·offset과 승인 control, 손해 범위·평가일 근거 필요. 운영 임계값 미승인. 회사 GitHub 조직, Copilot 관리자 정책·예산 및 저장소 쓰기·읽기 권한 미확정. 완전한 제3자 라이선스·네트워크 감사는 원본 수취 후 실시한다.
