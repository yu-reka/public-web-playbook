#!/usr/bin/env python3
"""규칙 파일 맞추기: CLAUDE.md 를 다른 AI 도구가 읽는 AGENTS.md 로 복사하고, 어긋났는지 검사한다.

쓰는 법
  python3 sync_agent_rules.py            # CLAUDE.md -> AGENTS.md 다시 만들기
  python3 sync_agent_rules.py --check    # 다르면 exit 1 (자동 검사용)
  python3 sync_agent_rules.py --src CLAUDE.md --dst AGENTS.md --dst .github/copilot-instructions.md

- AGENTS.md 는 여러 AI 코딩 도구가 함께 읽는 규칙 파일 이름입니다. 도구마다 읽는 파일이 다르면 --dst 를 더합니다.
- 원본은 하나(CLAUDE.md)만 고칩니다. 두 파일을 따로 고치면 규칙이 갈라집니다.
- 손으로 쓴 AGENTS.md 가 이미 있으면 덮어쓰지 않고 멈춥니다. 내용을 CLAUDE.md 로 옮긴 뒤 --force 로 만드세요.
- 만든 파일 맨 위에 "원본에서 만든 파일" 안내와, Claude Code 훅 대신 Git 훅을 켜라는 안내를 붙입니다.
"""
import argparse
import os
import sys

MARK = "에서 만든 사본입니다"
HEADER = """<!-- 이 파일은 {src} 에서 만든 사본입니다. 고칠 때는 {src} 를 고치고
     python3 harness/scripts/sync_agent_rules.py 를 돌리세요. -->

> Claude Code 가 아닌 도구에는 위험 명령을 막는 훅이 없습니다. 같은 선을 지키려면
> `git config core.hooksPath harness/git-hooks` 로 커밋 전 검사를 켭니다.

"""


def render(src):
    with open(src, encoding="utf-8") as fh:
        body = fh.read()
    return HEADER.format(src=os.path.basename(src)) + body


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", default="CLAUDE.md")
    ap.add_argument("--dst", action="append")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true", help="손으로 쓴 파일이 있어도 덮어씀")
    a = ap.parse_args(argv)
    dsts = a.dst or ["AGENTS.md"]
    if not os.path.isfile(a.src):
        print(f"원본이 없습니다: {a.src}")
        return 2
    want = render(a.src)
    bad = 0
    for dst in dsts:
        if os.path.realpath(dst) == os.path.realpath(a.src):
            print(f"같음 {dst}(원본을 가리키는 링크)")
            continue
        have = None
        if os.path.exists(dst):
            with open(dst, encoding="utf-8") as fh:
                have = fh.read()
        if have == want:
            print(f"같음 {dst}")
            continue
        if a.check:
            print(f"다름 {dst}: {a.src} 를 고친 뒤 sync_agent_rules.py 를 돌리지 않았습니다")
            bad += 1
            continue
        if have is not None and MARK not in have and not a.force:
            print(f"멈춤 {dst}: 손으로 쓴 내용이 있습니다. {a.src} 로 옮긴 뒤 --force 로 다시 돌리세요")
            bad += 1
            continue
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(want)
        print(f"만듦 {dst}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
