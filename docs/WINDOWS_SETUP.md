## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 회사 Windows x64 인수

대상은 인터넷 연결을 끊은 Windows x64 일반 사용자 계정이다. 회사 반입은 별도 승인 후 진행한다. 이관 ZIP과 Windows 실행 ZIP은 다른 아티팩트다. 세 팀이 검사한 실행 ZIP의 SHA-256은 아래와 같다.

```text
0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04
```

1. 실제 실행 ZIP을 받은 뒤 PowerShell에서 `Get-FileHash -Algorithm SHA256 -LiteralPath '.\PricingModelMonitor.zip'`을 실행한다. 위 값과 다르면 빌드 식별부터 다시 한다.
2. 승인된 로컬 쓰기 경로(예: `Documents\Pricing Monitor Test`)에 전부 압축 해제한다. 가상 모델과 샘플 SAS를 유지한다. 업무 자료는 회사 승인 영역에서 별도 운영한다.
3. 일반 사용자로 오프라인에서 `Start_Monitor.cmd`를 더블클릭한다. 동봉 R 4.6.0 실행, 패키지·DLL 로딩, SAS 읽기, 원점수와 새 월별 결과 생성, 기본 브라우저 열림 순서로 확인한다. 기존 정상 화면을 열기만 한 경우를 구분하려면 입력월·마지막 성공 시각과 scoresSha256을 기록한다.
4. 실행 루트 PowerShell에서 `& '.\Verify_Monthly.cmd'`를 실행하고 `$LASTEXITCODE` 및 검산 로그를 저장한다. 같은 입력을 재실행해 신규 예측 0개월인지 확인한다. 다음 월의 SAS를 추가해 설정 변경 없이 한 달이 추가되는지 검사한다.
5. 가상 샘플을 통과하면 승인된 테스트 작업 사본에 회사 R 모델과 SAS를 넣는다. 등록 예시의 product.json을 기준으로 상대경로, 입력 열·자료형·factor 수준, 패키지와 모델 클래스, 예측 함수, offset 및 출력 단위, 비교기간·손해 기준을 모델별로 1회 설정한다. R에서 직접 계산한 소수 행 결과와 원점수를 대조한다.
6. OS 빌드, 사용자 권한, 실제 런타임·브라우저 버전, 오프라인 여부, ZIP 해시, 실행 명령, 로그 위치, 원점수·화면 대조 결과를 기록한다. 회사 실기 전에는 Windows 검증 미완료다.

| 증상 | 우선 확인 |
|---|---|
| CMD 실행 중단 | 압축 해제 경로, 쓰기 권한, 회사 실행 정책의 오류 메시지 |
| R 로딩 실패 | 실패한 DLL 또는 패키지 이름, 모델 클래스와 등록 버전 |
| 최신 파일 누락 | 등록 폴더, YYYYMM 파일명, 새 월 검증 실패·마지막 성공월 |
| 원점수는 있고 A/E 공란 | metricResults의 상태·사유, 사용월, 기간·손해 기준 |
