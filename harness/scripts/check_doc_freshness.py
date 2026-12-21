#!/usr/bin/env python3
"""문서 대조일 검사: "마지막 대조일: YYYY-MM-DD" 또는 "확인일: YYYY-MM-DD"가 오래된 문서를 찾는다.

쓰는 법
  python3 check_doc_freshness.py [경로 ...] [--days 90] [--require] [--warn] [--today 2027-03-01]

- 메뉴 구조표·화면설계서·점검표처럼 실제 화면·코드와 맞춰 봐야 하는 문서는 맨 위에
  "> 마지막 대조일: 2026-12-21" 한 줄을 둔다. 문서끼리 고친 날짜가 달라 서로 다른 말을 하는 일을 막는다.
- --days 일보다 오래되면 "오래됨". --require 면 대조일이 없는 .md 도 알린다.
- 찾은 것이 있으면 exit 1. --warn 이면 출력만 하고 exit 0 (자동 검사에서 알림용).
"""
import argparse
import datetime as dt
import os
import re
import sys

MARK = re.compile(r"(마지막 대조일|확인일)\**\s*[:：]\s*\**\s*(\d{4}-\d{2}-\d{2})")
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "__pycache__"}


def md_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in sorted(files):
                if f.endswith(".md"):
                    yield os.path.join(root, f)


def find_date(path):
    with open(path, encoding="utf-8") as fh:
        head = fh.read(3000)
    m = MARK.search(head)
    if not m:
        return None
    try:
        return dt.date.fromisoformat(m.group(2))
    except ValueError:
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=["."])
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--require", action="store_true", help="대조일이 없는 문서도 알림")
    ap.add_argument("--warn", action="store_true", help="알리기만 하고 성공으로 끝냄")
    ap.add_argument("--today", help="기준 날짜(시험용)")
    args = ap.parse_args(argv)
    today = dt.date.fromisoformat(args.today) if args.today else dt.date.today()
    found = []
    for f in md_files(args.paths):
        d = find_date(f)
        if d is None:
            if args.require:
                found.append(f"{f} 대조일 없음")
            continue
        age = (today - d).days
        if age > args.days:
            found.append(f"{f} 오래됨: {d} ({age}일 전)")
    for line in found:
        print(line)
    print(f"대조일 검사: {len(found)}건" + (f" — {args.days}일 넘은 문서는 실제 화면·코드와 다시 맞춰 보고 날짜를 고치세요." if found else " 통과"))
    return 0 if (args.warn or not found) else 1


if __name__ == "__main__":
    sys.exit(main())
