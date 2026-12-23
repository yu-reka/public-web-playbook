#!/usr/bin/env python3
"""문서 대조일 검사: "마지막 대조일: YYYY-MM-DD" 또는 "확인일: YYYY-MM-DD"가 오래된 문서를 찾는다.

쓰는 법
  python3 check_doc_freshness.py [경로 ...] [--days 90] [--require] [--warn] [--today 2027-03-01]

- 메뉴 구조표·화면설계서·점검표처럼 실제 화면·코드와 맞춰 봐야 하는 문서는 맨 위에
  "> 마지막 대조일: 2026-12-21" 한 줄을 둔다. 문서끼리 고친 날짜가 달라 서로 다른 말을 하는 일을 막는다.
- 줄 맨 앞에 적힌 것과, "> 작성 … | 마지막 대조일: …"처럼 인용 줄에서 | 나 · 로 나눈 것만 본다(글 중간의 날짜는 보지 않음).
- --days 일보다 오래되면 "오래됨". 날짜를 안 채웠거나 잘못 적었거나 미래면 늘 알린다.
- --require 면 대조일이 없는 .md 도 알린다.
- 끝날 때의 값: 0 통과(--warn 이면 알리기만 하고 0), 1 찾은 것이 있음, 2 없는 경로이거나 볼 문서가 없음.
"""
import argparse
import datetime as dt
import os
import re
import sys

MARK = re.compile(r"^\s*(?:(?:>\s*)?(?:[-*]\s+)?|>.*[|·]\s*)\**(?:마지막 대조일|확인일)\**\s*[:：]\s*\**\s*(.*)$")
DATE = re.compile(r"(\d{4}-\d{2}-\d{2})(?!\d)")
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "__pycache__"}


def md_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for f in sorted(files):
                if f.endswith(".md"):
                    yield os.path.join(root, f)


def find_mark(path):
    """대조일 줄에 적힌 글. 줄이 없으면 None."""
    in_code = False
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            if re.match(r"^\s*(```[^`]*$|~~~)", line):
                in_code = not in_code
            m = None if in_code else MARK.match(line)
            if m:
                return m.group(1)
    return None


def problem(path, today, days, require):
    """문제가 있으면 한 줄, 없으면 None."""
    mark = find_mark(path)
    if mark is None:
        return f"{path} 대조일 없음" if require else None
    m = DATE.match(mark)
    try:
        date = dt.date.fromisoformat(m.group(1)) if m else None
    except ValueError:
        date = None
    if date is None:
        return f"{path} 대조일을 읽지 못함(YYYY-MM-DD 로 적으세요)"
    age = (today - date).days
    if age < -1:  # 자동 검사 서버의 시간대 차이 하루는 봐준다
        return f"{path} 대조일이 미래임: {date}"
    return f"{path} 오래됨: {date} ({age}일 전)" if age > days else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=["."])
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--require", action="store_true", help="대조일이 없는 문서도 알림")
    ap.add_argument("--warn", action="store_true", help="알리기만 하고 성공으로 끝냄")
    ap.add_argument("--today", help="기준 날짜(시험용)")
    args = ap.parse_args(argv)
    missing = [p for p in args.paths if not os.path.exists(p)]
    if missing:
        print("검사하지 못함: 없는 경로 " + ", ".join(missing))
        return 2
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    files = list(md_files(args.paths))
    if not files:
        print("검사하지 못함: .md 문서가 없습니다")
        return 2
    found = [p for p in (problem(f, today, args.days, args.require) for f in files) if p]
    for line in found:
        print(line)
    tail = " — 실제 화면·코드와 다시 맞춰 보고 날짜를 고치세요." if found else " 통과"
    print(f"대조일 검사: 문서 {len(files)}개, {len(found)}건{tail}")
    return 0 if (args.warn or not found) else 1


if __name__ == "__main__":
    sys.exit(main())
