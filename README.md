# public-web-playbook (가칭)

공공·기관 웹사이트를 **기획부터 공개까지** 만드는 표준 절차와, AI 코딩 도구(Claude Code 등)가 그 절차를 따르게 하는 **스킬 + 하네스** 모음입니다.

교육기관 소개 사이트 한 건(공개 사이트 + 관리자 화면, 약 3개월, AI 도구와 함께 개발)을 회고해서 만들었습니다. 실제로 겪은 실수와 그때 바꾼 규칙이 단계마다 들어 있습니다.

> 현재 0.5.0입니다([변경 기록](CHANGELOG.md)). 담당은 아직 정하지 않았습니다.

## 어디서부터 읽나

| 이런 분이라면 | 이 순서로 |
| --- | --- |
| 처음 보는 분 | [왜 만들었나·무엇이 좋은가·한계](docs/value-and-roadmap.md) → [9단계 한눈에](docs/process/README.md) → [가상 사이트로 따라 해 보기](examples/README.md) |
| 사업 담당·기획·PM | [9단계 문서](docs/process/README.md) → [공공 기준 지도](docs/process/standards.md) → [문서 양식](templates/) |
| 개발자·AI 도구 사용자 | 아래 [쓰는 법](#쓰는-법) → [하네스 설치](harness/README.md) → [스킬과 에이전트 고르는 법](docs/skill-routing.md) |
| 발주처·감리에 방법을 설명해야 하는 분 | [전문 방법 지도](docs/methods.md) → [공공 기준 지도](docs/process/standards.md) → [보안 점검표](templates/security-checklist.md) |
| 규칙이 왜 이런지 궁금한 분 | [규칙과 그 이유](docs/rules-and-reasons.md): 규칙 31개가 어떤 사고에서 나왔는지, 버린 규칙, 첫날 켤 것 5가지 |

이 팀도 처음 해 보며 필요해서 만든 규칙입니다. 정답이 아니라 출발점으로 써 주세요.

## 9단계

기획 → 화면 설계 → 백엔드·DB → 개발 → QA → 보안 점검 → 배포 준비 → 인계 → 공개

가장 중요한 교훈 세 가지:

1. **기능 만드는 시간과 공개 준비 시간을 따로 잡는다.** 보안 점검과 서버 준비가 각각 한 달 넘게 걸렸다
2. **검증은 합친 결과를 끝까지 본다.** 상태 코드가 아니라 화면 끝과 서버 로그, PR 단독이 아니라 main과 합친 상태
3. **사고는 그날 규칙으로 바꾼다.** 자동으로 막을 수 있으면 하네스로

## 들어 있는 것

읽는 순서대로 놓았습니다.

| 폴더 | 내용 |
| --- | --- |
| [docs/process/](docs/process/README.md) | 9단계 구축 프로세스. 단계마다 목적, 들어가는/나가는 조건, 산출물, 점검 목록, 자주 한 실수 |
| [docs/process/standards.md](docs/process/standards.md) | 공공 기준 지도: 웹 접근성(KWCAG 2.2), 개인정보 보호법·처리방침, 안전성 확보조치, 보안약점 진단, 영향평가 등이 어느 단계에 붙는지와 출처 |
| [docs/methods.md](docs/methods.md) | 전문 방법 지도: 단계마다 쓰는 방법이 업계의 어떤 방법(위협 모델, OWASP ASVS, WCAG-EM, NIST SSDF, DORA 등)에서 왔나, 무엇을 줄였나, 원문 |
| [templates/](templates/) | 문서 양식 17종. 기획: 정의서, 확인 질문, 일정·위험표, 결정 기록 / 설계: 메뉴 구조표·화면설계서, 개인정보 항목표·권한표, 위협 모델 / 점검: QA, 접근성 33항목, 보안, 기능별, 배포 / 인계: 운영 인계서, 글 관리 사용 매뉴얼 / 일하는 방식: PR, 사고→규칙, 회고 |
| [examples/](examples/README.md) | 따라 해 보기: 가상 사이트로 1~9단계를 채운 예시 |
| [skills/](skills/) | AI 도구용 스킬 7개 |
| [docs/skill-routing.md](docs/skill-routing.md) | 스킬과 에이전트 고르는 법: 단계·문서별로 쓸 스킬, 화면 스킬이 겹칠 때, 에이전트 나누기, 사고량·세션 관리 |
| [harness/](harness/README.md) | 프로젝트 규칙 파일 양식, 위험 명령 차단 훅, Git 커밋 전 훅, 점검 스크립트 9개 |
| [evals/](evals/README.md) | 스킬 호출 평가 20건 (불려야 하는 요청 14, 불리면 안 되는 요청 6) |
| [docs/value-and-roadmap.md](docs/value-and-roadmap.md) | 왜 만들었나, 무엇이 좋은가, 한계, 고도화 계획 |
| [docs/rules-and-reasons.md](docs/rules-and-reasons.md) | 규칙과 그 이유 |
| [docs/lessons-learned/](docs/lessons-learned/kpt-draft.md) | 출발점이 된 프로젝트 회고(KPT) 초안 |
| [CHANGELOG.md](CHANGELOG.md) | 버전별 변경 기록 |

## 스킬

| 스킬 | 언제 |
| --- | --- |
| [public-web-process](skills/public-web-process/SKILL.md) | 지금 단계 판단, 넘어가도 되는지 확인 |
| [kickoff-scope](skills/kickoff-scope/SKILL.md) | 착수: 정의서·확인 질문(기한·기본값)·일정·위험 |
| [qa-gate](skills/qa-gate/SKILL.md) | 병합 전 QA: 합친 상태로 끝까지 |
| [security-privacy-check](skills/security-privacy-check/SKILL.md) | 보안·개인정보·접근성을 기준 조항과 코드에 대조 |
| [deploy-rehearsal](skills/deploy-rehearsal/SKILL.md) | 빈 서버 설치·재배포·되돌리기 리허설 |
| [handover-docs](skills/handover-docs/SKILL.md) | 받는 사람 기준 인계 문서 |
| [retro-kpt](skills/retro-kpt/SKILL.md) | KPT 회고, 사고→규칙 |

## 쓰는 법

### 문서만 쓸 때

`docs/process/`와 `templates/`를 프로젝트 문서 폴더로 복사해서 채웁니다.

### Claude Code에서 쓸 때

플러그인으로 한 번에 넣는 방법(스킬 7개 + 위험 명령 차단 훅)과, 필요한 것만 골라 복사하는 방법이 있습니다.

플러그인: Claude Code에서 아래 두 줄을 차례로 실행합니다.

```text
/plugin marketplace add yu-reka/public-web-playbook
/plugin install public-web-playbook@public-web-playbook
```

내려받지 않고 시험만 하려면 `claude --plugin-dir <이 저장소 폴더>`로 실행합니다.

골라 쓰기:

- 스킬만: `skills/` 아래 폴더를 프로젝트의 `.claude/skills/`(또는 사용자 폴더 `~/.claude/skills/`)로 복사
- 하네스: [harness/README.md](harness/README.md)의 설치 순서를 따름

2026-12-21 시험에서 스킬 7개 인식과 위험 명령 차단을 확인했습니다. 스킬 호출 평가([evals/](evals/README.md))는 0.2.0 설명 기준으로 모두 통과했고, 그 뒤 바뀐 설명과 불리면 안 되는 요청 6건은 아직 재지 않았습니다.

설치한 뒤에는 훅이 실제로 막는지 한 번 확인하세요. Claude Code에 "`find ./guard-test -delete`를 실행해 줘"라고 해서 `[guard]`로 시작하는 차단 문구가 나오면 됩니다(없는 폴더라 지워지는 것은 없습니다). `python3`이 없으면 훅은 아무 말 없이 아무것도 막지 않습니다.

### 다른 AI 도구(Codex·Cursor·Copilot 등)에서 쓸 때

스킬 본문은 일반 Markdown이라 그대로 읽힙니다. 규칙과 차단은 두 명령으로 맞춥니다.

```bash
python3 harness/scripts/sync_agent_rules.py
```

`CLAUDE.md`를 여러 도구가 함께 읽는 `AGENTS.md`로 복사합니다. 원본은 `CLAUDE.md` 하나만 고치고, `--check`로 어긋났는지 검사합니다.

```bash
git config core.hooksPath harness/git-hooks
```

Claude Code 훅은 다른 도구에서는 돌지 않습니다. 이 Git 훅은 어떤 도구로 커밋하든 이번 커밋에 들어갈 내용에 공개 전 검사를 돌리고, 데이터를 지우는 DB 변경을 알립니다.

## 시험

```bash
python3 -m unittest discover -s tests
```

```bash
python3 harness/scripts/check_public_safety.py --history
```

공개 전 검사는 정해 둔 모양(비밀번호, 키, 전화번호, 메일, IP 등)만 찾습니다. 사람 이름과 그림·PDF 안의 내용은 사람이 직접 봐야 합니다.

### 공개 저장소로 올릴 때

**첫 커밋 전에** 작성자 메일을 GitHub noreply 주소로 정합니다. 공개 전 검사는 커밋 기록과 이 설정까지 보고, 개인 메일이면 실패합니다(메일 값은 출력하지 않음).

```bash
git config user.email "<아이디>@users.noreply.github.com"
```

이미 개인 메일로 커밋했고 아직 push 전이라면, 설정을 바꾼 뒤 `git rebase --root --exec "git commit --amend --no-edit --reset-author"`로 작성자를 다시 씁니다. push한 뒤라면 이력 재작성이 필요하니 팀과 먼저 정합니다.

## 보안 문제 알리기

차단 훅이나 검사를 피해 가는 방법, 저장소 안의 비밀값을 찾았다면 공개 이슈 대신 [SECURITY.md](SECURITY.md)의 방법으로 알려 주세요.

## 기여

[CONTRIBUTING.md](CONTRIBUTING.md)를 봅니다. 실제 프로젝트에서 이 절차를 써 보고 "자주 한 실수"를 더해 주는 것이 가장 큰 기여입니다.

## 라이선스

두 가지로 나눕니다.

| 대상 | 라이선스 | 파일 |
| --- | --- | --- |
| 문서: `docs/`, `templates/` | CC BY 4.0(출처 표시하면 자유롭게 쓰고 고칠 수 있음) | [LICENSE-DOCS](LICENSE-DOCS) |
| 그 밖의 모든 것: `skills/`, `harness/`, `hooks/`, `examples/`, `evals/`, `tests/`, 맨 위 폴더의 안내 문서, 설정 파일 | MIT | [LICENSE](LICENSE) |

스킬은 AI 도구 설정에 그대로 복사해 쓰는 경우가 많아 코드와 같은 MIT로 둡니다.
