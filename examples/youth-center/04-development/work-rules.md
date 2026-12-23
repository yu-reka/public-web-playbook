# 4단계 개발 — 가상 예시 (2027-03-19 기준)

## 작업 구역 (harness/workspaces.example.json 을 채운 것)

```json
{
  "actors": {
    "ai-front": { "root": "~/work/youth-center", "allowed_paths": ["frontend/"], "protected_branches": ["main"] },
    "ai-back":  { "root": "~/work/youth-center", "allowed_paths": ["backend/", "qa/"], "protected_branches": ["main"] }
  }
}
```

커밋은 늘 이렇게:

```bash
python3 harness/scripts/workspace_guard.py --config workspaces.json --actor ai-back && npm run verify && git commit -m "feat: 프로그램 목록 대상 학년 거르기 (#41)"
```

## 칸 하나 더하기 — 한 묶음으로

"프로그램에 준비물 칸 추가"(#52)는 PR 하나에: DB migration → 관리자 입력 칸 → 서버 저장·공개 API → 상세 화면 표시 → 양쪽 테스트. 화면 쪽만 먼저 올리지 않음.

## 자동 검사 비용

| 항목 | 값 |
| --- | --- |
| 저장소 | 비공개 → 월 무료 2,000분 |
| 한 번 검사 | 약 4분 |
| 예상 | 하루 PR 8건 × 2회 × 4분 × 22일 ≈ 1,400분 (70%) |
| 정한 것 | 문서만 바뀐 PR은 링크 검사만. 70% 넘으면 알림 |

## 나가는 조건

- [x] 정의서의 필수 기능이 모두 main에 있음
- [x] 검사 명령 하나로 테스트·빌드가 통과
- [x] 화면에 예시 글·시험 데이터가 없음(검사로 확인)
- [x] 의존성 목록과 라이선스 확인 결과가 있고, 알려진 취약점 높음·심각이 0건(낮음 2건은 4월에 다시 봄)
- [x] 기능을 바꿀 때 해당 테스트도 같이 고쳤음(main 자동 검사 초록불)
