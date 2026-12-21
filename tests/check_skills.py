"""스킬 머리말 검사: skills/*/SKILL.md 마다 name·description이 있고 name이 폴더 이름과 같은지 본다."""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
problems = []
skills_dir = os.path.join(ROOT, "skills")
for name in sorted(os.listdir(skills_dir)):
    path = os.path.join(skills_dir, name, "SKILL.md")
    if not os.path.isfile(path):
        continue
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        problems.append(f"{name}: 머리말(---) 없음")
        continue
    head = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
    if head.get("name", "").strip() != name:
        problems.append(f"{name}: name이 폴더 이름과 다름")
    if len(head.get("description", "").strip()) < 30:
        problems.append(f"{name}: description이 없거나 너무 짧음")
for p in problems:
    print(p)
print(f"스킬 검사: 문제 {len(problems)}건")
sys.exit(1 if problems else 0)
