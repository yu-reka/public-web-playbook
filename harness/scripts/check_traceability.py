#!/usr/bin/env python3
"""만들 것 번호 추적: 정의서의 F 번호가 화면설계서와 QA 점검표까지 빠짐없이 이어지는지 본다.

쓰는 법
  python3 check_traceability.py --charter docs/project-charter.md --screens docs/screen-spec.md
  python3 check_traceability.py --charter docs/project-charter.md --screens docs/screen-spec.md --qa docs/qa-checklist.md

- 정의서: 첫 칸이 F1, F2 … 이고 "우선순위" 칸이 있는 표를 읽는다(필수 / 있으면 좋음 / 다음에)
- 화면설계서·QA 점검표: 머리글에 "기능" 또는 "만들 것"이 든 칸만 읽는다. 본문에 적힌 F 번호는 세지 않는다
- "F1·F2", "F1~F3"처럼 한 칸에 여러 개 적어도 된다. --screens, --qa 는 파일을 여러 개 받는다
- 문제로 보는 것: 필수인데 화면·시나리오가 없음, 번호가 없는 화면, 정의서에 없는 번호, "다음에"인데 화면이 있음
- 알리기만 하는 것: "있으면 좋음"인데 화면·시나리오가 없음, 필수인데 시나리오가 하나뿐(안 되는 경우도 필요)
- 이어졌는지만 본다. 화면이 맞게 그려졌는지, 시나리오가 통과했는지는 사람이 본다
- 끝날 때의 값: 0 모두 이어짐, 1 빠진 곳이 있음, 2 판단할 수 없음(표·번호 없음, 우선순위 빈칸, 읽지 못한 파일)
"""
import argparse
import re
import sys

FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
FID = re.compile(r"(?<![A-Za-z0-9])F(\d+)(?!\d)")
SPAN = re.compile(r"(?<![A-Za-z0-9])F(\d+)\s*[~∼～–-]\s*F(\d+)(?!\d)")  # 뒤에도 F가 있어야 범위. "F1 - 3건"은 F1 하나
LEVELS = ("필수", "있으면 좋음", "다음에")


class Unclear(Exception):
    """판단할 수 없는 경우. 메시지를 그대로 보여 준다."""


def tables(path):
    """[(머리글 칸들, [행, …]), …]. 코드 묶음 안의 표는 읽지 않는다."""
    try:
        with open(path, encoding="utf-8-sig") as fh:
            lines = fh.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise Unclear(f"{path} 읽지 못함: {e}")
    out, block, fence = [], [], None
    for line in lines + [""]:
        m = FENCE.match(line)
        if m and (fence is None or (m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence))):
            fence = m.group(1) if fence is None else None
            line = ""
        if fence is None and line.strip().startswith("|"):
            cells = re.split(r"(?<!\\)\|", line.strip().strip("|"))
            block.append([re.sub(r"[*`]", "", c).strip() for c in cells])
            continue
        if len(block) > 1 and all(re.fullmatch(r":?-+:?", c) for c in block[1]):
            out.append((block[0], block[2:]))
        block = []
    if fence is not None:
        raise Unclear(f"{path} 닫지 않은 코드 묶음(```)이 있어 그 뒤를 판단할 수 없습니다")
    return out


def ids(cell):
    """칸에 적힌 F 번호들. 'F1~F3'은 F1, F2, F3."""
    found = {int(n) for n in FID.findall(cell)}
    for a, b in SPAN.findall(cell):
        found.update(range(int(a), min(int(b), int(a) + 200) + 1))
    return found


