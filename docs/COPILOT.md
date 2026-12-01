# 회사 VS Code와 Copilot 운영

회사 계정으로 승인된 VS Code에 로그인하고 Copilot 좌석, 모델, 저장소 읽기, 네트워크·에이전트 정책을 확인한다. 실제 계약과 기밀 모델은 Copilot이 읽는 개발 폴더 밖에 둔다. 앱의 오프라인 시험과 온라인 Copilot 개발 세션을 별도로 운영한다.

## 설정과 역할

| 저장 위치 | 동작 |
|---|---|
| AGENTS.md, .github/copilot-instructions.md | 프로젝트 공통 규칙 |
| .github/instructions/*.instructions.md | YAML applyTo가 일치하는 파일에 추가 적용 |
| .github/agents/*.agent.md | Agent Customizations의 Workspace에서 5개 역할을 확인 |
| .github/prompts/*.prompt.md | 지원되는 세션에서 /intake, /verify-windows 실행 |

역할이 안 보이면 열려 있는 루트·브랜치, frontmatter 및 선택 harness를 확인한다. VS Code 버전과 harness에 따라 handoffs 버튼 및 prompt 파일의 slash 메뉴 지원이 다르다. PM이 다음 역할, 증거 파일, 완료 기준을 요약해 넘기는 방식은 이 제약에 대응한다. 프롬프트가 보이지 않으면 본문을 붙여 넣는다. 하위 에이전트는 “Actuarial 서브에이전트에 예외 11개 기대값 대조만 맡기고 결과표를 돌려줘”처럼 명확히 요청하고 도구 실행 기록을 확인한다. 지원되지 않으면 같은 자료로 순차 실행한다. 역할 지시는 파일시스템 권한을 강제하는 수단이 아니다.

[공통·경로 지침](https://code.visualstudio.com/docs/agent-customization/custom-instructions) · [Custom Agents·handoffs](https://code.visualstudio.com/docs/agent-customization/custom-agents) · [프롬프트](https://code.visualstudio.com/docs/agent-customization/prompt-files) · [Subagents](https://code.visualstudio.com/docs/agents/run/subagents)

## 로컬과 클라우드

VS Code Chat의 승인된 Agent 세션에서 파일 수정과 로컬 명령을 실행한다. Windows 인수는 통합 터미널에서 실제 CMD·R 검산 도구를 호출하고 프로세스 종료·표준 출력·브라우저 값을 확인한다. Test Explorer는 설치된 언어별 테스트 공급자가 있어야 검색한다. 디버깅은 실패한 샘플의 R 반환값, JSON, 화면 표시 순으로 언어별 디버거나 로그에서 확인한다. GitHub.com의 coding/cloud agent는 승인된 저장소의 분리된 원격 환경에서 코드·테스트·PR 제안을 수행한다. 현장 DLL 및 사용자 권한은 회사 Windows에서 검증한다. 원격 세션·Actions 이용 가능 여부는 관리자 정책을 확인한다.

[에이전트 실행 환경](https://code.visualstudio.com/docs/agents/run/agent-harnesses) · [클라우드 coding agent](https://docs.github.com/en/copilot/concepts/copilot-surfaces/copilot-on-github) · [터미널](https://code.visualstudio.com/docs/terminal/basics) · [테스트](https://code.visualstudio.com/docs/debugtest/testing) · [디버깅](https://code.visualstudio.com/docs/debugtest/debugging)

## 브랜치 병렬 개발

동일한 검증 커밋을 기준으로 각 역할에 다른 작업 폴더를 제공한다. 예시는 승인된 저장소 루트에서 실행한다.

```powershell
git status --short --branch
git rev-parse HEAD
git worktree add -b feature/stl-ui ..\pm-ui HEAD
git worktree add -b test/stl-actuarial ..\pm-actuarial HEAD
git worktree list
```

브랜치별 독립 출력·포트를 사용한다. 합성 자료를 사용한 변경을 리뷰 후 커밋하고 로컬 통합 브랜치 또는 승인된 PR에서 합친 뒤 QA가 같은 ZIP으로 다시 검사한다. [VS Code worktrees](https://code.visualstudio.com/docs/agents/run/worktrees)

## 비용과 정책

월 US$100은 총사용 예산 제안이다. 좌석·포함량·추가 사용·Actions 및 상한 적용 범위를 비용 관리자와 확인하고 알림을 설정한다. 조직이 허용하는 모델 중 단순 문서·UI 수정은 경량, 통계 검산·복잡한 장애 분석은 충분한 추론 모델을 사용한다. 모델별 사용 과금과 허용 목록이 달라질 수 있어 설정에 모델명을 고정하지 않았다. 주별 사용량과 작업별 완료 조건을 검토한다. 변경 파일과 결과표만 전달해 전체 저장소 중복 분석을 줄이고 회귀검증은 유지한다. [기업 청구 및 예산](https://docs.github.com/en/copilot/concepts/billing-and-usage/organizations-and-enterprises) · [모델 선택](https://code.visualstudio.com/docs/agent-customization/language-models)
