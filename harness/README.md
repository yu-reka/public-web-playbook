# 하네스

AI 코딩 도구가 프로세스를 지키게 하는 장치입니다. 모두 Python 3 표준 라이브러리만 씁니다(설치할 것 없음).

| 파일 | 하는 일 | 언제 |
| --- | --- | --- |
| [CLAUDE.md.template](CLAUDE.md.template) | 프로젝트 규칙 파일 양식(작업 구역, 확인받을 일, 검사 순서) | 착수 첫날 |
| [hooks/guard_dangerous_bash.py](hooks/guard_dangerous_bash.py) | 삭제·강제 push·의존성 변경·sudo·DB 삭제 명령 차단 | 항상(훅) |
| [hooks/guard_sensitive_writes.py](hooks/guard_sensitive_writes.py) | `.env`·키 파일·도구 권한 설정 쓰기 차단 | 항상(훅) |
| [git-hooks/pre-commit](git-hooks/pre-commit) | 커밋 전 공개 전 검사, 지우는 DB 변경 알림. 어떤 도구로 커밋하든 돎 | `git config core.hooksPath harness/git-hooks` |
| [scripts/sync_agent_rules.py](scripts/sync_agent_rules.py) | `CLAUDE.md`를 다른 AI 도구용 `AGENTS.md`로 복사, `--check`로 어긋남 검사 | 규칙을 고칠 때, 자동 검사 |
| [scripts/workspace_guard.py](scripts/workspace_guard.py) | 맞는 저장소·브랜치·구역인지 확인 | 커밋 직전, `&&`로 |
| [scripts/check_page_complete.py](scripts/check_page_complete.py) | 상태 코드 + `</html>` 끝 태그 + 금지 문구 | QA, 배포 뒤 |
| [scripts/ci_budget.py](scripts/ci_budget.py) | 자동 검사 월 사용량이 무료분 안에 드는지 계산, 넘으면 줄이는 방법 | 착수 때, PR이 몰리기 전 |
| [scripts/check_doc_freshness.py](scripts/check_doc_freshness.py) | 문서 맨 위 "마지막 대조일"이 90일 넘은 문서 | 단계가 끝날 때, 자동 검사에서 알림 |
| [scripts/check_public_safety.py](scripts/check_public_safety.py) | 비밀값·IP·이메일·전화번호 흔적, 커밋 작성자 메일과 `git config user.email`(값은 출력 안 함) | 공개 저장소 push 전, 배포 묶음 만들 때 |
| [scripts/check_retention.py](scripts/check_retention.py) | 개인정보처리방침 표의 보관 기간과 서버 설정 값(yml·json·env·properties) 대조 | 6단계 보안 점검, 공개 직전 |
| [scripts/stage_gate.py](scripts/stage_gate.py) | 단계 문서의 나가는 조건 체크박스 확인(여러 문서 한 번에) | 단계 마칠 때 |
| [ci/stage-gate.yml](ci/stage-gate.yml) | `stage-exit` 라벨이 붙은 PR에서 바뀐 단계 문서의 나가는 조건 자동 확인(GitHub Actions 예시) | 단계 마감 PR |

## 설치(Claude Code 예)

1. 이 폴더를 프로젝트에 `harness/`로 복사
2. [settings.example.json](settings.example.json)의 `hooks`를 프로젝트의 `.claude/settings.json`에 합침
3. `CLAUDE.md.template`을 채워 저장소 맨 위 `CLAUDE.md`로
4. 시험: `echo '{"tool_name":"Bash","tool_input":{"command":"git reset --hard"}}' | python3 harness/hooks/guard_dangerous_bash.py; echo $?` → `2`

플러그인으로 한 번에 설치하는 방법은 저장소 맨 위 README를 봅니다.

## 고쳐 쓸 때

- 차단 규칙은 프로젝트에 맞게 더하고 빼되, 오차단이 많으면 규칙을 좁힌다(전부 끄지 않는다)
- 새 규칙을 넣으면 `tests/`에 막혀야 할 명령과 통과해야 할 명령을 하나씩 더한다
