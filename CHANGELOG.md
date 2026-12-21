# 변경 기록

버전은 플러그인(`.claude-plugin/plugin.json`)과 같습니다. 고도화 항목 번호(R1~R15)는 [가치·한계·고도화](docs/value-and-roadmap.md)의 번호입니다.

## 0.2.0 (2026-12-21)

자동으로 막고 재는 장치를 늘렸습니다.

**새로 생김**
- 공개 전 검사가 커밋 작성자·커미터 메일과 `git config user.email`까지 확인(GitHub noreply 아니면 실패, 값은 출력 안 함)
- `check_doc_freshness.py`: 문서 맨 위 "마지막 대조일"이 90일 넘으면 알림. 단계 문서와 점검 양식에 대조일 칸 (R5)
- `ci_budget.py`: 자동 검사 월 사용량 계산, 무료분 70% 넘으면 줄이는 방법 (R9)
- [SBOM 준비](docs/process/sbom.md): 형식, 만드는 명령, 점검, 인계서 칸 (R10)
- `evals/`: 스킬 호출 평가 14건. sonnet·haiku 모두 14/14 (R4)
- `check_retention.py`: 처리방침 표의 보관 기간과 서버 설정(yml·json·env·properties) 대조 (R7)
- `harness/ci/stage-gate.yml`: `stage-exit` 라벨 PR에서 바뀐 단계 문서의 나가는 조건 자동 확인. `stage_gate.py`가 여러 문서를 한 번에 받음 (R8)
- [기능별 추가 점검표](templates/feature-checklist.md): 회원·신청·게시판·발송 29항목 (R11)
- `harness/git-hooks/pre-commit`, `sync_agent_rules.py`: 다른 AI 도구에서도 같은 규칙(`AGENTS.md`)과 커밋 전 검사 (R12)
- 분기마다 공공 기준 지도 확인일을 보고 재확인 이슈를 여는 자동 작업 (R13)
- [규칙과 그 이유](docs/rules-and-reasons.md), [가치·한계·고도화](docs/value-and-roadmap.md) 문서

**바뀜**
- 보안 스킬 순서에 기능별 묶음 더하기와 보관 기간 대조 추가
- 이 저장소의 자동 검사: 같은 PR에 새로 올리면 이전 검사 취소, 문서 대조일 알림

**남은 것**: 팀 회고 반영(R1), 실제 프로젝트 시범 적용(R2), 원문 미확인 기준 확정(R3), 접근성 자동 검사(R6, 도구 설치 필요), 사례 모음(R14)

## 0.1.0 (2026-12-21)

첫 공개. 9단계 문서, 양식 10종, 스킬 7개, 차단 훅 2개, 점검 스크립트 4개, 1~9단계 따라 해 보기 예시, 공공 기준 지도, 회고 초안.
