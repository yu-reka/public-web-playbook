#!/usr/bin/env python3
"""보관 기간 대조: 개인정보처리방침 표의 보관 기간과 서버 설정 값이 같은지 본다.

쓰는 법
  python3 check_retention.py retention-map.json

대조표(JSON) 예. 경로는 대조표 파일이 있는 폴더 기준
  {
    "policy": "docs/privacy-policy.md",
    "items": [
      {"name": "문의", "policy_row": "문의 접수",
       "config": "backend/src/main/resources/application.yml", "key": "app.retention.inquiry-days", "unit": "days"},
      {"name": "접속기록", "policy_row": "접속기록", "policy_column": "보관 기간",
       "config": "deploy/app.properties", "key": "access-log.retention-months", "unit": "months"}
    ]
  }

- policy_row: 처리방침 표의 첫 칸 글자와 똑같이 적는다(굵게 표시는 무시)
- policy_column: 기간이 적힌 칸의 머리글. 안 적으면 "보관/보유 … 기간" 칸을 스스로 찾는다
- config: .yml/.yaml(들여쓰기 기준 단순 읽기), .json, .properties/.env(key=value)
- unit: 설정 값의 단위 days(기본)/weeks/months/years. "30d", "P30D", "P1Y"처럼 단위를 품은 값은 그 단위를 쓴다.
  "30m"은 분인지 월인지 알 수 없어 "확인 필요"로 알린다
- 1년=12개월=365일, 1개월=30일로 바꿔 비교
- 어느 줄을 봐야 할지 애매하면(같은 이름의 행, 기간 두 개, 설정 값 여러 개) 추측하지 않고 "확인 필요"
- 끝날 때의 값: 0 모두 같음, 1 다르거나 확인 필요, 2 대조표를 읽지 못함
"""
import json
import os
import re
import sys

UNITS = {"days": (0, 1), "weeks": (0, 7), "months": (1, 0), "years": (12, 0)}  # (개월, 일)
KO_UNITS = {"년": (12, 0), "개월": (1, 0), "달": (1, 0), "주": (0, 7), "일": (0, 1)}
KO_ORDER = ["년", "개월", "달", "주", "일"]
DATE = re.compile(r"\d{4}\s*년\s*\d{1,2}\s*월(?:\s*\d{1,2}\s*일)?|(?:19|20)\d{2}\s*년(?!\s*(?:간|동안))|\d{4}[-./]\d{1,2}[-./]\d{1,2}\.?")


class Unclear(Exception):
    """사람이 봐야 하는 경우. 메시지를 그대로 보여 준다."""


