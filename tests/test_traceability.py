"""만들 것 번호 추적 검사의 시험. 잡아야 할 것, 통과시켜야 할 것, 못 봤을 때 통과라고 하지 않는지."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "harness", "scripts"))

import check_traceability  # noqa: E402

CHARTER = """| # | 누가 무엇을 | 우선순위 |
| --- | --- | --- |
| F1 | 걸러 보기 | 필수 |
| F2 | 글 올리기 | **필수** |
| F3 | 검색 | 있으면 좋음 |
| F4 | 알림 | 다음에 |
"""


def screens(*rows):
    return "| 화면 | 이름 | 관련 기능(F) |\n| --- | --- | --- |\n" + "".join(f"| {a} | x | {b} |\n" for a, b in rows)


def qa(*rows):
    return "| # | 기능(F) | 결과 |\n| --- | --- | --- |\n" + "".join(f"| {a} | {b} | |\n" for a, b in rows)


class Traceability(unittest.TestCase):
    def run_with(self, charter, screen=None, scenario=None):
        with tempfile.TemporaryDirectory() as tmp:
            argv = []
            for flag, text in (("--charter", charter), ("--screens", screen), ("--qa", scenario)):
                if text is None:
                    continue
                path = os.path.join(tmp, flag.strip("-") + ".md")
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(text)
                argv += [flag, path]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = check_traceability.main(argv)
            return code, out.getvalue()

    def test_all_linked(self):
        code, out = self.run_with(CHARTER, screens(("P1", "F1·F2"), ("P2", "F3")),
                                  qa(("T1", "F1 걸러 보기"), ("T2", "F1"), ("T3", "F2~F3"), ("T4", "F2")))
        self.assertEqual(code, 0, out)
        self.assertIn("빠진 곳 0건, 알림 0건", out)

    def test_missing_required(self):
        code, out = self.run_with(CHARTER, screens(("P1", "F1"), ("P2", "F3")), qa(("T1", "F2"), ("T2", "F2")))
        self.assertEqual(code, 1)
        self.assertIn("F2(필수): 화면 없음", out)
        self.assertIn("F1(필수): 시나리오 없음", out)

    def test_optional_is_only_a_note(self):
        code, out = self.run_with(CHARTER, screens(("P1", "F1, F2")))
        self.assertEqual(code, 0)
        self.assertIn("알림 F3(있으면 좋음): 화면 없음", out)

    def test_unknown_later_and_bare_screens(self):
        code, out = self.run_with(CHARTER, screens(("P1", "F1 F2"), ("P2", "F9"), ("P3", "F4"), ("P4", "—")))
        self.assertEqual(code, 1)
        for text in ["F9: 정의서에 없는 번호", "F4(다음에)", "P4: 만들 것 번호가 없는 화면"]:
            self.assertIn(text, out)

    def test_number_in_prose_or_code_does_not_count(self):
        text = screens(("P1", "F1")) + "\nF2는 아직 화면이 없습니다.\n\n```\n" + screens(("P2", "F2")) + "```\n"
        code, out = self.run_with(CHARTER, text)
        self.assertEqual(code, 1)
        self.assertIn("F2(필수): 화면 없음", out)

    def test_range_needs_f_on_both_sides(self):
        self.assertEqual(check_traceability.ids("F1~F3"), {1, 2, 3})
        self.assertEqual(check_traceability.ids("F1 - 3건 올리기"), {1})
        self.assertEqual(check_traceability.ids("PDF2 내려받기"), set())

    def test_similar_numbers(self):
        code, out = self.run_with(CHARTER, screens(("P1", "F1"), ("P2", "F20")))
        self.assertIn("F2(필수): 화면 없음", out)
        self.assertEqual(code, 1)

    def test_cannot_tell_is_not_a_pass(self):
        good = screens(("P1", "F1~F2"))
        for name, charter, screen in [
            ("표 없음", "# 정의서\n", good),
            ("우선순위 칸 없음", "| # | 무엇 |\n| --- | --- |\n| F1 | x |\n", good),
            ("우선순위 빈칸", "| # | 우선순위 |\n| --- | --- |\n| F1 | |\n", good),
            ("고르지 않은 양식", "| # | 우선순위 |\n| --- | --- |\n| F1 | <있으면 좋음 / 다음에> |\n", good),
            ("같은 번호 두 번", CHARTER + "| F1 | 또 | 필수 |\n", good),
            ("화면 표 없음", CHARTER, "# 화면\n\nF1 F2\n"),
            ("닫지 않은 코드 묶음", CHARTER, good + "\n```\n"),
            ("맞춰 볼 문서 없음", CHARTER, None),
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.run_with(charter, screen)[0], 2)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_traceability.main(["--charter", "없는-파일.md", "--screens", "없는-파일.md"]), 2)

    def test_example_and_templates(self):
        base = os.path.join(ROOT, "examples", "youth-center")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_traceability.main(["--charter", os.path.join(base, "01-planning", "project-charter.md"),
                                            "--screens", os.path.join(base, "02-design", "design-notes.md")])
        self.assertEqual(code, 0, out.getvalue())
        with open(os.path.join(base, "02-design", "design-notes.md"), encoding="utf-8") as fh:
            self.assertIn(out.getvalue().strip(), fh.read(), "예시에 적힌 출력이 실제와 다름")
        for name in ("screen-spec.md", "qa-checklist.md"):  # 양식의 머리글을 바꾸면 검사가 못 읽는다
            check_traceability.read_links([os.path.join(ROOT, "templates", name)])


if __name__ == "__main__":
    unittest.main()