def read_charter(path):
    """{번호: 우선순위}"""
    out = {}
    for head, rows in tables(path):
        col = next((i for i, h in enumerate(head) if "우선순위" in h), None)
        for row in rows:
            m = re.fullmatch(r"F(\d+)", row[0])
            if not m or col is None:
                continue
            n = int(m.group(1))
            if n in out:
                raise Unclear(f"{path} F{n}이 두 번 나옵니다. 번호는 한 번만 쓰고 다시 쓰지 않습니다")
            value = row[col] if col < len(row) else ""
            level = [x for x in LEVELS if x in value]
            if len(level) != 1:
                raise Unclear(f"{path} F{n}의 우선순위를 읽을 수 없습니다: \"{value}\" ({' / '.join(LEVELS)} 중 하나로)")
            out[n] = level[0]
    if not out:
        raise Unclear(f"{path} 첫 칸이 F1, F2 …이고 \"우선순위\" 칸이 있는 표를 찾지 못했습니다")
    return out


def read_links(paths):
    """({번호: 이어진 행 이름들}, 번호가 없는 행 이름들)"""
    links, bare, seen = {}, [], False
    for path in paths:
        for head, rows in tables(path):
            col = next((i for i, h in enumerate(head) if i and ("기능" in h or "만들 것" in h)), None)
            if col is None:
                continue
            seen = True
            for row in rows:
                name, cell = row[0], row[col] if col < len(row) else ""
                if not any(c and c != "<>" for c in row):
                    continue
                for n in ids(cell):
                    links.setdefault(n, []).append(name)
                if not ids(cell):
                    bare.append(name)
    if not seen:
        raise Unclear(f"{', '.join(paths)} 머리글에 \"기능\" 또는 \"만들 것\"이 든 표를 찾지 못했습니다")
    return links, bare


def compare(charter, screens, qa):
    """(문제들, 알림들)"""
    problems, notes = [], []
    for label, data in (("화면", screens), ("시나리오", qa)):
        if data is None:
            continue
        links, bare = data
        for n, level in sorted(charter.items()):
            count = len(links.get(n, []))
            if level == "필수" and not count:
                problems.append(f"F{n}(필수): {label} 없음")
            elif level == "있으면 좋음" and not count:
                notes.append(f"F{n}(있으면 좋음): {label} 없음. 뺐다면 정의서도 고치기")
            elif level == "다음에" and count and label == "화면":
                problems.append(f"F{n}(다음에): 이번에 만들지 않기로 했는데 화면이 있음({', '.join(links[n])})")
            elif level == "필수" and count == 1 and label == "시나리오":
                notes.append(f"F{n}(필수): 시나리오가 하나뿐. 잘 되는 경우와 안 되는 경우가 하나씩 필요")
        for n in sorted(set(links) - set(charter)):
            problems.append(f"F{n}: 정의서에 없는 번호({label} {', '.join(links[n])})")
        if label == "화면":
            problems += [f"{name}: 만들 것 번호가 없는 화면" for name in bare]
        else:
            notes += [f"{name}: 만들 것 번호가 없는 시나리오" for name in bare]
    return problems, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--charter", required=True)
    ap.add_argument("--screens", nargs="+")
    ap.add_argument("--qa", nargs="+")
    args = ap.parse_args(argv)
    if not args.screens and not args.qa:
        print("--screens 나 --qa 중 하나는 있어야 맞춰 볼 수 있습니다")
        return 2
    try:
        charter = read_charter(args.charter)
        screens = read_links(args.screens) if args.screens else None
        qa = read_links(args.qa) if args.qa else None
    except Unclear as e:
        print(f"판단할 수 없음 {e}")
        return 2
    print("| 만들 것 | 우선순위 | 화면 | 시나리오 |\n| --- | --- | --- | --- |")
    for n, level in sorted(charter.items()):
        cells = ["안 봄" if d is None else ", ".join(d[0].get(n, [])) or "없음" for d in (screens, qa)]
        print(f"| F{n} | {level} | {cells[0]} | {cells[1]} |")
    problems, notes = compare(charter, screens, qa)
    for text in problems:
        print(f"빠짐 {text}")
    for text in notes:
        print(f"알림 {text}")
    print(f"추적: 만들 것 {len(charter)}개, 빠진 곳 {len(problems)}건, 알림 {len(notes)}건")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
