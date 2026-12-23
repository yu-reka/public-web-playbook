#!/usr/bin/env python3
"""공개 전 민감정보 흔적 검사: 비밀값, IP 주소, 이메일, 전화번호, 주민등록번호 모양을 찾는다.

쓰는 법
  python3 check_public_safety.py                # Git 저장소면 저장소 전체(하위 폴더에서 돌려도), 아니면 현재 폴더
  python3 check_public_safety.py 경로 ...        # 그 경로만
  python3 check_public_safety.py --history      # 지난 커밋에 남아 있는 내용까지(공개 전에 꼭 한 번)
  python3 check_public_safety.py --staged       # 이번 커밋에 들어갈 내용만(커밋 전 훅용)

- 찾은 곳은 "파일:줄 종류"만 출력하고 값은 출력하지 않는다(검사 결과가 또 다른 노출이 되지 않게).
- 문서용 예시 주소(192.0.2.x 등), 사설 대역 IP, example.com 계열 이메일은 넘어간다.
- 허용 목록(.public-safety-allow, 저장소 맨 위)에는 한 줄에 하나씩 적는다. 저장소 맨 위 기준 경로.
    docs/guide.md        그 파일
    docs/guide.md:12     그 파일의 12번째 줄
    tests/fixtures/      그 폴더 아래 전부(끝에 / 를 붙임)
    commit:1a2b3c4       그 커밋
    name:.env.development   파일 이름 때문에 걸린 것만(내용은 계속 봄)
  경로 뒤에 "# 이유" 를 적을 수 있다.
  줄 하나만 넘기려면 그 줄에 "public-safety: ignore" 를 적어도 된다.
- 커밋 작성자·커미터 메일도 본다. GitHub noreply 주소와 example.com 계열만 통과. 끄려면 --no-commits.
  비공개 저장소에서 커밋 전 훅의 메일 검사만 끄려면: git config publicsafety.checkEmail false
- 일반전화 번호는 기관 대표번호일 수 있어 알리기만 하고 실패로 치지 않는다.
- 끝날 때의 값: 0 통과, 1 찾은 것이 있음, 2 검사를 제대로 하지 못함(없는 경로, Git 기록을 읽지 못함 등).

모든 노출을 찾아 주지는 않는다. 그림·PDF·오피스 문서 안은 보지 않으므로 사람이 열어 봐야 한다.
"""
import argparse
import ipaddress
import os
import re
import subprocess
import sys

# 전화번호 뒤에 '으로' 같은 한글 조사가 바로 붙어도 찾도록 \b 대신 영문·숫자만 경계로 본다
L, R = r"(?<![0-9A-Za-z])", r"(?![0-9A-Za-z])"

