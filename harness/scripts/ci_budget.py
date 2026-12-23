#!/usr/bin/env python3
"""자동 검사(CI) 월 사용량 계산기: 착수 때 무료 사용량 안에 들어오는지 미리 본다.

쓰는 법
  python3 ci_budget.py --prs-per-day 8 --runs-per-pr 2 --minutes 4
  python3 ci_budget.py --prs-per-day 8 --runs-per-pr 2 --minutes 4 --docs-share 0.3 --docs-minutes 1

- 기본값은 GitHub 비공개 저장소 Free 요금제 기준 월 2,000분, Linux 실행기. 요금제가 다르면 --free 로 바꾼다.
  공개 저장소의 표준 실행기는 사용량을 세지 않는다. 숫자는 착수 때 요금제 안내에서 다시 확인한다.
- GitHub는 작업(job)마다 1분 단위로 올려 센다고 안내하므로, --minutes 도 올림해서 계산한다. 작업이 여러 개면 합을 적는다.
- 실행기 배수: Linux 1, Windows 2, macOS 10(--runner).
- 예상 사용량이 --warn-at(기본 70%)을 넘으면 exit 1 과 함께 줄이는 방법을 보여 준다.
"""
import argparse
import math
import sys

MULT = {"linux": 1, "windows": 2, "macos": 10}


def estimate(prs, runs, minutes, workdays=22, docs_share=0.0, docs_minutes=None, main_runs=0, runner="linux"):
    """월 예상 분. docs_share 비율의 PR은 docs_minutes 짜리 가벼운 검사만 돈다고 본다."""
    if docs_minutes is None:
        docs_minutes = minutes
    minutes, docs_minutes = math.ceil(minutes), math.ceil(docs_minutes)
    per_day = prs * runs * ((1 - docs_share) * minutes + docs_share * docs_minutes) + main_runs * minutes
    return per_day * workdays * MULT[runner]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prs-per-day", type=float, required=True, help="하루 PR 수(바쁜 주 기준)")
    ap.add_argument("--runs-per-pr", type=float, default=2, help="PR 하나에 검사가 도는 횟수(고칠 때마다 다시 돎)")
    ap.add_argument("--minutes", type=float, required=True, help="검사 한 번에 걸리는 분")
    ap.add_argument("--main-runs-per-day", type=float, default=0, help="main 에 합친 뒤 도는 검사 횟수/일")
    ap.add_argument("--workdays", type=int, default=22)
    ap.add_argument("--docs-share", type=float, default=0.0, help="문서만 바뀌는 PR 비율(0~1)")
    ap.add_argument("--docs-minutes", type=float, help="문서만 바뀐 PR의 가벼운 검사 분")
    ap.add_argument("--runner", choices=sorted(MULT), default="linux")
    ap.add_argument("--free", type=float, default=2000, help="월 무료 분")
    ap.add_argument("--warn-at", type=float, default=0.7)
    a = ap.parse_args(argv)
    if not 0 <= a.docs_share <= 1:
        ap.error("--docs-share 는 0~1 사이로 적으세요(30%면 0.3)")
    if min(a.prs_per_day, a.runs_per_pr, a.minutes, a.main_runs_per_day, a.workdays, a.docs_minutes or 0) < 0:
        ap.error("음수는 쓸 수 없습니다")
    total = estimate(a.prs_per_day, a.runs_per_pr, a.minutes, a.workdays, a.docs_share, a.docs_minutes,
                     a.main_runs_per_day, a.runner)
    share = total / a.free if a.free > 0 else (math.inf if total else 0)
    print(f"예상 사용량: 월 {total:,.0f}분 / 무료 {a.free:,.0f}분" + (f" ({share:.0%})" if a.free > 0 else " (모두 유료)"))
    if total > a.free > 0:
        per_workday = total / a.workdays
        print(f"무료분이 일한 지 약 {a.free / per_workday:.0f}일째에 떨어짐")
    if share <= a.warn_at:
        print(f"판정: {a.warn_at:.0%} 아래. 그대로 진행")
        return 0
    print(f"판정: {a.warn_at:.0%} 넘음. 줄이는 방법")
    print("- 같은 PR에 새로 올리면 이전 검사를 취소(concurrency: cancel-in-progress)")
    print("- 문서만 바뀐 PR은 링크·형식 검사만(paths 필터)")
    print("- PR 단계는 각자 컴퓨터에서 검사하고 결과와 커밋을 PR 본문에 남김. 자동 검사는 main 과 위험한 경로(DB 변경 등)만")
    print("- 검사를 끄는 날짜를 기록하고, 다시 켤 때 그동안 쌓인 실패부터 확인")
    return 1


if __name__ == "__main__":
    sys.exit(main())