def to_days(months, days):
    return (months // 12) * 365 + (months % 12) * 30 + days


def ko_days(text):
    """'3년', '1년 6개월', '12개월(1년)' 같은 글을 일수로. 기간이 없으면 None, 두 개 이상이면 Unclear."""
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", DATE.sub(" ", text))  # 1,095일
    periods, end, last = [], None, None
    for m in re.finditer(r"(\d+)\s*(년|개월|달|주|일)", text):
        if re.search(r"\d\s*(?:년|개월|달|주|일)?\s*[~∼～.–-]\s*$", text[:m.start()]):
            raise Unclear("'1~3년'이나 '1.5년'처럼 범위·소수로 적혀 있음")
        n, unit = int(m.group(1)), m.group(2)
        mo, d = KO_UNITS[unit]
        joined = end is not None and not text[end:m.start()].strip() and KO_ORDER.index(unit) > KO_ORDER.index(last)
        if joined:  # "1년 6개월"처럼 이어 쓴 것은 한 기간
            periods[-1] = (periods[-1][0] + n * mo, periods[-1][1] + n * d)
        else:
            periods.append((n * mo, n * d))
        end, last = m.end(), unit
    if not periods:
        return None
    if len({to_days(*p) for p in periods}) > 1:
        raise Unclear("한 칸에 기간이 두 개 이상 적혀 있음")
    return to_days(*periods[0])


def config_days(value, unit):
    """설정 값을 일수로. 읽을 수 없으면 None."""
    v = value.strip()
    m = re.fullmatch(r"P(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)W)?(?:(\d+)D)?", v, re.I)
    if m and any(m.groups()):
        y, mo, w, d = (int(x or 0) for x in m.groups())
        return to_days(y * 12 + mo, w * 7 + d)
    m = re.fullmatch(r"(\d+)\s*([a-zA-Z]*)", v)
    if not m:
        return None
    n, u = int(m.group(1)), m.group(2).lower()
    if u:
        unit = {"d": "days", "day": "days", "days": "days", "w": "weeks", "weeks": "weeks",
                "months": "months", "y": "years", "years": "years"}.get(u)
        if unit is None:
            return None
    mo, d = UNITS[unit]
    return to_days(n * mo, n * d)


def plain(cell):
    return re.sub(r"[*`]", "", cell).strip()


def tables(path):
    """문서 안의 표들. 표 하나는 [머리글 칸들, 행, 행 …]"""
    out, cur = [], []
    with open(path, encoding="utf-8-sig") as fh:
        for line in [*fh, ""]:
            if line.lstrip().startswith("|"):
                cells = [plain(c) for c in line.strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    cur.append(cells)
            elif cur:
                out.append(cur)
                cur = []
    return out


def period_columns(header, wanted=None):
    if wanted:
        return [i for i, h in enumerate(header) if h == wanted]
    for pat in (r"(보관|보유).*기간", r"기간", r"보관|보유"):
        cols = [i for i, h in enumerate(header) if i and re.search(pat, h)]
        if cols:
            return cols
    return []


def policy_days(path, row_name, column=None):
    """처리방침 표에서 그 행의 보관 기간(일수)."""
    values, similar, no_column = set(), [], False
    for header, *rows in tables(path):
        for row in rows:
            if row[0] != row_name:
                if row[0] and (row_name in row[0] or row[0] in row_name):
                    similar.append(row[0])
                continue
            cols = period_columns(header, column)
            if not cols:  # 같은 이름의 행이 있는 다른 표(수집 항목 표 등)
                no_column = True
                continue
            if len(cols) > 1:
                raise Unclear("보관 기간 칸을 하나로 정하지 못함(policy_column 으로 머리글을 적어 주세요)")
            cell = row[cols[0]] if cols[0] < len(row) else ""
            days = ko_days(cell)
            if days is None:
                raise Unclear(f"처리방침에서 숫자 기간을 읽지 못함('{cell}')")
            values.add(days)
    if not values and no_column:
        raise Unclear("보관 기간 칸을 찾지 못함(policy_column 으로 머리글을 적어 주세요)")
    if not values:
        hint = f"(비슷한 행: {', '.join(similar)})" if similar else ""
        raise Unclear(f"처리방침 표에서 '{row_name}' 행을 찾지 못함{hint}")
    if len(values) > 1:
        raise Unclear(f"'{row_name}' 행이 여러 개이고 기간이 서로 다름")
    return values.pop()


def yaml_pairs(path):
    stack = []
    with open(path, encoding="utf-8-sig") as fh:
        for raw in fh:
            line = raw.split(" #")[0].rstrip()
            if re.match(r"^---(\s|$)", line):  # 새 문서(Spring 프로필 등)
                stack = []
                continue
            if not line.strip() or line.lstrip().startswith(("#", "- ")):
                continue
            m = re.match(r"^(\s*)([\w.\-]+)\s*:(?:\s+(.*))?$", line)
            if not m:
                continue
            indent = len(m.group(1))
            while stack and stack[-1][0] >= indent:
                stack.pop()
            value = (m.group(3) or "").strip().strip("'\"")
            if value:
                yield ".".join([k for _, k in stack] + [m.group(2)]), value
            else:
                stack.append((indent, m.group(2)))


def json_pairs(obj, prefix=""):
    for k, v in obj.items():
        if isinstance(v, dict):
            yield from json_pairs(v, f"{prefix}{k}.")
        else:
            yield f"{prefix}{k}", str(v)


def property_pairs(path):
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith(("#", "!")) and "=" in line:
                k, v = line.split("=", 1)
                yield k.strip().removeprefix("export ").strip(), v.strip().strip("'\"")


def config_value(path, key):
    if path.endswith((".yml", ".yaml")):
        pairs = yaml_pairs(path)
    elif path.endswith(".json"):
        with open(path, encoding="utf-8-sig") as fh:
            pairs = json_pairs(json.load(fh))
    else:
        pairs = property_pairs(path)
    values = {v for k, v in pairs if k == key}
    if not values:
        raise Unclear(f"설정에 {key} 없음")
    if len(values) > 1:
        raise Unclear(f"설정에 {key} 값이 여러 개({', '.join(sorted(values))}). 운영에서 쓰는 값을 확인하세요")
    return values.pop()


def check_item(base, policy, item):
    """(같은가, 보여 줄 글)"""
    name = item.get("name") or item.get("policy_row", "이름 없음")
    try:
        pdays = policy_days(policy, item["policy_row"], item.get("policy_column"))
        raw = config_value(os.path.join(base, item["config"]), item["key"])
        cdays = config_days(raw, item.get("unit", "days"))
        if cdays is None:
            raise Unclear(f"설정 값 '{raw}'을 기간으로 읽지 못함")
    except Unclear as e:
        return False, f"확인 필요 {name}: {e}"
    except KeyError as e:
        return False, f"확인 필요 {name}: 대조표 항목에 없거나 모르는 값 {e}"
    except (OSError, ValueError) as e:
        return False, f"확인 필요 {name}: 파일을 읽지 못함({e})"
    if pdays != cdays:
        return False, f"다름 {name}: 처리방침 {pdays}일, 설정 {cdays}일 ({item['config']} {item['key']})"
    return True, f"같음 {name}: {pdays}일"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__)
        return 2
    base = os.path.dirname(os.path.abspath(argv[0]))
    try:
        with open(argv[0], encoding="utf-8-sig") as fh:
            spec = json.load(fh)
        policy, items = os.path.join(base, spec["policy"]), spec["items"]
    except (OSError, ValueError, KeyError) as e:
        print(f"대조표를 읽지 못함: {e}")
        return 2
    if not items:
        print("대조할 항목이 없습니다(items 가 비어 있음)")
        return 2
    results = [check_item(base, policy, item) for item in items]
    for _, text in results:
        print(text)
    bad = sum(not ok for ok, _ in results)
    print(f"보관 기간 대조: {len(items)}개 중 {bad}건 문제" if bad else f"보관 기간 대조: {len(items)}개 모두 같음")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
