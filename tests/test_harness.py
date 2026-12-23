"""하네스 스크립트 시험. 표준 라이브러리만 씀: python3 -m unittest discover -s tests

여기 적힌 비밀번호·전화번호·메일은 모두 시험용으로 지어낸 값이다.
"""
import contextlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "harness", "scripts")
sys.path.insert(0, SCRIPTS)

import check_doc_freshness  # noqa: E402
import check_page_complete  # noqa: E402
import check_public_safety  # noqa: E402
import check_retention  # noqa: E402
import ci_budget  # noqa: E402
import stage_gate  # noqa: E402
import sync_agent_rules  # noqa: E402
import workspace_guard  # noqa: E402

SAFE_MAIL = "dev@users.noreply.github.com"


def run_main(module, *argv):
    """(끝날 때의 값, 출력)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = module.main(list(argv))
    return code, out.getvalue()


class TempDir(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)

    def write(self, name, content):
        path = os.path.join(self.dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def git(self, *args, author=SAFE_MAIL, check=True):
        env = dict(os.environ, GIT_AUTHOR_NAME="dev", GIT_COMMITTER_NAME="dev",
                   GIT_AUTHOR_EMAIL=author, GIT_COMMITTER_EMAIL=SAFE_MAIL)
        return subprocess.run(["git", "-C", self.dir, "-c", "commit.gpgsign=false", *args],
                              check=check, capture_output=True, text=True, env=env)

    def init_repo(self, branch="main"):
        self.git("init", "-q", "-b", branch)
        self.git("config", "user.email", SAFE_MAIL)
        self.git("config", "user.name", "dev")

    def script(self, name, *args, cwd=None):
        res = subprocess.run([sys.executable, os.path.join(SCRIPTS, name), *args], cwd=cwd or self.dir,
                             capture_output=True, text=True)
        return res.returncode, res.stdout


class PublicSafetyLines(unittest.TestCase):
    def test_finds(self):
        for kind, line, ext in [
            ("비밀번호 대입", "password=Sup3rS3cret!", ".md"),
            ("비밀번호 대입", "DB_PASSWORD=Sup3rS3cret!", ""),
            ("비밀번호 대입", "  POSTGRES_PASSWORD: Sup3rS3cret", ".yml"),
            ("비밀번호 대입", "client_secret=a1b2c3d4e5", ".properties"),
            ("비밀번호 대입", '"password": "Sup3rS3cret"', ".json"),
            ("비밀번호 대입", 'const dbPassword = "Sup3rS3cret";', ".js"),
            ("비밀번호 대입", "비밀번호: Sup3rS3cret", ".md"),
            ("주소 속 비밀번호", "postgres://app:Sup3rS3cret@db:5432/app", ".md"),
            ("결제 서비스 키", "sk_live_" + "a1b2c3d4e5f6", ".md"),
            ("Google API 키", "AIza" + "B" * 35, ".md"),
            ("비밀키 블록", "-----BEGIN PGP PRIVATE KEY BLOCK-----", ".md"),
            ("휴대전화 번호", "010-1234-5678로 전화", ".md"),
            ("휴대전화 번호", "전화010 1234 5678", ".md"),
            ("휴대전화 번호", "+82 10-1234-5678", ".md"),
            ("일반전화 번호", "문의 02-123-4567", ".md"),
            ("IPv4 주소", "8.8.8.8로 접속", ".md"),
            ("IPv4 주소", "서버는 8.8.8.8.", ".md"),
            ("이메일", "someone@company.co.kr으로 연락", ".md"),
            ("주민·외국인등록번호 모양", "900101-1234567번", ".md"),
            ("주민·외국인등록번호 모양", "900101-5234567", ".md"),
            ("주민·외국인등록번호 모양", "9001011234568", ".csv"),
            ("주민·외국인등록번호 모양", "주민번호 9001011234567", ".csv"),
            ("비밀번호 대입", "DB_PASSWORD_ADMIN=Sup3rS3cret", ".env"),
            ("비밀번호 대입", "API_KEY_ANDROID=Sup3rS3cret", ".env"),
            ("비밀번호 대입", "SECRET_FORMS=Sup3rS3cret", ".env"),
            ("비밀번호 대입", "DB_PASSWORD=Sup(3r[S3cret", ".env"),
            ("비밀번호 대입", "DB_PASSWORD=$Sup3rS3cret!", ".env"),
            ("비밀번호 대입", "DB_PASSWORD=1234", ".env"),
            ("비밀번호 대입", "pw: Sup3rS3cret", ".md"),
            ("비밀번호 대입", "- ID/PW: admin / Sup3rS3cret", ".md"),
            ("비밀번호 대입", "아이디/비밀번호: admin / Sup3rS3cret", ".md"),
            ("비밀번호 대입", "패스워드: Sup3rS3cret", ".md"),
            ("비밀번호 대입", "비번: `Sup3rS3cret`", ".md"),
            ("비밀번호 대입", "비밀번호(초기): Sup3rS3cret", ".md"),
            ("비밀번호 대입", "| 관리자 비밀번호 | Sup3rS3cret |", ".md"),
            ("비밀번호 대입", "<password>Sup3rS3cret</password>", ".xml"),
            ("비밀번호 대입", "define('DB_PASSWORD', 'Sup3rS3cret');", ".php"),
            ("비밀번호 대입", "mysql -uroot -pSup3rS3cret app", ".sh"),
            ("비밀번호 대입", "Authorization: Bearer a1b2c3d4e5f6a7b8c9d0", ".md"),
            ("비밀번호 대입", "//registry.npmjs.org/:_authToken=a1b2c3d4-e5f6", ""),
            ("npm 토큰", "npm_" + "a1B2c3D4e5" * 4, ".md"),
        ]:
            with self.subTest(line=line):
                self.assertIn(kind, check_public_safety.scan_line(line, ext))

    def test_ignores(self):
        for line, ext in [
            ("예시 192.0.2.10, 10.0.0.1, 127.0.0.1, 버전 1.2.3", ".md"),
            ("java version 11.0.21.9", ".md"),
            ("메일 admin@example.com, a@sub.example.org, b@corp.test", ".md"),
            ("password=<운영 비밀번호>", ".md"),
            ("password=$DB_PASSWORD", ".sh"),
            ("password: ${DB_PASSWORD}", ".yml"),
            ("token: ${{ github.token }}", ".yml"),
            ("비밀번호: 운영 담당자가 새로 만듦", ".md"),
            ("interface A { token: string; password: string }", ".ts"),
            ("const password = process.env.DB_PASSWORD;", ".js"),
            ("String password = request.getPassword();", ".java"),
            ('api_key = os.environ["API_KEY"]', ".py"),
            ('"js-tokens": "^4.0.0"', ".json"),
            ('"password": "비밀번호를 입력하세요"', ".json"),
            ("password-min-length: 1000000", ".yml"),
            ("password_hash = #{passwordHash}, password_issued_at = CURRENT_TIMESTAMP", ".xml"),
            ('<input autocomplete="new-password" data-token="csrf-token">', ".html"),
            ("password_encryption = scram-sha-256", ".conf"),
            ("Mozilla/5.0 Chrome/131.8.7.6 Safari/537.36", ".md"),
            ("git@github.com:org/repo.git", ".md"),
            ("logo@2x.png", ".html"),
            ('"createdAt": 1704103456789', ".json"),
            ("orderNo=1801024567890", ".md"),
            ("## 4.1.2.3 관리자 화면", ".md"),
            ("지침 4.1.2.3항 참고", ".md"),
            ("extendedKeyUsage 2.5.29.15", ".conf"),
            ("max_tokens: 1000000", ".yml"),
            ("비밀번호: 8자 이상", ".md"),
            ("암호: AES-256", ".md"),
            ("| password | VARCHAR(60) | 관리자 비밀번호(해시) |", ".md"),
            ("| 비밀번호 저장 | bcrypt |", ".md"),
            ("| 비밀번호 변경 주기 | 90days |", ".md"),
            ("DB_PASSWORD=$DB_PASSWORD", ".env"),
            ("password: getPassword()", ".yml"),
            ("//registry.npmjs.org/:_authToken=${NPM_TOKEN}", ""),
            ("<password>${env.DB_PASSWORD}</password>", ".xml"),
            ("Authorization: Bearer <발급받은 토큰>", ".md"),
            ("mysql -u root -p app", ".sh"),
            ('mysql -uroot -p"$DB_PASSWORD" app', ".sh"),
            ("mysql -uroot -p$DB_PASSWORD app", ".sh"),
            ("password=Sup3rS3cret!  # public-safety: ignore", ".md"),
        ]:
            with self.subTest(line=line):
                self.assertEqual(check_public_safety.scan_line(line, ext), [])


class PublicSafetySpeed(unittest.TestCase):
    def test_long_lines(self):
        """한 줄로 압축한 파일에서도 멈추지 않는다(예전에는 줄 길이의 제곱으로 느려짐)."""
        for text in ("token", "password-", "a.b-c@", "1.2.3.", "abc123XYZ+/", "token = "):
            with self.subTest(text=text):
                started = time.monotonic()
                check_public_safety.scan_line(text * 20000)
                self.assertLess(time.monotonic() - started, 3)


class PublicSafetyFiles(TempDir):
    def check(self, *args, cwd=None):
        return self.script("check_public_safety.py", *args, cwd=cwd)

    def test_every_text_file_is_read(self):
        for name in ("a.tsx", "a.csv", "a.log", "Dockerfile", "a.gradle", "메모.md"):
            with self.subTest(name=name):
                path = self.write(name, "연락 010-1234-5678")
                self.assertEqual(self.check(path)[0], 1)

    def test_secret_file_names(self):
        for name in (".env.production", "server.pem", "conf/app.key"):
            with self.subTest(name=name):
                self.assertEqual(self.check(self.write(name, "x"))[0], 1)
        self.assertEqual(self.check(self.write(".npmrc", "engine-strict=true\n"))[0], 0)
        self.assertEqual(self.check(self.write(".env.example", "KEY=<값>"))[0], 0)

    def test_allow_name_only(self):
        """이름만 허용한 파일에 나중에 비밀값이 들어가면 찾는다."""
        self.init_repo()
        self.write(".public-safety-allow", "name:.env.development  # 비밀값 없음\n")
        for text, code in (("API_URL=/api\n", 0), ("DB_PASSWORD=Sup3rS3cret\n", 1)):
            self.write(".env.development", text)
            self.assertEqual(self.check("--no-commits")[0], code)

    def test_office_phone_is_only_a_notice(self):
        code, out = self.check(self.write("a.md", "문의 02-123-4567"))
        self.assertEqual(code, 0)
        self.assertIn("알림: 일반전화 번호 1곳", out)

    def test_ignored_folder_and_submodule(self):
        self.init_repo()
        self.write(".gitignore", "dist/\n")
        self.write("docs/a.md", "하나")
        self.write("dist/app.js", 'const dbPassword = "Sup3rS3cret";')
        self.git("add", "-A")
        self.assertEqual(self.check("--no-commits")[0], 0)
        self.assertEqual(self.check("--no-commits", "docs", "dist")[0], 1)
        os.makedirs(os.path.join(self.dir, "empty"))
        self.assertEqual(self.check("--no-commits", "docs", "empty")[0], 2)
        sub = os.path.join(self.dir, "sub")
        subprocess.run(["git", "init", "-q", sub], check=True)
        subprocess.run(["git", "-C", sub, "-c", "user.name=dev", "-c", "user.email=" + SAFE_MAIL, "-c", "commit.gpgsign=false",
                        "commit", "-q", "--allow-empty", "-m", "x"], check=True)
        self.git("add", "sub")
        self.assertIn("sub", self.check("--no-commits")[1])

    def test_encodings_and_unreadable(self):
        self.assertEqual(self.check(self.write("cp949.txt", "전화 010-1234-5678".encode("cp949")))[0], 1)
        self.assertEqual(self.check(self.write("utf16.txt", "전화 010-1234-5678".encode("utf-16")))[0], 1)
        code, out = self.check(self.write("logo.bin", b"\x89PNG\0\0"))
        self.assertEqual(code, 0)
        self.assertIn("내용을 보지 못한 파일 1개", out)

    def test_nothing_checked_is_not_a_pass(self):
        self.assertEqual(self.check("no-such-dir")[0], 2)
        empty = os.path.join(self.dir, "empty")
        os.makedirs(empty)
        self.assertEqual(self.check(empty)[0], 2)

    def test_subfolder_checks_whole_repo_and_allow_list(self):
        self.init_repo()
        self.write("README.md", "첫 줄\n연락 010-1234-5678\n")
        self.write("src/a.md", "괜찮음")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.assertEqual(self.check(cwd=os.path.join(self.dir, "src"))[0], 1)
        for allow, code in (("README.md:2", 0), ("README.md", 0), ("README.md:1", 1), (".", 1), ("READ", 1)):
            with self.subTest(allow=allow):
                self.write(".public-safety-allow", allow + "\n")
                self.assertEqual(self.check()[0], code)

    def test_deleted_but_tracked_file(self):
        self.init_repo()
        self.write("a.md", "하나")
        self.write("b.md", "둘")
        self.git("add", "-A")
        os.unlink(os.path.join(self.dir, "a.md"))
        self.assertEqual(self.check()[0], 0)

    def test_history(self):
        self.init_repo()
        self.write("a.md", "password=Sup3rS3cret!\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.write("a.md", "지움\n")
        self.git("commit", "-q", "-am", "clean")
        code, out = self.check()
        self.assertEqual(code, 0)
        self.assertIn("--history", out)
        code, out = self.check("--history")
        self.assertEqual(code, 1)
        self.assertNotIn("Sup3r", out)

    def history(self, name, data, setup=None):
        """파일을 한 번 넣었다가 지운 뒤 지난 기록에서 찾은 것."""
        self.init_repo()
        for other, text in (setup or {"a.md": "하나\n"}).items():
            self.write(other, text)
        path = self.write(name, data)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        os.unlink(path)
        self.git("commit", "-q", "-am", "clean")
        return self.check("--history")

    def test_history_key_file_name(self):
        self.assertEqual(self.history("비밀 키/k.p12", b"\0\1\2")[0], 1)

    def test_history_utf16(self):
        self.assertEqual(self.history("memo.txt", "전화 010-1234-5678".encode("utf-16"))[0], 1)

    def test_history_diff_turned_off(self):
        self.assertEqual(self.history("memo.txt", "전화 010-1234-5678", {".gitattributes": "memo.txt -diff\n"})[0], 1)

    def test_history_image_is_listed(self):
        code, out = self.history("logo.png", b"\x89PNG\0\0")
        self.assertEqual(code, 0)
        self.assertIn("지난 커밋의 logo.png", out)

    def test_history_merge_commit(self):
        self.init_repo()
        self.write("a.md", "하나\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.git("checkout", "-q", "-b", "side")
        self.write("a.md", "둘\n")
        self.git("commit", "-q", "-am", "side")
        self.git("checkout", "-q", "main")
        self.write("a.md", "셋\n")
        self.git("commit", "-q", "-am", "main")
        self.git("merge", "side", check=False)
        self.write("a.md", "password=Sup3rS3cret!\n")
        self.git("commit", "-q", "-am", "merge")
        self.write("a.md", "넷\n")
        self.git("commit", "-q", "-am", "clean")
        self.assertEqual(self.check("--history")[0], 1)

    def test_git_that_does_not_answer_is_not_a_pass(self):
        self.init_repo()
        self.write("a.md", "password=Sup3rS3cret!\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.write("a.md", "지움\n")
        self.git("commit", "-q", "-am", "clean")
        with unittest.mock.patch.dict(os.environ, GIT_TEST_ASSUME_DIFFERENT_OWNER="1",
                                      GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull):
            self.assertEqual(self.check("--history")[0], 2)  # 폴더 소유자가 다르면 git 이 거부함
        blob = self.git("rev-parse", "HEAD~1:a.md").stdout.strip()
        path = os.path.join(self.dir, ".git", "objects", blob[:2], blob[2:])
        os.chmod(path, 0o600)
        os.unlink(path)
        self.assertEqual(self.check("--history")[0], 2)

    def test_commit_emails(self):
        self.init_repo()
        self.git("commit", "-q", "--allow-empty", "-m", "ok")
        self.assertEqual(check_public_safety.scan_commits(self.dir), [])
        self.git("commit", "-q", "--allow-empty", "-m", "bad", author="dev@corp.test")
        self.assertEqual([k for _, _, k in check_public_safety.scan_commits(self.dir)], ["작성자 메일이 noreply 아님"])
        self.git("config", "user.email", "dev@corp.test")
        self.assertEqual(check_public_safety.scan_commits(self.dir)[0][0], "git 설정")

    def test_shallow_clone_is_reported(self):
        self.init_repo()
        for n in range(2):
            self.git("commit", "-q", "--allow-empty", "-m", str(n))
        clone = os.path.join(self.dir, "clone")
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://" + self.dir, clone], check=True, capture_output=True)
        self.assertIn("얕은 복제", [ref for _, ref, _ in check_public_safety.scan_commits(clone)])


class PreCommit(TempDir):
    def setUp(self):
        super().setUp()
        self.init_repo()
        shutil.copytree(os.path.join(ROOT, "harness"), os.path.join(self.dir, "harness"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        self.write(".gitignore", "harness/\n")
        self.git("config", "core.hooksPath", "harness/git-hooks")

    def commit(self, **kw):
        return self.git("commit", "-q", "-m", "x", check=False, **kw).returncode

    def test_checks_staged_content_not_work_folder(self):
        self.write("a.md", "password=Sup3rS3cret!\n")
        self.git("add", "a.md")
        self.write("a.md", "작업 폴더에서만 지움\n")
        self.assertNotEqual(self.commit(), 0)
        self.git("add", "a.md")
        self.write("memo.txt", "password=Sup3rS3cret!\n")  # 커밋에 안 들어가는 파일
        self.assertEqual(self.commit(), 0)

    def test_author_email(self):
        self.write("a.md", "하나\n")
        self.git("add", "a.md")
        self.assertNotEqual(self.commit(author="kim@corp.test"), 0)
        self.git("config", "publicsafety.checkEmail", "false")
        self.assertEqual(self.commit(author="kim@corp.test"), 0)

    def test_old_commit_email_does_not_block_new_commit(self):
        self.git("commit", "-q", "--no-verify", "--allow-empty", "-m", "old", author="kim@corp.test")
        self.write("한글 이름.md", "하나\n")
        self.git("add", "-A")
        self.assertEqual(self.commit(), 0)


class DocFreshness(TempDir):
    def run_on(self, text, *args):
        path = self.write("a.md", text)
        return run_main(check_doc_freshness, path, "--today", "2027-01-10", *args)[0]

    def test_age(self):
        self.assertEqual(self.run_on("# 문서\n\n> 마지막 대조일: 2026-12-21\n"), 0)
        self.assertEqual(self.run_on("> **확인일: 2026-12-21.** 설명"), 0)
        self.assertEqual(self.run_on("> 마지막 대조일: 2026-01-01\n"), 1)
        self.assertEqual(self.run_on("> 마지막 대조일: 2026-01-01\n", "--warn"), 0)
        self.assertEqual(self.run_on("# 대조일 없음\n"), 0)
        self.assertEqual(self.run_on("# 대조일 없음\n", "--require"), 1)

    def test_bad_dates_are_not_a_pass(self):
        for value in ("2062-12-21", "YYYY-MM-DD", "2020.01.05", "2020-1-5", "2026-02-31"):
            with self.subTest(value=value):
                self.assertEqual(self.run_on(f"> 마지막 대조일: {value}\n"), 1)

    def test_only_line_start_counts(self):
        self.assertEqual(self.run_on("이전 확인일: 2027-01-01\n\n> 마지막 대조일: 2020-01-01\n"), 1)
        self.assertEqual(self.run_on("맨 위에 \"마지막 대조일: 2020-01-01\"처럼 적는다\n"), 0)
        self.assertEqual(self.run_on("글" * 4000 + "\n\n> 마지막 대조일: 2020-01-01\n"), 1)

    def test_mark_in_a_quoted_line(self):
        self.assertEqual(self.run_on("> 작성 기획팀 | 마지막 대조일: 2020-01-01\n"), 1)
        self.assertEqual(self.run_on("> 작성 기획팀 · **마지막 대조일: 2027-01-01**\n", "--require"), 0)

    def test_nothing_checked_is_not_a_pass(self):
        self.assertEqual(run_main(check_doc_freshness, "no-such.md", "--warn")[0], 2)
        self.assertEqual(run_main(check_doc_freshness, self.dir)[0], 2)


class CiBudget(unittest.TestCase):
    def test_estimate(self):
        self.assertEqual(ci_budget.estimate(8, 2, 4), 8 * 2 * 4 * 22)
        self.assertEqual(ci_budget.estimate(8, 2, 0.4), 8 * 2 * 1 * 22)  # 1분 단위로 올림
        self.assertEqual(ci_budget.estimate(8, 2, 4, runner="macos"), 8 * 2 * 4 * 22 * 10)
        self.assertLess(ci_budget.estimate(8, 2, 4, docs_share=0.5, docs_minutes=1), ci_budget.estimate(8, 2, 4))

    def test_verdict(self):
        self.assertEqual(run_main(ci_budget, "--prs-per-day", "2", "--minutes", "3")[0], 0)
        self.assertEqual(run_main(ci_budget, "--prs-per-day", "20", "--minutes", "8")[0], 1)
        self.assertEqual(run_main(ci_budget, "--prs-per-day", "2", "--minutes", "3", "--free", "0")[0], 1)

    def test_impossible_numbers(self):
        for extra in (["--docs-share", "30", "--docs-minutes", "1"], ["--main-runs-per-day", "-5"]):
            with self.subTest(extra=extra), self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                run_main(ci_budget, "--prs-per-day", "2", "--minutes", "3", *extra)


class RetentionPeriods(unittest.TestCase):
    def test_policy_text(self):
        for text, days in [("3년", 1095), ("1년 6개월", 545), ("12개월", 365), ("1년(12개월)", 365), ("365일(1년)", 365),
                           ("3개월간", 90), ("2026년 1월 1일부터 1년", 365), ("탈퇴 후 30일", 30), ("회원 탈퇴 시까지", None),
                           ("3년(2026년 개정)", 1095), ("3년(전자상거래법)", 1095), ("1,095일", 1095)]:
            with self.subTest(text=text):
                self.assertEqual(check_retention.ko_days(text), days)
        for text in ("1년 또는 3년", "1년(관련 법령에 따라 3년)", "1~3년", "1년~3년", "1.5년"):
            with self.subTest(text=text), self.assertRaises(check_retention.Unclear):
                check_retention.ko_days(text)

    def test_config_values(self):
        for value, unit, days in [("P30D", "days", 30), ("P1Y", "days", 365), ("6", "months", 180), ("12", "months", 365),
                                  ("2y", "days", 730), ("30m", "days", None), ("${X}", "days", None)]:
            with self.subTest(value=value):
                self.assertEqual(check_retention.config_days(value, unit), days)


class RetentionCompare(TempDir):
    def compare(self, policy, config, name="app.properties", **item):
        self.write("policy.md", policy)
        self.write(name, config)
        spec = {"policy": "policy.md", "items": [{"name": "접속기록", "policy_row": "접속기록", "config": name, "key": "log.days", **item}]}
        return run_main(check_retention, self.write("map.json", json.dumps(spec)))

    TABLE = "| 항목 | 설명 | 보관 기간 |\n| --- | --- | --- |\n"

    def test_same_and_different(self):
        policy = self.TABLE + "| **접속기록** | 최근 3년 통계 | 1년 |\n"
        self.assertEqual(self.compare(policy, "log.days=365")[0], 0)
        self.assertEqual(self.compare(policy, "log.days=12", unit="months")[0], 0)
        self.assertEqual(self.compare(policy, "log.days=1095")[0], 1)
        self.assertEqual(self.compare(policy, "log:\n  days: 365\n", name="app.yml")[0], 0)

    def test_same_row_in_another_table(self):
        policy = "| 항목 | 수집 항목 |\n| --- | --- |\n| 접속기록 | IP |\n\n" + self.TABLE + "| 접속기록 | | 1년 |\n"
        self.assertEqual(self.compare(policy, "log.days=365")[0], 0)
        self.assertEqual(self.compare(policy, "log.days=365", policy_column="보관 기간")[0], 0)
        self.assertEqual(self.compare(policy, "log.days=30")[0], 1)

    def test_unclear_is_not_a_pass(self):
        for reason, policy, config, name in [
            ("이름이 비슷할 뿐인 행", self.TABLE + "| 접속기록 통계 | | 1년 |\n", "log.days=365", "app.properties"),
            ("같은 행이 둘", self.TABLE + "| 접속기록 | | 1년 |\n| 접속기록 | | 2년 |\n", "log.days=365", "app.properties"),
            ("기간 칸이 없음", "| 항목 | 설명 |\n| --- | --- |\n| 접속기록 | 1년 |\n", "log.days=365", "app.properties"),
            ("프로필마다 다른 값", self.TABLE + "| 접속기록 | | 1년 |\n", "log:\n  days: 1095\n---\nlog:\n  days: 365\n", "app.yml"),
            ("설정에 없음", self.TABLE + "| 접속기록 | | 1년 |\n", "other=1", "app.properties"),
        ]:
            with self.subTest(reason=reason):
                code, out = self.compare(policy, config, name)
                self.assertEqual(code, 1)
                self.assertIn("확인 필요", out)

    def test_empty_map(self):
        path = self.write("map.json", json.dumps({"policy": "policy.md", "items": []}))
        self.assertEqual(run_main(check_retention, path)[0], 2)

    def test_shipped_template_has_one_period_column(self):
        tables = check_retention.tables(os.path.join(ROOT, "templates", "data-and-permissions.md"))
        header = next(t[0] for t in tables if t[0][0] == "항목")
        self.assertEqual([header[i] for i in check_retention.period_columns(header)], ["보관 기간"])


class SyncAgentRules(TempDir):
    def test_sync_and_check(self):
        src, dst = self.write("CLAUDE.md", "# 규칙\n- 하나\n"), os.path.join(self.dir, "AGENTS.md")
        sync = lambda *a: run_main(sync_agent_rules, "--src", src, "--dst", dst, *a)[0]
        self.assertEqual(sync("--check"), 1)
        self.assertEqual(sync(), 0)
        self.assertEqual(sync("--check"), 0)
        self.write("CLAUDE.md", "# 규칙\n- 하나\n- 둘\n")
        self.assertEqual(sync("--check"), 1)
        self.assertEqual(sync(), 0)

    def test_does_not_overwrite_hand_written_or_source(self):
        src, dst = self.write("CLAUDE.md", "# 규칙\n"), self.write("AGENTS.md", "손으로 쓴 규칙\n")
        self.assertEqual(run_main(sync_agent_rules, "--src", src, "--dst", dst)[0], 1)
        with open(dst, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "손으로 쓴 규칙\n")
        self.assertEqual(run_main(sync_agent_rules, "--src", src, "--dst", dst, "--force")[0], 0)
        link = os.path.join(self.dir, "LINK.md")
        os.symlink(src, link)
        self.assertEqual(run_main(sync_agent_rules, "--src", src, "--dst", link)[0], 0)
        with open(src, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "# 규칙\n")


class StageGate(TempDir):
    def gate(self, body):
        return run_main(stage_gate, self.write("a.md", "# 단계\n## 나가는 조건\n" + body))[0]

    def test_counts(self):
        self.assertEqual(self.gate("- [x] 하나\n- [ ] 둘\n## 점검 목록\n- [ ] 셋\n"), 1)
        self.assertEqual(self.gate("- [x] 하나\n- [X] 둘\n## 점검 목록\n- [ ] 셋\n"), 0)
        self.assertEqual(self.gate("* [x] 하나\n* [ ] 둘\n"), 1)
        self.assertEqual(self.gate("1. [ ] 하나\n- [x] 둘\n"), 1)
        self.assertEqual(self.gate("- [x] 하나\n> - [ ] 인용\n"), 1)

    def test_cannot_tell_is_not_a_pass(self):
        self.assertEqual(self.gate("체크박스 없음\n"), 2)
        self.assertEqual(self.gate("- [x] 하나\n- [] 둘\n"), 2)
        self.assertEqual(self.gate("- [x] 하나\n- [v] 둘\n"), 2)
        self.assertEqual(run_main(stage_gate, self.write("b.md", "# 제목 없음\n"))[0], 2)
        self.assertEqual(run_main(stage_gate, "no-such.md")[0], 2)

    def test_code_block_and_repeated_heading(self):
        self.assertEqual(self.gate("- [x] 하나\n```sh\n# 확인 명령\n- [ ] 예시\n```\n- [x] 둘\n"), 0)
        self.assertEqual(self.gate("- [x] 하나\n```sh\n# 확인 명령\n```\n- [ ] 운영 백업 확인\n"), 1)
        self.assertEqual(self.gate("- [x] 하나\n```확인``` 뒤에 할 일\n- [ ] 운영 백업 확인\n"), 1)
        self.assertEqual(self.gate("- [x] 하나\n```sh\n닫지 않음\n- [ ] 운영 백업 확인\n"), 2)
        self.assertEqual(self.gate("- [x] 하나\n````md\n```sh\n- [ ] 예시\n```\n````\n- [x] 둘\n"), 0)
        self.assertEqual(self.gate("- [x] 하나\n## 다른 절\n## 나가는 조건\n- [ ] 둘\n"), 1)
        self.assertEqual(self.gate("- [x] 하나 [링크](a.md)\n- [1](b.md) 참고\n"), 0)


class StageGateWorkflow(TempDir):
    """harness/ci/stage-gate.yml 의 run 부분을 그대로 돌려 본다."""

    def setUp(self):
        super().setUp()
        with open(os.path.join(ROOT, "harness", "ci", "stage-gate.yml"), encoding="utf-8") as fh:
            block = fh.read().split("        run: |\n", 1)[1]
        self.step = re.sub(r"^ {10}", "", block, flags=re.M)
        shutil.copytree(SCRIPTS, os.path.join(self.dir, "harness", "scripts"), ignore=shutil.ignore_patterns("__pycache__"))
        self.init_repo()
        self.write("docs/stages/99-old.md", "옛 문서\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()

    def gate(self, files, delete=()):
        for name, text in files.items():
            self.write("docs/stages/" + name, text)
        for name in delete:
            os.unlink(os.path.join(self.dir, "docs/stages", name))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        env = dict(os.environ, BASE_SHA=self.base, STAGE_DIR="docs/stages")
        return subprocess.run(["bash", "-e", "-c", self.step], cwd=self.dir, env=env, capture_output=True).returncode

    DONE, LEFT = "## 나가는 조건\n- [x] 하나\n", "## 나가는 조건\n- [ ] 하나\n"

    def test_korean_name_is_checked(self):
        self.assertNotEqual(self.gate({"01-plan.md": self.DONE, "02 화면 설계.md": self.LEFT}), 0)

    def test_done_with_readme_and_deleted_file(self):
        self.assertEqual(self.gate({"02 화면 설계.md": self.DONE, "README.md": "목차\n"}, delete=["99-old.md"]), 0)

    def test_no_stage_document(self):
        self.assertNotEqual(self.gate({"README.md": "목차\n"}), 0)


class WorkspaceGuard(TempDir):
    def setUp(self):
        super().setUp()
        self.init_repo()
        self.conf = {"actors": {"me": {"root": self.dir, "allowed_paths": ["backend/"], "protected_branches": ["main"]}}}

    def problems(self, files=None):
        return " / ".join(workspace_guard.check(self.conf, "me", self.dir, files))

    def test_branch_and_area(self):
        self.assertIn("보호 브랜치", self.problems(["frontend/a.js"]))
        self.assertIn("구역 밖", self.problems(["frontend/a.js"]))
        self.git("checkout", "-q", "-b", "me/1-login")
        self.assertEqual(self.problems(["backend/A.java"]), "")
        self.assertIn("구역 밖", self.problems(["backend/../frontend/a.js"]))
        self.assertIn("파일이 없습니다", self.problems([]))

    def test_staged_files(self):
        self.write("frontend/a.js", "a\n" * 20)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.git("checkout", "-q", "-b", "me/1-login")
        self.assertIn("커밋할 파일이 없습니다", self.problems())
        self.write("backend/문서.md", "내 구역")
        self.git("add", "-A")
        self.assertEqual(self.problems(), "")
        self.git("mv", "frontend/a.js", "backend/a.js")  # 남의 구역 파일을 옮김
        self.assertIn("구역 밖", self.problems())

    def test_detached_head(self):
        self.write("backend/a.md", "a")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "first")
        self.git("checkout", "-q", "--detach")
        self.assertIn("detached", self.problems(["backend/a.md"]))

    def test_unreadable_config(self):
        for name, text in (("none.json", None), ("bad.json", "{")):
            if text is not None:
                self.write(name, text)
            with self.subTest(name=name), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(workspace_guard.main(["--config", os.path.join(self.dir, name), "--actor", "me"]), 2)


class Pages(http.server.BaseHTTPRequestHandler):
    BODIES = {"/": "<html>홈</html>", "/cut": "<html>중간에", "/login": "<html>로그인</html>",
              "/한글": "<html>한글 주소</html>", "/tail": "<html>끝</html>\n<!-- 1ms -->\n"}

    def do_GET(self):
        from urllib.parse import unquote
        path = unquote(self.path)
        if path == "/admin":
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
        elif path in ("/short", "/euckr"):
            body = "<html>예시 글</html>".encode("euc-kr")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=euc-kr")
            self.send_header("Content-Length", str(len(body) + (100 if path == "/short" else 0)))
            self.end_headers()
            self.wfile.write(body)
        elif path in self.BODIES:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(self.BODIES[path].encode("utf-8"))
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass


class PageComplete(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Pages)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def check(self, path, *forbid, **kw):
        return " ".join(check_page_complete.check(self.base + path, forbid, timeout=5, **kw))

    def test_pages(self):
        self.assertEqual(self.check("/"), "")
        self.assertEqual(self.check("/한글"), "")
        self.assertEqual(self.check("/tail"), "")
        self.assertIn("</html> 없음", self.check("/cut"))
        self.assertIn("404", self.check("/none"))
        self.assertIn("옮겨짐(/login)", self.check("/admin"))
        self.assertEqual(self.check("/admin", allow_redirect=True), "")
        self.assertIn("중간에 끊김", self.check("/short"))
        self.assertIn("금지 문구", self.check("/euckr", "예시 글"))

    def test_long_tail_is_fast(self):
        started = time.monotonic()
        for tail in (" " * 60000 + "x", "<!-- a -->" * 5000):
            check_page_complete.without_tail_comments("<html></html>" + tail)
        self.assertLess(time.monotonic() - started, 2)

    def test_one_bad_address_does_not_stop_the_rest(self):
        code, out = run_main(check_page_complete, "localhost:8080/a", self.base + "/short", self.base + "/")
        self.assertEqual(code, 1)
        self.assertIn("결과: 1/3 통과", out)


if __name__ == "__main__":
    unittest.main()
