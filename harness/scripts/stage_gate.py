#!/usr/bin/env python3
"""단계 나가는 조건 검사: 단계 문서의 "## 나가는 조건" 체크박스가 모두 채워졌는지 본다.

쓰는 법
  python3 stage_gate.py docs/process/05-qa.md
  python3 stage_gate.py --section "배포 전" templates/deploy-checklist.md
  python3 stage_gate.py docs/stages/02-design.md docs/stages/03-backend.md   (여러 개)

- 프로젝트로 복사한 단계 문서(또는 점검 목록)에서 "- [ ]"는 남은 것, "- [x]"는 끝낸 것
- 남은 것이 있으면 목록을 보여 주고 exit 1
"""
import argparse
import re
import sys


def read_section(text, title):
    lines = text.splitlines()
    out, inside, level = [], False, 0
    for line in lines:
        m = re.match(r"^(#+)\s+(.*)$", line)
        if m:
            if inside and len(m.group(1)) <= level:
                break
            if m.group(2).strip() == title:
                inside, level = True, len(m.group(1))
                continue
        if inside:
            out.append(line)
    return out if inside else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--section", default="나가는 조건")
    args = ap.parse_args(argv)
    worst = 0
    for path in args.files:
        worst = max(worst, check_file(path, args.section, many=len(args.files) > 1))
    return worst


def check_file(path, title, many=False):
    with open(path, encoding="utf-8") as fh:
        section = read_section(fh.read(), title)
    if section is None:
        print(f"'{title}' 제목을 찾지 못했습니다: {path}")
        return 2
    done = [l for l in section if re.match(r"^\s*- \[[xX]\]", l)]
    left = [l for l in section if re.match(r"^\s*- \[ \]", l)]
    prefix = f"{path} " if many else ""
    for l in left:
        print(prefix + "남음 " + l.strip()[6:])
    print(f"{prefix}{title}: {len(done)}/{len(done) + len(left)} 끝남")
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
