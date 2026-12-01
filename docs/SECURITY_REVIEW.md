## 2026-12-01 원본 회수 업데이트 (이전 기록보다 우선)

Mac에서 회수한 PricingModelMonitor.zip은 SHA-256 0a4202edbe901569735bbf9e3d6e8ab40142c8ad322da21742f8a457b87e9a04로 검증됐고 8,517개 압축 항목의 CRC를 확인했다. 이 개발본의 PricingModelMonitor/에 배포된 scripts, CMD, 제품 설정, 합성 샘플, 화면 및 검산 코드를 원래 배치대로 수록했다. Start_Monitor.cmd는 동봉 Python으로 scripts/monthly_monitor.py를 호출한다. 모델 예측 코드는 scripts/score_model.R에 있다. 의존성 버전은 runtime/versions.json, 제3자 정보는 PricingModelMonitor/docs/THIRD_PARTY.txt에 있다.

Windows 실행에는 동일 해시의 원본 배포 ZIP 전체를 별도 폴더에 풀고 그 안의 Start_Monitor.cmd를 실행한다. 개발 저장소에는 runtime 바이너리 대신 버전 목록을 보존한다. 정식 저장소 인계 시 원본 ZIP을 접근 제한된 Release 자산으로 함께 제공한다. 개발 소스 변경을 시험할 때는 원본을 복사한 시험 폴더에 변경 파일을 반영하고 원본 검산을 다시 수행한다. 배포 ZIP 밖의 개발 전용 빌드 스크립트·Git 이력은 확인되지 않았다. Windows 실기, 회사 SAS와 실제 모델, 원격 게시 승인은 남아 있다.

# 반입·보안·의존성 점검

범위는 이관한 개발 자료와 가상 검산 샘플이다. 회사 승인·비밀문서 분류·전체 실행 ZIP의 동작 추적·모든 제3자 라이선스의 재배포 판정은 조직에서 진행한다. 확인할 수 없는 사항은 운영 승인 기록에 남긴다.

| 항목 | 인수자 확인 |
|---|---|
| Git과 바이너리 | stage 목록, 커밋 diff, 중첩 ZIP, SAS·RDS 출처를 검토한다. 가상 생성 근거가 있는 fixture만 명시적으로 포함한다. 실제 고객 자료·회사 모델·계약별 원점수·로그·캡처·토큰·개인 경로·인증서는 승인 작업 폴더에 둔다. |
| 외부 통신 | Windows 인수 시 네트워크 차단 뒤 SAS → R → 브라우저 경로를 실제 실행한다. 브라우저 Network 탭에서 CDN, 폰트, 분석 SDK, 원격 API를 확인한다. 로컬 서버 경로라면 바인드 주소도 확인한다. 문서 URL 유무와 실제 통신을 구분한다. |
| Telemetry | VS Code, 확장, Copilot과 로컬 앱 각각의 설정 및 목적지를 점검한다. Copilot content exclusion의 기능별 적용 범위를 확인하고 원자료는 Copilot 컨텍스트 밖에 둔다. |
| 공급망 | 동봉 R 4.6.0은 팀 보고 기준이다. 실제 R/Python/Node 배포판·패키지·DLL·웹 정적 자산의 버전, 출처, 재배포권, NOTICE와 체크섬을 수집한다. 모델 패키지는 별도 확인한다. |
| Windows 권한 | 일반 사용자·오프라인·공백 포함 경로에서 실행, 쓰기, 브라우저 표시를 확인한다. 정책 차단 시 IT에 오류를 전달하고 수동 예외 설정 없이 승인 절차를 밟는다. |

`git status --short --untracked-files=all`, `git diff --cached --name-status`, `git ls-files`로 업로드 대상과 이미 추적 중인 파일을 확인한다. Git ignore만으로 기존 추적 파일이 제외되지는 않는다. Secret scanning은 자격증명 패턴 보조 검사이며 실제 데이터의 업무 분류를 추가로 확인한다.

공식 자료: [GitHub secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning), [Copilot content exclusion](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/content-exclusion), [VS Code telemetry](https://code.visualstudio.com/docs/configure/telemetry).

## 확인한 합성 검산 구성

복구된 evidence/STL_Monthly_R_Acceptance/README.md는 공개 가상 수치로 GLM을 만들어 models/ 아래 RDS로 저장한다고 명시한다. build_models.R와 score.R로 생성·예측 방식을 확인할 수 있다. 독립 검산은 base R과 Python 3.10 이상을 요구하고 SAS fixture 재생성은 haven을 사용한다. strata-monitor/README.md는 브라우저 기본 JavaScript modules 및 SVG, Node 20 이상 테스트, Python 기반 도구를 명시한다. 이는 전체 최종 Windows 런타임의 SBOM이 아니다. 개발용 정적 웹 미리보기는 루프백 주소로 실행한다.
