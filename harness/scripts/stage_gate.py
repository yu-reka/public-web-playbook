#!/usr/bin/env python3
"""단계 나가는 조건 검사: 단계 문서의 "## 나가는 조건" 체크박스가 모두 채워졌는지 본다.

쓰는 법
  python3 stage_gate.py docs/stages/05-qa.md
  python3 stage_gate.py --section "배포 전" docs/deploy-checklist.md
  python3 stage_gate.py docs/stages/02-design.md docs/stages/03-backend.md   (여러 개)

- 프로젝트로 복사한 단계 문서(또는 점검 목록)에서 "- [ ]"는 남은 것, "- [x]"는 끝낸 것
- 같은 제목이 여러 번 나오면 모두 합쳐 센다. 코드 묶음(```) 안은 세지 않는다
- 끝날 때의 값: 0 모두 끝남, 1 남은 것이 있음, 2 판단할 수 없음(제목·체크박스 없음, 읽지 못한 체크박스)
"""
import argparse
import re
import sys

FENCE = re.compile(r"^\s*(?:>\s*)*(`{3,}(?=[^`]*$)|~{3,})")  # 한 줄에서 열고 닫는 ```확인``` 은 코드 묶음이 아님
FENCE_END = re.compile(r"^\s*(?:>\s*)*(`{3,}|~{3,})\s*$")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
ITEM = r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)])"
BOX = re.compile(ITEM + r"\s+\[([ xX])\]\s*(.*)$")
ODD_BOX = re.compile(ITEM + r"\s*\[[^\]]{0,3}\](?!\()")  # "- []", "- [v]" 처럼 체크박스로 쓴 듯하지만 읽을 수 없는 것


class Unclosed(Exception):
    """닫지 않은 코드 묶음. 그 뒤에 남은 일이 있어도 알 수 없다."""


def read_section(text, title):
    """제목이 title 인 절의 줄들(코드 묶음 제외). 제목이 없으면 None."""
    out, hit, inside, level, fence = [], False, False, 0, None
    for line in text.splitlines():
        if fence:
            m = FENCE_END.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        m = FENCE.match(line)
        if m:
            fence = m.group(1)
            continue
        m = HEADING.match(line)
        if m:
            depth = len(m.group(1))
            if m.group(2) == title:
                hit, inside, level = True, True, depth
                continue
            if inside and depth <= level:
                inside = False
        if inside:
            out.append(line)
    if fence:
        raise Unclosed
    return out if hit else None


def check_file(path, title, many=False):
    prefix = f"{path} " if many else ""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            section = read_section(fh.read(), title)
    except (OSError, UnicodeDecodeError) as e:
        print(f"{path} 읽지 못함: {e}")
        return 2
    except Unclosed:
        print(f"{path} 닫지 않은 코드 묶음(```)이 있어 그 뒤를 판단할 수 없습니다")
        return 2
    if section is None:
        print(f"'{title}' 제목을 찾지 못했습니다: {path}")
        return 2
    boxes = [m for m in map(BOX.match, section) if m]
    odd = [l.strip() for l in section if ODD_BOX.match(l) and not BOX.match(l)]
    left = [m.group(2) for m in boxes if m.group(1) == " "]
    for text in left:
        print(f"{prefix}남음 {text}")
    for text in odd:
        print(f"{prefix}읽지 못한 체크박스(\"- [ ]\" 또는 \"- [x]\"로 고치세요): {text}")
    if not boxes and not odd:
        print(f"{prefix}{title}: 체크박스가 없어 끝났는지 판단할 수 없습니다")
        return 2
    print(f"{prefix}{title}: {len(boxes) - len(left)}/{len(boxes)} 끝남")
    return 2 if odd else (1 if left else 0)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--section", default="나가는 조건")
    args = ap.parse_args(argv)
    return max([check_file(path, args.section, many=len(args.files) > 1) for path in args.files])


if __name__ == "__main__":
    sys.exit(main())
