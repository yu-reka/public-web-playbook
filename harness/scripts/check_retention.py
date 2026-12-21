#!/usr/bin/env python3
"""보관 기간 대조: 개인정보처리방침 표의 보관 기간과 서버 설정 값이 같은지 본다.

쓰는 법
  python3 check_retention.py retention-map.json

대조표(JSON) 예
  {
    "policy": "docs/privacy-policy.md",
    "items": [
      {"name": "문의", "policy_row": "문의 접수",
       "config": "backend/src/main/resources/application.yml", "key": "app.retention.inquiry-days", "unit": "days"},
      {"name": "접속기록", "policy_row": "접속기록",
       "config": "deploy/app.env", "key": "ACCESS_LOG_RETENTION_MONTHS", "unit": "months"}
    ]
  }

- policy_row: 처리방침 표에서 그 행 첫 칸에 들어 있는 글자. 그 행에서 "N년/N개월/N주/N일"을 찾는다
- config: .yml/.yaml(들여쓰기 기준 단순 읽기), .json, .properties/.env(key=value)
- unit: 설정 값의 단위 days(기본)/weeks/months/years. 값이 "30d", "P30D"처럼 단위를 품고 있으면 그 단위를 쓴다
- 1년=365일, 1개월=30일로 바꿔 비교. 다르면 exit 1
- 경로는 대조표 파일이 있는 폴더 기준
"""
import json
import os
import re
import sys

DAYS = {"days": 1, "weeks": 7, "months": 30, "years": 365}
KO = [(r"(\d+)\s*년", 365), (r"(\d+)\s*개월", 30), (r"(\d+)\s*주", 7), (r"(\d+)\s*일", 1)]


def ko_days(text):
    """'3년', '6개월', '1년 6개월' 같은 글을 일수로. 숫자 기간이 없으면 None."""
    total, hit = 0, False
    rest = text
    for pat, mul in KO:
        for m in re.finditer(pat, rest):
            total += int(m.group(1)) * mul
            hit = True
        rest = re.sub(pat, " ", rest)
    return total if hit else None


def policy_row(path, needle):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.lstrip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and needle in cells[0]:
                return cells
    return None


def flat_yaml(path):
    out, stack = {}, []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.split(" #")[0].rstrip()
            if not line.strip() or line.lstrip().startswith(("#", "-")):
                continue
            indent = len(line) - len(line.lstrip())
            m = re.match(r"^\s*([\w.\-]+)\s*:\s*(.*)$", line)
            if not m:
                continue
            while stack and stack[-1][0] >= indent:
                stack.pop()
            key = ".".join([k for _, k in stack] + [m.group(1)])
            val = m.group(2).strip().strip("'\"")
            if val:
                out[key] = val
            else:
                stack.append((indent, m.group(1)))
    return out


def flat_json(obj, prefix=""):
    out = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flat_json(v, key + "."))
        else:
            out[key] = str(v)
    return out


def read_config(path):
    if path.endswith((".yml", ".yaml")):
        return flat_yaml(path)
    if path.endswith(".json"):
        with open(path, encoding="utf-8") as fh:
            return flat_json(json.load(fh))
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip().removeprefix("export ").strip()] = v.strip().strip("'\"")
    return out


def config_days(value, unit):
    v = value.strip().upper()
    m = re.fullmatch(r"P(\d+)D", v)
    if m:
        return int(m.group(1))
    m = re.fullmatch(r"(\d+)\s*([DWMY]?)", v)
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2)
    mul = {"D": 1, "W": 7, "M": 30, "Y": 365}.get(u) or DAYS[unit]
    return n * mul


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    base = os.path.dirname(os.path.abspath(argv[0]))
    with open(argv[0], encoding="utf-8") as fh:
        spec = json.load(fh)
    policy = os.path.join(base, spec["policy"])
    bad = 0
    for it in spec["items"]:
        name = it["name"]
        row = policy_row(policy, it["policy_row"])
        if row is None:
            print(f"확인 필요 {name}: 처리방침 표에서 '{it['policy_row']}' 행을 찾지 못함")
            bad += 1
            continue
        pdays = next((d for d in (ko_days(c) for c in row[1:]) if d is not None), None)
        cfg = read_config(os.path.join(base, it["config"]))
        if it["key"] not in cfg:
            print(f"확인 필요 {name}: 설정에 {it['key']} 없음 ({it['config']})")
            bad += 1
            continue
        cdays = config_days(cfg[it["key"]], it.get("unit", "days"))
        if pdays is None or cdays is None:
            print(f"확인 필요 {name}: 숫자 기간을 읽지 못함(처리방침 {pdays}, 설정 {cfg[it['key']]})")
            bad += 1
        elif pdays != cdays:
            print(f"다름 {name}: 처리방침 {pdays}일, 설정 {cdays}일 ({it['config']} {it['key']})")
            bad += 1
        else:
            print(f"같음 {name}: {pdays}일")
    print(f"보관 기간 대조: {len(spec['items'])}개 중 {bad}건 문제" if bad else f"보관 기간 대조: {len(spec['items'])}개 모두 같음")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
