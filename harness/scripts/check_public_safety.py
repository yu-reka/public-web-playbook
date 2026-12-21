#!/usr/bin/env python3
"""공개 전 민감정보 흔적 검사: 비밀값, IP 주소, 이메일, 전화번호, 주민등록번호 모양을 찾는다.

쓰는 법
  python3 check_public_safety.py [경로 ...]        # 기본: 현재 폴더(Git 저장소면 추적 파일만)
  python3 check_public_safety.py --allow 허용목록.txt   # 기본은 현재 폴더의 .public-safety-allow

- 찾은 곳은 "파일:줄 종류"만 출력하고 값은 출력하지 않는다(검사 결과가 또 다른 노출이 되지 않게).
- 문서용 예시 주소(192.0.2.x, 198.51.100.x, 203.0.113.x, 127.0.0.1, 0.0.0.0, 10.x 등 사설 대역)와
  example.com 계열 이메일은 넘어간다.
- 허용 목록 파일에는 한 줄에 하나씩 "파일 경로 일부" 또는 "파일:줄"을 적는다.
- Git 저장소면 커밋 기록의 작성자·커미터 메일과, 다음 커밋에 쓰일 `git config user.email`도 본다.
  GitHub noreply 주소와 example.com 계열만 통과(공개 저장소에 실명 메일이 커밋으로 남는 것을 막음).
  허용 목록에 "commit:<해시 앞부분>"을 적으면 그 커밋은 넘어간다. 끄려면 --no-commits.
- 찾은 것이 있으면 exit 1.
"""
import argparse
import ipaddress
import os
import re
import subprocess
import sys

PATTERNS = [
    ("비밀키 블록", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("AWS 키", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub 토큰", re.compile(r"\b(ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}\b")),
    ("Slack 토큰", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("API 키 모양", re.compile(r"\b(sk|pk)-[A-Za-z0-9_-]{20,}\b")),
    ("비밀번호 대입", re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key)\b\s*[:=]\s*['\"]?(?!<|\$\{|\*{3}|x{3}|changeme|example|your[_-])[^\s'\"<>]{6,}")),
    ("주민등록번호 모양", re.compile(r"\b\d{6}-[1-4]\d{6}\b")),
    ("휴대전화 번호", re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b")),
    ("이메일", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("IPv4 주소", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
]
SAFE_EMAIL = re.compile(r"@(example\.(com|org|net)|users\.noreply\.github\.com|localhost)$", re.I)
SAFE_COMMIT_EMAIL = re.compile(r"(@users\.noreply\.github\.com|^noreply@github\.com|@example\.(com|org|net))$", re.I)
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "__pycache__"}
TEXT_EXT = {".md", ".txt", ".py", ".js", ".mjs", ".ts", ".json", ".yml", ".yaml", ".toml", ".sh", ".html",
            ".css", ".java", ".xml", ".properties", ".conf", ".sql", ".env", ".ini", ".cfg", ""}


def ip_is_public(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False  # 버전 번호처럼 IP가 아닌 것
    doc_nets = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
    if any(ip in n for n in doc_nets):
        return False
    return not (ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_reserved or ip.is_multicast)


def list_files(paths):
    out = []
    for p in paths:
        if os.path.isfile(p):
            out.append(p)
            continue
        try:
            res = subprocess.run(["git", "-C", p, "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True, text=True, check=True)
            out += [os.path.join(p, f) for f in res.stdout.split("\0") if f]
            continue
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
        for root, dirs, files in os.walk(p):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            out += [os.path.join(root, f) for f in files]
    return [f for f in out if os.path.splitext(f)[1].lower() in TEXT_EXT]


def scan_file(path):
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.readlines()
    except (UnicodeDecodeError, OSError):
        return []
    found = []
    for no, line in enumerate(lines, 1):
        if "public-safety: ignore" in line:
            continue
        for kind, pat in PATTERNS:
            for m in pat.finditer(line):
                value = m.group(0)
                if kind == "이메일" and SAFE_EMAIL.search(value):
                    continue
                if kind == "IPv4 주소" and not ip_is_public(value):
                    continue
                found.append((path, no, kind))
                break
    return found


def git_out(path, *args):
    try:
        res = subprocess.run(["git", "-C", path, *args], capture_output=True, text=True)
    except FileNotFoundError:
        return None
    return res.stdout if res.returncode == 0 else None


def scan_commits(path):
    """커밋 작성자·커미터 메일과 git 설정 메일을 본다. 값은 돌려주지 않는다."""
    if os.path.isfile(path) or git_out(path, "rev-parse", "--is-inside-work-tree") is None:
        return []
    found = []
    email = (git_out(path, "config", "user.email") or "").strip()
    if email and not SAFE_COMMIT_EMAIL.search(email):
        found.append(("git 설정", "user.email", "다음 커밋 작성자 메일이 noreply 아님"))
    log = git_out(path, "log", "--all", "--format=%h%x00%ae%x00%ce")
    for line in (log or "").splitlines():
        h, author, committer = (line.split("\0") + ["", ""])[:3]
        if not SAFE_COMMIT_EMAIL.search(author):
            found.append(("commit", h, "작성자 메일이 noreply 아님"))
        elif not SAFE_COMMIT_EMAIL.search(committer):
            found.append(("commit", h, "커미터 메일이 noreply 아님"))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", default=["."])
    ap.add_argument("--allow", default=".public-safety-allow", help="허용 목록 파일(기본: 현재 폴더의 .public-safety-allow)")
    ap.add_argument("--no-commits", action="store_true", help="커밋 작성자 메일 검사를 건너뜀")
    args = ap.parse_args(argv)
    allow = []
    if args.allow and os.path.exists(args.allow):
        with open(args.allow, encoding="utf-8") as fh:
            allow = [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    findings = []
    for f in list_files(args.paths):
        for path, no, kind in scan_file(f):
            key = f"{path}:{no}"
            if any(a == key or (":" not in a and a in path) for a in allow):
                continue
            findings.append((path, no, kind))
    if not args.no_commits:
        for p in args.paths:
            for where, ref, kind in scan_commits(p):
                if where == "commit" and any(a.startswith("commit:") and ref.startswith(a[7:]) for a in allow):
                    continue
                findings.append((where, ref, kind))
    for path, no, kind in findings:
        print(f"{path}:{no} {kind}" if path not in ("commit", "git 설정") else f"{path} {no} {kind}")
    print(f"검사 결과: {len(findings)}건" + (" — 값은 출력하지 않았습니다. 파일·커밋을 직접 열어 확인하세요." if findings else " 통과"))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
