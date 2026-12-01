## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# VS Code와 GitHub Copilot에서 인수하기

1. 회사가 승인한 반입 수단과 저장 위치를 확인한다. 이관 ZIP의 제공 SHA-256을 `Get-FileHash -Algorithm SHA256 <ZIP경로>`로 대조해 새 디렉터리에 압축 해제한다. Windows 실행 ZIP 0a4202ed…와 이관 ZIP은 각각 자체 해시를 사용한다.
2. 회사 계정이 승인된 비공개 원격 저장소에 접근할 수 있는 경우 VS Code의 **Git: Clone**으로 회사 폴더에 내려받는다. 단순 파일 수령은 GitHub 웹의 Code → Download ZIP을 사용할 수 있다. 아직 원격 저장소가 없으면 이관 폴더에서 시작한다.
3. VS Code → File → Open Folder로 README와 .github를 포함한 루트를 연다. 계정 메뉴에서 회사 지정 GitHub 계정에 로그인하고 조직 Copilot 좌석과 채팅 사용 권한을 확인한다. 워크스페이스 신뢰 여부는 출처를 검토하여 결정한다.
4. 터미널에서 `git --version`, `git status --short`를 실행한다. ZIP에서 시작했고 .git이 없으면 로컬에서 `git init -b main`을 사용할 수 있다. 승인한 파일만 stage하고 `git diff --cached --name-status`를 확인한다. 업로드는 사용자 별도 승인 및 조직·저장소·공개범위 확정 후 진행한다.
5. 채팅의 에이전트 선택기에서 PM, DATA, FRONTEND, ACTUARIAL, QA/RELEASE를 찾는다. 보이지 않으면 루트, .github/agents, VS Code 버전과 회사 기능 정책을 확인한다. 기본 채팅에서 역할별 지시를 수동 전달하는 방법도 있다.
6. COPILOT_START_HERE.md의 프롬프트를 PM에게 붙인다. PM은 기존 코드와 문서의 일치 여부, 누락 파일, 실제 테스트 명령, P0 Windows 시험을 정리한다. 코드 재작성 전에 합성 샘플로 기존 결과를 재현한다.
7. `Get-Command Rscript,python,node,code -ErrorAction SilentlyContinue`로 개발 PC PATH의 도구를 확인한다. 동봉 런타임은 실제 CMD의 호출 대상과 로그로 확인한다. 패키지 버전은 소스 잠금 파일·메타데이터에서 확인하고 추가 설치는 승인된 패키지 소스를 사용한다.
8. TESTING_GUIDE.md와 WINDOWS_SETUP.md 순서로 샘플부터 검사한다. 실제 모델은 product.json을 기준으로 1회 등록한 뒤 승인된 로컬 데이터에서 참조 예측과 비교한다. Git/SAS/모델에 회사 계정 암호를 저장하지 않는다.
9. 작업은 이슈와 브랜치로 나눈다. 소유 파일과 완료 기준을 먼저 기록한다. 변경 후 검산과 코드 리뷰를 실시하고 소스 커밋·릴리스 해시·검증 환경을 연결한다.
