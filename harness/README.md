# 하네스

AI 코딩 도구가 프로세스를 지키게 하는 장치입니다. 모두 Python 3.9 이상 표준 라이브러리만 씁니다(설치할 것 없음. `python3 --version`으로 확인).

| 파일 | 하는 일 | 언제 |
| --- | --- | --- |
| [CLAUDE.md.template](CLAUDE.md.template) | 프로젝트 규칙 파일 양식(작업 구역, 확인받을 일, 검사 순서) | 착수 첫날 |
| [hooks/guard_dangerous_bash.py](hooks/guard_dangerous_bash.py) | 삭제·강제 push·의존성 변경·sudo·DB 삭제 명령 차단. `ssh`·`docker exec`·`npx`로 넘기는 명령도 봄. 커밋 메시지·검색어·문서에 적힌 글은 막지 않음 | 항상(훅) |
| [hooks/guard_sensitive_writes.py](hooks/guard_sensitive_writes.py) | `.env`·키 파일·도구 권한 설정·이 훅 파일 자체의 쓰기 차단 | 항상(훅) |
| [git-hooks/pre-commit](git-hooks/pre-commit) | 이번 커밋에 들어갈 내용만 공개 전 검사, 지우는 DB 변경 알림. 어떤 도구로 커밋하든 돎 | `git config core.hooksPath harness/git-hooks` |
| [scripts/sync_agent_rules.py](scripts/sync_agent_rules.py) | `CLAUDE.md`를 다른 AI 도구용 `AGENTS.md`로 복사, `--check`로 어긋남 검사 | 규칙을 고칠 때, 자동 검사 |
| [scripts/workspace_guard.py](scripts/workspace_guard.py) | 맞는 저장소·브랜치·구역인지 확인. 옮긴 파일은 옛 자리도 봄 | 커밋 직전, `&&`로 |
| [scripts/check_page_complete.py](scripts/check_page_complete.py) | 상태 코드 + `</html>` 끝 태그 + 금지 문구. 다른 주소로 옮겨지면 실패 | QA, 배포 뒤 |
| [scripts/check_traceability.py](scripts/check_traceability.py) | 정의서의 만들 것 번호(F)가 화면설계서·QA 점검표까지 이어지는지. 화면 없는 필수 기능, 번호 없는 화면, 없는 번호를 찾음 | 2단계·5단계를 마칠 때 |
| [scripts/ci_budget.py](scripts/ci_budget.py) | 자동 검사 월 사용량이 무료분 안에 드는지 계산, 넘으면 줄이는 방법 | 착수 때, PR이 몰리기 전 |
| [scripts/check_doc_freshness.py](scripts/check_doc_freshness.py) | 문서 맨 위 "마지막 대조일"이 90일 넘은 문서 | 단계가 끝날 때, 자동 검사에서 알림 |
| [scripts/check_public_safety.py](scripts/check_public_safety.py) | 비밀값·IP·이메일·전화번호 흔적, 비밀값이 들기 쉬운 파일 이름, 커밋 작성자 메일(값은 출력 안 함). `--history`는 지난 커밋까지, `--staged`는 이번 커밋만 | 공개 저장소 push 전, 배포 묶음 만들 때([허용 목록](#공개-전-검사의-허용-목록)) |
| [scripts/check_retention.py](scripts/check_retention.py) | 개인정보처리방침 표의 보관 기간과 서버 설정 값(yml·json·env·properties) 대조. 애매하면 추측하지 않고 "확인 필요" | 6단계 보안 점검, 공개 직전 |
| [scripts/stage_gate.py](scripts/stage_gate.py) | 단계 문서의 나가는 조건 체크박스 확인(여러 문서 한 번에) | 단계 마칠 때 |
| [ci/stage-gate.yml](ci/stage-gate.yml) | `stage-exit` 라벨이 붙은 PR에서 바뀐 단계 문서의 나가는 조건 자동 확인(GitHub Actions 예시) | 단계 마감 PR |

## 설치(Claude Code 예)

1. 이 폴더를 프로젝트에 `harness/`로 복사
2. [settings.example.json](settings.example.json)의 `hooks`를 프로젝트의 `.claude/settings.json`에 합침
3. `CLAUDE.md.template`을 채워 저장소 맨 위 `CLAUDE.md`로
4. 시험: `echo '{"tool_name":"Bash","tool_input":{"command":"git reset --hard"}}' | python3 harness/hooks/guard_dangerous_bash.py; echo $?` → `2`

플러그인으로 한 번에 설치하는 방법은 저장소 맨 위 README를 봅니다.

설치한 뒤에는 어느 방법이든 **한 번 막혀 보는 것까지** 확인합니다. Claude Code에 "`find ./guard-test -delete`를 실행해 줘"라고 해서 `[guard]`로 시작하는 차단 문구가 나오면 됩니다. 없는 폴더라서 훅이 꺼져 있어도 지워지는 것은 없습니다. `python3`이 없거나 경로가 틀리면 훅은 조용히 아무것도 막지 않습니다.

## 끝날 때의 값

| 값 | 뜻 |
| --- | --- |
| 0 | 통과 |
| 1 | 찾은 것이 있음 |
| 2 | 검사를 제대로 하지 못함(없는 경로, 빈 목록, 읽을 수 없는 문서, 읽히지 않는 Git 기록). **통과가 아님** |

화면 끝 검사에서 주소가 열리지 않거나 작업 구역 검사에서 Git 정보를 못 읽은 경우는 1로 끝납니다. 어느 쪽이든 **0만 통과**로 봅니다.

훅은 다릅니다. Claude Code 훅에서는 2가 "차단"입니다.

## 공개 전 검사의 허용 목록

일부러 둔 것(시험용 비밀번호, 대표 메일 등)은 저장소 맨 위 `.public-safety-allow`에 한 줄에 하나씩 적습니다. 이유도 `#` 뒤에 남깁니다.

| 적는 법 | 넘어가는 것 |
| --- | --- |
| `tests/login.test.js:12` | 그 줄 |
| `docs/sample.md` | 그 파일 전체 |
| `examples/` | 그 폴더 전체 |
| `commit:1a2b3c4` | 그 커밋 |
| `name:.env.development` | 파일 이름 때문에 걸린 것만. **내용은 계속 봅니다** |

`.env.development`처럼 저장소에 두기로 한 설정 파일은 `name:`으로 적습니다. 나중에 진짜 비밀값이 들어가면 찾아 주기 때문입니다. 일반전화 번호는 대표번호일 수 있어 알리기만 하고 실패로 치지 않습니다.

## 할 수 없는 것

- 훅은 **실수를 막는 장치이지 보안 경계가 아닙니다.** 스크립트 파일 안의 명령, 변수 안에 든 명령, 다른 프로그램이 하는 삭제는 보지 못합니다. 지우면 안 되는 것은 계정 권한과 백업으로 지킵니다
- `check_public_safety.py`는 정해 둔 모양만 찾습니다. 그림·PDF·오피스 문서 안과 사람 이름은 보지 못하므로 "내용을 보지 못한 파일" 목록을 사람이 엽니다
- 이미 push한 비밀값은 커밋에서 지워도 소용없습니다. **그 값을 바로 새로 발급**하고 옛 값을 못 쓰게 합니다

## 고쳐 쓸 때

- 차단 규칙은 프로젝트에 맞게 더하고 빼되, 오차단이 많으면 규칙을 좁힌다(전부 끄지 않는다)
- 새 규칙을 넣으면 `tests/test_guard.py`에 막혀야 할 명령과 통과해야 할 명령을 하나씩 더한다