PATTERNS = [
    ("비밀키 블록", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----")),
    ("AWS 키", re.compile(L + r"(?:AKIA|ASIA)[0-9A-Z]{16}" + R)),
    ("GitHub 토큰", re.compile(L + r"(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}")),
    ("npm 토큰", re.compile(L + r"npm_[A-Za-z0-9]{30,}")),
    ("GitLab 토큰", re.compile(L + r"glpat-[A-Za-z0-9_-]{16,}")),
    ("Slack 토큰", re.compile(L + r"xox[abeprs]-[A-Za-z0-9-]{10,}")),
    ("Google API 키", re.compile(L + r"AIza[0-9A-Za-z_-]{30,}")),
    ("결제 서비스 키", re.compile(L + r"[srp]k_(?:live|test)_[0-9A-Za-z]{10,}")),
    ("API 키 모양", re.compile(L + r"(?:sk|pk)-[A-Za-z0-9_-]{20,}")),
    ("로그인 토큰(JWT)", re.compile(L + r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}")),
    ("주민·외국인등록번호 모양", re.compile(
        L + r"\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[- ]?[1-8]\d{6}" + R)),
    ("휴대전화 번호", re.compile(r"(?<![0-9A-Za-z.])01[016789][-. ]?\d{3,4}[-. ]?\d{4}" + R)),
    ("휴대전화 번호", re.compile(r"\+82[-. ]?\(?0?\)?1[016789][-. ]?\d{3,4}[-. ]?\d{4}" + R)),
    ("일반전화 번호", re.compile(r"(?<![0-9A-Za-z.-])0(?:2|[3-6][1-5])[-)] ?\d{3,4}-\d{4}" + R)),
    ("이메일", re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![A-Za-z0-9])")),
    ("IPv4 주소", re.compile(r"(?<![0-9A-Za-z.])(?:\d{1,3}\.){3}\d{1,3}(?![0-9A-Za-z]|\.\d)")),
]
URL_LOGIN = re.compile(r"[a-z][a-z0-9+.-]{0,20}://[^\s/:@'\"<>]*:([^\s/@'\"]{3,})@", re.I)
SECRET = re.compile(
    r"(?P<key>password|passwd|pwd|(?<![A-Za-z])pw(?![A-Za-z])|비밀번호|패스워드|비번|암호"
    r"|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|(?<=_)auth(?=\s?=))"
    r"(?P<suffix>[\w-]{0,40})(?:\s?\([가-힣 ]{1,20}\))?[\"'`*]{0,4}\s{0,20}(?:={1,3}|:=|=>|:)\s*"
    r"(?:(?P<q>[\"'`])(?P<quoted>[^\"'`]{4,})(?P=q)|(?P<bare>[^\s\"'`<>,;]{4,}))", re.I)
PASSWORD_KEYS = {"password", "passwd", "pwd", "pw", "비밀번호", "패스워드", "비번", "암호"}
# "이름 = 값" 모양이 아닌 비밀번호: ID/PW 한 줄, <password>…</password>, define('DB_PASSWORD', …), mysql -p…, Bearer 토큰
OTHER_SECRETS = [
    re.compile(r"(?:(?<![A-Za-z])ID|아이디)\s{0,3}/\s{0,3}(?:PW|PASS(?:WORD)?|비밀번호|비번|패스워드)\s{0,3}[:=]\s{0,3}"
               r"[^\s/|]{2,40}\s{0,3}/\s{0,3}(?P<v>[^\s|`'\"<>]{4,})", re.I),
    re.compile(r"<(?:password|passwd|secret|token)>(?P<v>[^<\s]{4,})</", re.I),
    re.compile(r"define\(\s{0,3}['\"]\w{0,40}(?:PASSWORD|SECRET|KEY|TOKEN|SALT)\w{0,20}['\"]\s{0,3},\s{0,3}['\"](?P<v>[^'\"\s]{4,})['\"]"),
    re.compile(r"\b(?:mysql|mysqldump|mysqladmin|mariadb)\s[^\n]{0,120}?-p(?P<v>[^\s'\"-][^\s'\"]{3,})"),
    re.compile(r"Bearer\s{1,3}(?P<v>(?=[A-Za-z._~+/-]{0,40}\d)[A-Za-z0-9._~+/-]{16,})"),
]
TABLE_SECRET = re.compile(r"^\s*\|[^|]*(?:비밀번호|패스워드|비번|password|passwd)[^|]*\|\s*[`*]*(?P<v>[^\s|`*]{6,})[`*]*\s*\|", re.I)
KEY_TAIL = re.compile(r"^(s|[_-].*|[A-Z0-9].*)?$")  # passwordHash 는 보고, tokenizer 처럼 다른 낱말은 뺀다
VERSION_VALUE = re.compile(r"^[\^~<>=v]*\d+(\.[\dx*]+)+")
# 값이 아니라 설정 이름인 것(token-url, password_min_length …)
NOT_VALUE_WORDS = set(
    "url uri path file dir header name field param len length min max ttl exp names timeout days hours minutes seconds ms type policy"
    " count limit encoder algorithm label placeholder hint message prefix id at encryption enabled".split())
PLACEHOLDER = re.compile(  # $Fake9! 처럼 $ 로 시작하는 비밀번호는 변수로 보지 않는다
    r"^(<|\$(?:[{(]|env:|(?-i:[A-Z_][A-Z0-9_]*)(?=$|[^\w!#%^&*])|\w+[)};:.,]*$)|\{|\[|#\{|%|\*{2,}|x{3,}|\.{3}|changeme|change-me|example|sample|dummy|your[_-]?|todo|tbd|replace)", re.I)
COMMON_WORDS = {"string", "number", "boolean", "required", "optional", "password", "hidden", "undefined", "inherit",
                "enabled", "disabled", "secret", "secrets", "bearer", "default", "random", "unknown", "varchar"}
NAME_VALUE = re.compile(r"^(?=.*(password|token|secret))[a-z]+([-_][a-z]+)+$")  # new-password, csrf-token 처럼 이름인 값
ALGORITHM = re.compile(
    r"^((aes|sha|rsa|hs|rs|es|md|utf|tls|hmac|scram)[-_]?(sha[-_]?)?\d[\w-]*|bcrypt\w{0,2}|argon2\w*|scrypt|pbkdf2\w*)$", re.I)
REFERENCE = re.compile(r"process\.env|os\.environ|getenv|System\.|secrets\.|import\.meta")
EXPRESSION = re.compile(r"\(|\[|\}$")
CALL = re.compile(r"[A-Za-z_][\w.]*\([^()]*\)")
CODE_EXT = {".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte", ".java", ".kt", ".go", ".rb", ".php",
            ".cs", ".c", ".cpp", ".h", ".rs", ".swift", ".scala", ".jsp", ".sql", ".html", ".css"}
CONFIG_EXT = {".env", ".yml", ".yaml", ".properties", ".ini", ".conf", ".cnf", ".toml", ".json", ".cfg", ".xml"}
BINARY_EXT = set(".png .jpg .jpeg .gif .webp .avif .ico .bmp .pdf .zip .gz .tgz .jar .war .class .woff .woff2 .ttf .otf .eot"
                 " .mp3 .mp4 .mov .webm .docx .xlsx .pptx .hwp .hwpx .psd .sketch .fig".split())
SECRET_NAME = "비밀값이 들어 있기 쉬운 파일"
NOTICE = {"일반전화 번호"}  # 알리기만 하는 것
SECRET_FILE = re.compile(
    r"(^|/)(\.env(\.[\w.-]+)?|\.netrc|\.pypirc|id_(rsa|dsa|ecdsa|ed25519)|[^/]+\.(pem|key|p12|pfx|jks|keystore)"
    r"|credentials(\.\w+)?|service-account[\w-]*\.json)$", re.I)
SAMPLE_FILE = re.compile(r"\.(example|sample|template|dist)(\.\w+)?$", re.I)
SAFE_EMAIL = re.compile(
    r"@([\w-]+\.)*(example\.(com|org|net)|users\.noreply\.github\.com)$|\.(test|example|invalid|localhost)$", re.I)
ASSET_TLD = re.compile(r"\.(png|jpe?g|gif|svg|webp|avif|ico|css|js|ts|json|html|md|woff2?)$", re.I)
SAFE_COMMIT_EMAIL = re.compile(r"(@users\.noreply\.github\.com|^noreply@github\.com|@example\.(com|org|net))$", re.I)
VERSION_BEFORE = re.compile(r"(버전|version|jdk|openjdk|\bv)\s*[:=]?\s*$|[a-z]/$", re.I)
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "__pycache__"}
IGNORE = "public-safety: ignore"


class CannotCheck(Exception):
    """끝까지 보지 못한 경우. 통과로 치지 않는다."""


def git_out(path, *args):
    try:
        res = subprocess.run(["git", "-C", path, *args], capture_output=True)
    except OSError:
        return None
    return res.stdout.decode("utf-8", errors="replace") if res.returncode == 0 else None


def git_need(path, *args):
    out = git_out(path, *args)
    if out is None:
        raise CannotCheck(f"Git 기록을 읽지 못했습니다({path}). 그 폴더에서 git status 와 git log 가 되는지 먼저 확인하세요")
    return out


def in_repo(path):
    """Git 저장소 안인가. .git 은 있는데 Git 이 답하지 않으면(소유자가 다름, 손상) 멈춘다."""
    if git_out(path, "rev-parse", "--is-inside-work-tree") is not None:
        return True
    here = os.path.realpath(path)
    while not os.path.exists(os.path.join(here, ".git")):
        if os.path.dirname(here) == here:
            return False
        here = os.path.dirname(here)
    return bool(git_need(path, "rev-parse", "--is-inside-work-tree"))


def ext_of(path):
    name = os.path.basename(path).lower()
    return ".env" if name.startswith(".env") else os.path.splitext(name)[1]


def ip_is_public(text):
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False  # 버전 번호처럼 IP가 아닌 것
    doc_nets = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
    if any(ip in n for n in doc_nets):
        return False
    return not (ip.is_private or ip.is_loopback or ip.is_unspecified or ip.is_reserved or ip.is_multicast)


def has_secret_value(line, ext):
    """이름=값 모양 가운데 진짜 값처럼 보이는 것이 있나. 변수 참조·함수 호출·자리 표시는 뺀다."""
    for m in SECRET.finditer(line):
        value, key = m.group("quoted") or m.group("bare"), m.group("key").lower()
        if not KEY_TAIL.match(m.group("suffix")) or is_setting_name(m.group("suffix")) or is_not_secret(value):
            continue
        if key == "token" and value.isdigit():  # max_tokens: 1000000
            continue
        if len(value) < 6 and (ext in CODE_EXT or key not in PASSWORD_KEYS or not re.fullmatch(r"(?=.*\d)[\w!@#$%^&*-]+", value)):
            continue
        if m.group("bare") and (ext in CODE_EXT or REFERENCE.search(value) or re.fullmatch(r"\.{0,2}/[\w./-]+", value)
                                or (CALL.fullmatch if ext in CONFIG_EXT else EXPRESSION.search)(value)):
            continue
        return True
    if any(not is_not_secret(m.group("v")) for pat in OTHER_SECRETS for m in pat.finditer(line)):
        return True
    m = TABLE_SECRET.search(line)  # | 관리자 비밀번호 | 값 |  글자와 숫자가 섞인 것만
    return bool(m and re.search(r"[A-Za-z]", m.group("v")) and re.search(r"\d", m.group("v")) and not is_not_secret(m.group("v"))
                and not re.fullmatch(r"\w+\(\d+\)|\d+[a-z]+|[a-z][a-z0-9]*(_[a-z0-9]+)+|[./\w-]*/[./\w-]*", m.group("v")))


def is_setting_name(suffix):
    """token-url, password_min_length, tokenExpiresIn 처럼 값이 아니라 설정 이름인가."""
    words = [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", suffix)]
    return bool(words) and (words[-1] in NOT_VALUE_WORDS or any(w.startswith("expir") for w in words))


def is_not_secret(value):
    """자리 표시, 판 번호, 알고리즘 이름, 우리말 설명처럼 비밀값이 아닌 것."""
    return bool(PLACEHOLDER.search(value) or VERSION_VALUE.search(value) or NAME_VALUE.search(value) or ALGORITHM.search(value)
                or re.search(r"[가-힣\s]", value) or value.strip(".;").lower() in COMMON_WORDS)


def looks_like_rrn(value, line):
    """하이픈 없는 13자리는 밀리초 시각·주문번호일 수 있어, 낱말이나 검증 숫자가 맞을 때만."""
    digits = re.sub(r"\D", "", value)
    if digits != value or re.search(r"주민|외국인|등록번호|jumin|rrn|resident", line, re.I):
        return True
    total = sum(int(d) * w for d, w in zip(digits, (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5)))
    return not re.match(r"1[6-9]", digits) and (11 - total % 11) % 10 == int(digits[12])


def is_section_number(value, before, after):
    """제목 줄의 절 번호나, 뒤에 절·항·조·장이 붙은 번호, 인증서 항목 번호."""
    return value.startswith("2.5.29.") or (all(int(p) < 30 for p in value.split("."))
                                           and bool(re.search(r"^\s*#{1,6}\s+$", before) or re.match(r"\s?(절|항|조|장)", after)))


def is_harmless_email(value, before, after):
    return bool(SAFE_EMAIL.search(value) or ASSET_TLD.search(value)
                or (value.startswith("git@") and after.startswith(":"))
                or re.search(r"://[^\s/]*$", before))  # 주소 속 로그인은 "주소 속 비밀번호"로 따로 본다


def scan_line(line, ext=""):
    """한 줄에서 찾은 종류 목록(값은 돌려주지 않는다)."""
    if IGNORE in line:
        return []
    kinds = []
    if has_secret_value(line, ext):
        kinds.append("비밀번호 대입")
    if any(not PLACEHOLDER.search(m.group(1)) and m.group(1).lower() not in COMMON_WORDS for m in URL_LOGIN.finditer(line)):
        kinds.append("주소 속 비밀번호")
    for kind, pat in PATTERNS:
        for m in pat.finditer(line):
            value, before, after = m.group(0), line[:m.start()], line[m.end():]
            if kind == "이메일" and is_harmless_email(value, before, after):
                continue
            if kind == "IPv4 주소" and (not ip_is_public(value) or VERSION_BEFORE.search(before)
                                      or is_section_number(value, before, after)):
                continue
            if kind == "주민·외국인등록번호 모양" and not looks_like_rrn(value, line):
                continue
            if kind not in kinds:
                kinds.append(kind)
            break
    return kinds


def decode(data):
    """글이면 문자열, 그림·압축 파일처럼 글이 아니면 None."""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if b"\0" in data[:8192]:
        return None
    for enc in ("utf-8-sig", "cp949"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def scan_bytes(path, data):
    """[(파일, 줄, 종류)]. 글이 아닌 파일이면 None."""
    found = []
    if SECRET_FILE.search(path.replace(os.sep, "/")) and not SAMPLE_FILE.search(path):
        found.append((path, 0, SECRET_NAME))
    text = decode(data)
    if text is None:
        return found or None
    ext = ext_of(path)
    for no, line in enumerate(text.splitlines(), 1):
        found += [(path, no, kind) for kind in scan_line(line, ext)]
    return found


def scan_file(path):
    with open(path, "rb") as fh:
        return scan_bytes(path, fh.read())


def list_files(paths):
    """(읽을 파일, 들어가 보지 않는 하위 저장소·폴더 링크). 볼 것이 없는 경로가 하나라도 있으면 멈춘다."""
    out, unseen = [], []
    for p in paths:
        found = [p] if os.path.isfile(p) else []
        if not found and in_repo(p):
            listed = git_need(p, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
            listed = [os.path.join(p, f) for f in listed if f]
            unseen += [f for f in listed if os.path.isdir(f)]
            found = [f for f in listed if os.path.isfile(f)]  # 작업 폴더에서 지운 파일은 뺌
        if not found:  # 저장소가 아니거나, Git 이 제외한 폴더(dist 등)를 직접 준 경우
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                found += [os.path.join(root, f) for f in files if os.path.isfile(os.path.join(root, f))]
        if not found:
            raise CannotCheck(f"검사할 파일이 없습니다({p})")
        out += found
    return list(dict.fromkeys(out)), unseen


def bad_email(value):
    return bool(value) and not SAFE_COMMIT_EMAIL.search(value)


def scan_commits(path):
    """커밋 작성자·커미터 메일과 git 설정 메일을 본다. 값은 돌려주지 않는다."""
    if os.path.isfile(path) or not in_repo(path):
        return []
    found = []
    if bad_email((git_out(path, "config", "user.email") or "").strip()):
        found.append(("git 설정", "user.email", "다음 커밋 작성자 메일이 noreply 아님"))
    if (git_out(path, "rev-parse", "--is-shallow-repository") or "").strip() == "true":
        found.append(("git 설정", "얕은 복제", "커밋 기록 전체를 보지 못함(자동 검사면 fetch-depth: 0, 기록을 안 보려면 --no-commits)"))
    for line in git_need(path, "log", "--all", "--format=%h%x00%ae%x00%ce").splitlines():
        h, author, committer = (line.split("\0") + ["", ""])[:3]
        if bad_email(author):
            found.append(("commit", h, "작성자 메일이 noreply 아님"))
        elif bad_email(committer):
            found.append(("commit", h, "커미터 메일이 noreply 아님"))
    return found


def scan_history(path):
    """지난 커밋에서 더해진 것을 본다. ([(커밋, 파일, 종류)], [내용을 보지 못한 파일])"""
    if os.path.isfile(path) or not in_repo(path):
        return [], []
    found, binaries, unread, commit = {}, {}, {}, ""
    # 1. 파일 이름: 글이 아닌 키 파일(.p12 등)도 이름으로 찾는다
    for token in git_need(path, "log", "--all", "--cc", "--name-only", "--no-renames", "--diff-filter=AM", "-z",
                          "--format=%x01%h").split("\0"):
        token = token.lstrip("\n")
        if token.startswith("\x01"):
            commit, _, token = token[1:].partition("\n")
        if token and SECRET_FILE.search(token) and not SAMPLE_FILE.search(token):
            found[(commit, token, SECRET_NAME)] = None
    # 2. 더해진 줄. 병합하면서 새로 쓴 줄(--cc 에서 부모 수만큼 + 가 붙은 줄)도 본다
    log = git_need(path, "-c", "core.quotePath=false", "log", "--all", "-p", "--cc", "--unified=0", "--no-color",
                   "--no-ext-diff", "--no-textconv", "--full-index", "--format=%x01%h")
    name, blob, marks = "", "", 0
    for line in log.split("\n"):
        if line.startswith("\x01"):
            commit, name, marks = line[1:], "", 0
        elif line.startswith("diff --"):
            name, blob, marks = "", "", 0
        elif line.startswith("@@"):
            marks = len(line) - len(line.lstrip("@")) - 1
        elif marks:
            if "+" in line[:marks] and "-" not in line[:marks]:
                for kind in scan_line(line[marks:], ext_of(name)):
                    found[(commit, name, kind)] = None
        elif line.startswith("index "):
            blob = line.split("..")[-1].split(" ")[0]
        elif line.startswith("+++ "):
            name = line[4:].strip().strip('"').removeprefix("b/")
        elif line.startswith("Binary files "):
            m = re.search(r" and \"?b/(.*?)\"? differ$", line)
            if m or "/dev/null differ" not in line:  # 지운 것은 뺌
                binaries.setdefault(blob, (commit, m.group(1) if m else "(병합 커밋의 파일)"))
    # 3. Git 이 글로 보지 않은 파일: UTF-16 이거나 .gitattributes 로 비교를 꺼 둔 글일 수 있어 열어 본다
    for blob, (commit, name) in binaries.items():
        got = None
        if ext_of(name) not in BINARY_EXT:
            res = subprocess.run(["git", "-C", path, "cat-file", "blob", blob], capture_output=True)
            if res.returncode:
                raise CannotCheck(f"지난 커밋의 파일을 읽지 못했습니다({commit} {name})")
            got = scan_bytes(name, res.stdout)
        if got is None:
            unread[name] = None
        else:
            found.update({(commit, name, kind): None for _, _, kind in got})
    return list(found), list(unread)


def scan_staged(root):
    """이번 커밋에 들어갈 내용(스테이징된 것)만 본다. 작업 폴더가 아니라 Git 색인에서 읽는다."""
    names = [n for n in git_need(root, "diff", "--cached", "-z", "--name-only", "--diff-filter=ACMR").split("\0") if n]
    findings, skipped = [], []
    for name in names:
        res = subprocess.run(["git", "-C", root, "show", f":{name}"], capture_output=True)
        got = scan_bytes(name, res.stdout) if res.returncode == 0 else None  # 실패는 하위 저장소 표시 등
        if got is None:
            skipped.append(name)
        else:
            findings += got
    if (git_out(root, "config", "--bool", "publicsafety.checkEmail") or "").strip() != "false":
        for var, who in (("GIT_AUTHOR_IDENT", "작성자"), ("GIT_COMMITTER_IDENT", "커미터")):
            m = re.search(r"<([^>]*)>", git_out(root, "var", var) or "")
            if m and bad_email(m.group(1)):
                findings.append(("git 설정", who, "이번 커밋 메일이 noreply 아님"))
    return findings, len(names), skipped


def load_allow(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        lines = [re.split(r"(?:^|\s)#", l, maxsplit=1)[0].strip() for l in fh]  # "경로  # 이유"
    return [l.removeprefix("./") for l in lines if l]


def is_allowed(allow, rel, no=None, kind=""):
    rel = rel.replace(os.sep, "/")
    if kind == SECRET_NAME and f"name:{rel}" in allow:
        return True
    return any(a == rel or a == f"{rel}:{no}" or (a.endswith("/") and len(a) > 1 and rel.startswith(a)) for a in allow)


def commit_allowed(allow, ref):
    hashes = [a[len("commit:"):] for a in allow if a.startswith("commit:")]
    return any(len(h) >= 7 and (ref.startswith(h) or h.startswith(ref)) for h in hashes)


def scan_tree(paths, root, allow, commits=True, history=False):
    """경로들을 검사해 (찾은 것, 파일 수, 내용을 못 본 파일)을 돌려준다."""
    files, unseen = list_files(paths)
    findings, skipped = [], [os.path.relpath(os.path.realpath(f), os.path.realpath(root)) for f in unseen]
    for f in files:
        rel = os.path.relpath(os.path.realpath(f), os.path.realpath(root))
        try:
            got = scan_file(f)
        except OSError:
            got = [(f, 0, "읽지 못한 파일(권한 확인)")]
        if got is None:
            skipped.append(rel)
            continue
        findings += [(rel, no, kind) for _, no, kind in got if not is_allowed(allow, rel, no, kind)]
    for p in paths:
        if commits:
            findings += [f for f in scan_commits(p) if not (f[0] == "commit" and commit_allowed(allow, f[1]))]
        if history and os.path.isdir(p):
            old, unread = scan_history(p)
            findings += [(f"commit {h} {name}", 0, kind) for h, name, kind in old
                         if not commit_allowed(allow, h) and not is_allowed(allow, name, None, kind)]
            skipped += [f"지난 커밋의 {name}" for name in unread if name not in skipped]
    return findings, len(files), skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--allow", help="허용 목록 파일(기본: 저장소 맨 위의 .public-safety-allow)")
    ap.add_argument("--no-commits", action="store_true", help="커밋 작성자 메일 검사를 건너뜀")
    ap.add_argument("--history", action="store_true", help="지난 커밋의 내용까지 검사")
    ap.add_argument("--staged", action="store_true", help="이번 커밋에 들어갈 내용만 검사")
    try:
        return run(ap.parse_args(argv))
    except CannotCheck as e:
        print(f"검사하지 못함: {e}")
        return 2


def run(args):
    root = git_need(".", "rev-parse", "--show-toplevel").strip() if in_repo(".") else os.getcwd()
    allow = load_allow(args.allow or os.path.join(root, ".public-safety-allow"))
    paths = args.paths or [root]
    missing = [p for p in paths if not os.path.exists(p)]
    if missing:
        print("검사하지 못함: 없는 경로 " + ", ".join(missing))
        return 2

    if args.staged:
        found, count, skipped = scan_staged(root)
        findings = [f for f in found if f[0] == "git 설정" or not is_allowed(allow, *f)]
    else:
        findings, count, skipped = scan_tree(paths, root, allow, not args.no_commits, args.history)

    notices = [f for f in findings if f[2] in NOTICE]
    findings = [f for f in findings if f[2] not in NOTICE]
    if notices:
        print(f"알림: 일반전화 번호 {len(notices)}곳(대표번호면 그대로 두고, 개인 자리 번호면 지우세요): "
              + ", ".join(f"{where}:{ref}" if ref else where for where, ref, _ in notices[:5]) + (" …" if len(notices) > 5 else ""))
    for where, ref, kind in findings:
        if where in ("commit", "git 설정"):
            print(f"{where} {ref} {kind}")
        else:
            print(f"{where}:{ref} {kind}" if ref else f"{where} {kind}")
    if skipped:
        print(f"내용을 보지 못한 파일 {len(skipped)}개(그림·문서·하위 저장소 등, 직접 열어 확인): " + ", ".join(skipped[:5])
              + (" …" if len(skipped) > 5 else ""))
    if not args.history and not args.staged:
        print("지난 커밋에 남은 내용은 보지 않았습니다. 공개 전에는 --history 로 한 번 더 돌리세요.")
    tail = " — 값은 출력하지 않았습니다. 파일·커밋을 직접 열어 확인하세요." if findings else " 통과"
    print(f"검사 결과: 파일 {count}개, {len(findings)}건{tail}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
