"""문서끼리 서로 다른 말을 하지 않는지 보는 시험: 링크, 적힌 개수, 예시와 단계 문서, 버전."""
import glob
import json
import os
import re
import sys
import unittest
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harness", "scripts"))

import stage_gate  # noqa: E402

LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")


def find(pattern):
    return sorted(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, pattern), recursive=True))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


def without_code(text):
    return re.sub(r"`[^`\n]*`", "", re.sub(r"^```.*?^```", "", text, flags=re.S | re.M))


def anchors(path):
    """GitHub가 제목에 붙이는 주소."""
    out = set()
    for title in re.findall(r"^#{1,6}\s+(.*?)\s*$", re.sub(r"^```.*?^```", "", read(path), flags=re.S | re.M), re.M):
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).replace("`", "").replace("*", "").lower()
        out.add(re.sub(r"[^\w\- ]", "", title).replace(" ", "-"))
    return out


def boxes(path):
    section = stage_gate.read_section(read(path), "나가는 조건")
    return len([line for line in section if stage_gate.BOX.match(line)])


class Docs(unittest.TestCase):
    def test_links(self):
        for path in find("**/*.md"):
            for target in LINK.findall(without_code(read(path))):
                if re.match(r"[a-z]+:", target):
                    continue
                name, _, anchor = unquote(target).partition("#")
                dest = os.path.normpath(os.path.join(os.path.dirname(path), name)) if name else path
                with self.subTest(file=path, link=target):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, dest)), "없는 파일")
                    if anchor and dest.endswith(".md"):
                        self.assertIn(anchor, anchors(dest))

    def test_paths_named_in_skills_exist(self):
        for path in find("skills/*/SKILL.md"):
            for name in re.findall(r"`(?:python3 )?((?:docs|templates|harness)/[\w./-]+\.\w+)", read(path)):
                with self.subTest(skill=path, name=name):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, name)))

    def test_counts_in_readme(self):
        readme = read("README.md")
        for label, pattern, actual in [
            ("양식", r"문서 양식 (\d+)종", len(find("templates/*.md"))),
            ("스킬", r"AI 도구용 스킬 (\d+)개", len(find("skills/*/SKILL.md"))),
            ("스크립트", r"점검 스크립트 (\d+)개", len(find("harness/scripts/*.py"))),
            ("평가", r"스킬 호출 평가 (\d+)건 ", len(find("evals/*/prompt.md"))),
            ("규칙", r"규칙 (\d+)개", len(re.findall(r"^### [A-F]\d+\. ", read("docs/rules-and-reasons.md"), re.M))),
        ]:
            with self.subTest(label=label):
                self.assertEqual([int(n) for n in re.findall(pattern, readme)], [actual])

    def test_examples_follow_stage_documents(self):
        for stage, example in [("01-planning", "01-planning/stage-gate"), ("02-design", "02-design/design-notes"),
                               ("03-backend", "03-backend/data-and-privacy"), ("04-development", "04-development/work-rules")]:
            with self.subTest(stage=stage):
                self.assertEqual(boxes(f"examples/youth-center/{example}.md"), boxes(f"docs/process/{stage}.md"))

    def test_example_output_is_real(self):
        section = stage_gate.read_section(read("examples/youth-center/01-planning/stage-gate.md"), "나가는 조건")
        done = [m for m in map(stage_gate.BOX.match, section) if m and m.group(1) != " "]
        self.assertIn(f"나가는 조건: {len(done)}/{boxes('examples/youth-center/01-planning/stage-gate.md')} 끝남",
                      read("examples/README.md"))

    def test_accessibility_items(self):
        rows = re.findall(r"^\| [5-8]\.\d+\.\d+ ", read("templates/accessibility-checklist.md"), re.M)
        self.assertEqual(len(rows), 33)

    def test_security_areas(self):
        rows = re.findall(r"^\| V(\d+) \|", read("templates/security-checklist.md"), re.M)
        self.assertEqual([int(n) for n in rows], list(range(1, 18)))
        known = set(re.findall(r"^\| ([SMABN]\d+) \|", read("templates/security-checklist.md") + read("templates/feature-checklist.md"), re.M))
        section = read("templates/security-checklist.md").split("## 빠진 영역 찾기")[1].split("## 진행 기록")[0]
        used = set(re.findall(r"(?<![A-Z])[SMABN]\d+", section))
        self.assertTrue(used)
        self.assertEqual(used - known, set(), "점검표에 없는 번호를 가리킴")

    def test_evals_match_skills(self):
        skills = {os.path.basename(os.path.dirname(p)) for p in find("skills/*/SKILL.md")}
        for path in find("evals/*/prompt.md"):
            case = os.path.basename(os.path.dirname(path))
            with self.subTest(case=case):
                self.assertIn(f"name: {case}\n", read(path))
                graders = find(f"evals/{case}/graders/*.md")
                self.assertEqual(len(graders), 1)
                text = read(graders[0])
                pattern = re.search(r"^input_match: '(.*)'$", text, re.M).group(1)
                hit = {s for s in skills if re.search(pattern, json.dumps({"skill": f"public-web-playbook:{s}"}))}
                if case.startswith("not-"):
                    self.assertEqual(hit, skills, "새 스킬이 반대 사례에서 빠짐")
                    self.assertIn("\nmin: 0\nmax: 0\n", text)
                else:
                    self.assertEqual(hit, {case.rsplit("-", 1)[0]})

    def test_actions_are_pinned(self):
        for path in find(".github/workflows/*.yml") + find("harness/ci/*.yml"):
            for ref in re.findall(r"uses:\s*(\S+)", read(path)):
                with self.subTest(file=path, action=ref):
                    self.assertRegex(ref, r"@[0-9a-f]{40}$")

    def test_version(self):
        version = json.loads(read(".claude-plugin/plugin.json"))["version"]
        self.assertIn(f"현재 {version}입니다", read("README.md"))
        self.assertEqual(re.search(r"^## (\d+\.\d+\.\d+)", read("CHANGELOG.md"), re.M).group(1), version)


if __name__ == "__main__":
    unittest.main()
