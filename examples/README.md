# 따라 해 보기

이 플레이북을 처음 쓰는 팀이 "어떤 느낌인지" 볼 수 있게, **가상의 사이트** 하나로 1단계(기획)부터 9단계(공개)까지 채워 본 예시입니다. 1단계는 자세히, 2~9단계는 단계마다 핵심 산출물 하나씩 보여 줍니다. 등장하는 기관·사람·숫자는 모두 지어낸 것입니다.

## 상황

> "센터 홈페이지가 너무 낡았어요. 프로그램 소개 페이지 하나 새로 만들어 주세요."

가상의 **OO시 청소년진로센터**(시가 운영을 맡긴 비영리 법인)에서 받은 요청입니다. 요청은 이 한 줄이 전부입니다.

## 순서

| 순서 | 한 일 | 쓴 것 | 결과 |
| --- | --- | --- | --- |
| 1 | 요청을 "누가 무엇을 알려고 여나"로 다시 씀 | 스킬 `kickoff-scope` | "프로그램 소개 페이지"가 아니라 "신청 전에 묻는 질문에 답하는 사이트"로 바뀜 |
| 2 | 화면마다 방문자의 질문 한 줄, 만들 것(번호·끝난 기준)과 만들지 않을 것 | 양식 `project-charter.md` | [정의서](youth-center/01-planning/project-charter.md) |
| 3 | 정할 수 없는 것을 질문으로, 기한·기본값까지 | 양식 `open-questions.md` | [확인 질문 9개](youth-center/01-planning/open-questions.md) |
| 4 | 실제 일하는 날을 세고 공개 준비를 따로 잡음 | 양식 `risk-register.md` | [일정·위험표](youth-center/01-planning/risk-register.md) |
| 5 | 나가는 조건 확인 | `stage_gate.py` | 아래 |

## AI 도구에게 이렇게 시켰다

```text
skills/kickoff-scope 스킬로 착수 문서를 만들어 줘.
요청: "센터 홈페이지가 너무 낡았어요. 프로그램 소개 페이지 하나 새로 만들어 주세요."
회의 메모: 방문자는 중고등학생과 학부모. 신청은 지금 전화로만 받음. 상담 후기를 싣고 싶어 함.
공개 목표 2027년 4월 말. 모르는 건 지어내지 말고 확인 질문으로.
```

## 단계를 넘어가도 되나

```bash
python3 harness/scripts/stage_gate.py examples/youth-center/01-planning/stage-gate.md
```

```text
남음 성공 기준이 두세 문장으로 적혀 있고 발주처가 확인함
남음 적용 기준(법·계약) 판정과 근거가 정의서에 있음
나가는 조건: 6/8 끝남
```

두 가지가 남아서 **아직 2단계로 넘어가지 않습니다.** 성공 기준은 다음 주 회의에서 센터장 확인을 받고, 적용 기준은 확인 질문 Q1·Q2 답을 기다립니다. 기한(1월 15일)이 지나면 기본값으로 진행합니다.

## 이 예시에서 볼 것

- 요청 한 줄이 "만들 것 5개"와 "만들지 않을 것" 목록까지 가는 과정. 번호(F1~F5)가 뒤 단계의 화면·QA에서 그대로 쓰임
- 질문마다 붙은 **기본값**: 답이 늦어도 일이 멈추지 않음
- 일정의 **공개 준비 37%**: 보안·서버·인계를 기능 개발과 따로 잡음

## 2~9단계

같은 가상 사이트로 이어집니다. 1단계의 확인 질문·기본값이 뒤 단계에서 어떻게 쓰이는지 따라가 보세요.

| 단계 | 예시 | 볼 것 |
| --- | --- | --- |
| 2. 화면 설계 | [design-notes.md](youth-center/02-design/design-notes.md) | 방문자 질문이 그대로 메뉴 구조가 됨, 화면마다 만들 것 번호, 빠진 관리자 화면을 추적 검사로 찾음, 문서 불일치를 같은 날 정리 |
| 3. 백엔드·DB | [data-and-privacy.md](youth-center/03-backend/data-and-privacy.md) | 개인정보 항목표가 처리방침의 뼈대, 회원가입을 안 만든 효과, 무엇이 잘못될 수 있나 네 줄 |
| 4. 개발 | [work-rules.md](youth-center/04-development/work-rules.md) | 작업 구역 설정, 칸 하나를 한 묶음으로, 자동 검사 비용 계산 |
| 5. QA | [qa-record.md](youth-center/05-qa/qa-record.md) | 상태 코드 200인데 끊긴 화면을 끝 태그로 잡음, 속도를 고치기 전후로 잼 |
| 6. 보안 점검 | [security-check.md](youth-center/06-security/security-check.md) | 코드 대조로 찾은 실제 문제 2건, 전체 수가 늘어나는 기록, 사고 대응 순서 |
| 7. 배포 준비 | [rehearsal-log.md](youth-center/07-deploy/rehearsal-log.md) | 재배포 실패를 공개 전에, 되돌리기 계획, 덮으면 안 되는 경로 |
| 8. 인계 | [handover-excerpt.md](youth-center/08-handover/handover-excerpt.md) | "해 주셔야 할 일" 표, 따라 하기 시험 |
| 9. 공개 | [launch-check.md](youth-center/09-launch/launch-check.md) | 첫 한 시간과 첫 주 기록, 단계 회고가 1단계 문서로 돌아감 |
