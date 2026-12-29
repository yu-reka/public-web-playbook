# 전문 방법 지도: 단계마다 어떤 방법을 쓰나

> 마지막 대조일: 2026-12-29 (원문을 열어 본 날. 본문을 확인하지 못한 두 곳은 표에 적음)

이 플레이북의 양식과 규칙은 한 프로젝트의 경험에서 나왔습니다. 그 규칙이 **업계에서 이미 이름 붙은 방법 중 무엇에 해당하는지**, 원래 방법에서 **무엇을 줄였는지**를 적었습니다. 발주처나 감리에 "왜 이렇게 하나요"를 설명할 때, 더 깊이 해야 할 때 원문을 찾아가는 용도입니다.

- 전부 할 필요는 없습니다. "여기서 쓰는 최소"만 지키고, 오른쪽 칸의 상황이 되면 원문대로 넓힙니다
- 법·고시가 요구하는 것은 이 표가 아니라 [공공 기준 지도](process/standards.md)를 봅니다. 아래 방법은 대부분 **권장**이고, 계약에 적혀 있을 때만 의무입니다
- 이 방법을 "따른다"고 해서 인증을 받았거나 기준에 적합하다는 뜻은 아닙니다

## 단계별 방법

| 단계 | 방법 | 여기서 쓰는 최소 | 더 해야 할 때 | 원문 |
| --- | --- | --- | --- | --- |
| 1 기획 | **우선순위 나누기**(MoSCoW: 꼭·되면·다음·안 함) | 정의서의 필수 / 있으면 좋음 / 다음에 / 만들지 않을 것 | 요구가 수십 개라 필수끼리도 순서가 필요할 때 | [Agile Business Consortium](https://www.agilebusiness.org/dsdm-project-framework/moscow-prioririsation.html)(접속이 막혀 본문 확인 못 함) |
| 1~5 | **요구사항 추적** | 만들 것 번호(F)가 화면·QA까지 이어지는지 `check_traceability.py`로 확인 | 감리나 계약이 요구사항 추적표 제출을 요구할 때. 양식은 계약 문서를 따름 | 이 플레이북의 [정의서 양식](../templates/project-charter.md) |
| 3 설계 | **결정 기록**(ADR) | 되돌리기 비싼 결정만 한 장 | 결정이 서로 물려 있어 바뀐 이력을 따라가야 할 때 | [처음 제안한 글](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions), [ADR 모음](https://adr.github.io/) |
| 3 설계 | **위협 모델** | 네 가지 질문으로 한 장([양식](../templates/threat-model.md)) | 결제·민감정보·외부 시스템 연계가 있을 때 | [OWASP 안내](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html) |
| 4 개발 | **안전한 개발 절차**(NIST SSDF 1.1) | 아래 [네 묶음 대조](#안전한-개발-절차와-맞춰-보기) | 발주처가 개발 절차 자체를 증명하라고 할 때 | [NIST SP 800-218](https://csrc.nist.gov/pubs/sp/800/218/final) |
| 4 개발 | **공급망 점검**(OpenSSF Scorecard) | 자동 검사에 쓰는 외부 액션을 커밋 해시로 고정, 토큰 권한은 읽기만, 취약점 신고 방법(`SECURITY.md`) | 코드를 공개하거나 여러 곳이 가져다 쓸 때 | [점검 항목](https://github.com/ossf/scorecard/blob/main/docs/checks.md) |
| 5 QA | **경계값 시험** | QA 점검표의 "값을 이렇게 바꿔 봅니다"(0건, 1건, 딱 한 쪽, 한 쪽 + 1건) | 금액·기간 계산이 있을 때 | [ISTQB 용어집](https://glossary.istqb.org/en_US/term/boundary-value-analysis)(주소는 열리지만 본문은 확인 못 함) |
| 5 QA | **접근성 평가 방법**(WCAG-EM 2.0) | 점검할 화면을 고르는 법만 빌림([접근성 점검표](../templates/accessibility-checklist.md#점검한-범위)). 판정 기준은 KWCAG 2.2 | 화면이 많아 전부 볼 수 없을 때, 결과를 밖에 제출할 때 | [W3C 문서(2026-07-23)](https://www.w3.org/TR/wcag-em-2/) |
| 5 QA | **웹 성능 지표**(Core Web Vitals) | 주요 화면 3개를 3번 재고 가운데 값 | 공개 뒤 실제 방문자 값으로 볼 때. 원래 기준은 방문의 75%가 "좋음"에 드는 것 | [web.dev](https://web.dev/articles/vitals) |
| 6 보안 | **보안 검증 기준**(OWASP ASVS 5.0.0) | 17개 장 제목으로 [빠진 영역 찾기](../templates/security-checklist.md#빠진-영역-찾기) | 전문 점검을 맡기거나 항목 단위로 검증할 때(약 350개) | [ASVS](https://owasp.org/www-project-application-security-verification-standard/) |
| 6 보안 | **웹 보안 시험 방법**(OWASP WSTG) | 권한표의 ×마다 주소를 직접 쳐 보기 | 모의해킹을 하거나 맡길 때 시험 범위를 정하는 데 | [WSTG](https://owasp.org/www-project-web-security-testing-guide/) |
| 7 배포 | **배포 지표**(DORA 다섯 가지) | 배포마다 한 줄 기록([배포 점검 목록](../templates/deploy-checklist.md#배포-기록)) | 배포가 잦아져 추세를 볼 때 | [DORA 안내](https://dora.dev/guides/dora-metrics/) |
| 8 인계 | **문서 네 종류 나누기**(Diátaxis) | 한 문서에 섞지 않기: 처음 따라 하기 / 할 일별 방법 / 찾아보는 표 / 이유 설명 | 매뉴얼이 길어져 찾기 어려울 때 | [Diátaxis](https://diataxis.fr/) |
| 매 단계 | **비난하지 않는 사고 기록**(postmortem) | [사고 → 규칙 기록](../templates/incident-rule.md): 사람이 아니라 막지 못한 구조 | 방문자가 겪은 장애, 데이터 유실, 되돌리기가 있었을 때는 시간 순서까지 | [구글 SRE 책 15장](https://sre.google/sre-book/postmortem-culture/) |
| 매 판 | **버전 매기기와 변경 기록** | 주.부.수 번호, 사용자가 읽는 변경 기록 | 다른 팀이 가져다 쓰기 시작할 때 | [유의적 버전](https://semver.org/lang/ko/), [Keep a Changelog](https://keepachangelog.com/ko/1.1.0/) |

## 안전한 개발 절차와 맞춰 보기

NIST SSDF는 안전한 개발을 네 묶음으로 나눕니다. 이 플레이북이 어디를 덮고 어디가 비었는지 대조했습니다. 묶음 단위의 대조이며, 세부 과제까지 하나씩 맞춘 것은 아닙니다.

| 묶음 | 뜻 | 이 플레이북에서 | 비어 있는 곳 |
| --- | --- | --- | --- |
| PO 조직 준비 | 역할·도구·기준을 먼저 갖춤 | 정의서의 "누가 어디를 쓰나", 규칙 파일, 적용 기준 판정 | 보안 교육 |
| PS 소프트웨어 보호 | 코드와 배포판이 바뀌지 않게 지킴 | 작업 구역, 병합 창구 하나, 배포 묶음 체크섬 | 배포판 전자서명 |
| PW 잘 만들기 | 설계부터 취약점을 줄임 | 위협 모델, 보안약점 예방, 의존성 검사, 권한 시험 | 코드 정적 분석 도구는 프로젝트가 고름 |
| RV 취약점 대응 | 공개 뒤 찾고 고침 | 사고 → 규칙, 인계서의 보안 업데이트 | 공개 뒤 정기 재점검을 맡을 사람. 인계 때 반드시 정하기 |

## 일부러 쓰지 않는 것

| 방법 | 이유 |
| --- | --- |
| 지표로 팀·사람 비교하기 | DORA도 지표를 목표로 삼거나 성격이 다른 시스템끼리 견주는 것을 함정으로 꼽음. 같은 사이트의 지난달과만 비교 |
| 위협마다 점수 매기기 | 소개 사이트 규모에서는 점수를 정하는 시간이 막는 시간보다 김. 높음·중간·낮음이면 충분 |
| ASVS 항목 전체를 표로 옮기기 | 판이 바뀌면 낡음. 장 제목으로 빠진 곳을 찾고, 필요한 장만 원문에서 봄 |

## 고칠 때

- 방법을 더하려면 "우리 프로젝트에서 어떤 실수를 막나"를 한 줄로 답할 수 있어야 합니다. 이름이 유명하다는 이유로는 넣지 않습니다
- 원문을 열어 보고 넣습니다. 본문을 못 봤으면 못 봤다고 적습니다
