#!/usr/bin/env python3
"""PreToolUse(Bash) 훅: 되돌리기 어려운 명령을 막고 사람에게 직접 실행을 안내한다.

동작
- 표준 입력으로 받은 훅 JSON에서 Bash 명령을 꺼내, 셸처럼 낱말로 나눈 뒤 명령마다 규칙과 비교한다.
- 걸리면 exit 2(차단). 이유는 stderr로 AI 도구에 전달된다. 아니면 exit 0.
- 따옴표 안의 글(커밋 메시지, grep 검색어, echo 문장)은 명령으로 보지 않는다.
  bash -c "...", $( ... ), ssh·docker exec·npx 로 넘기는 명령은 안까지 본다.
- /tmp 아래 리터럴 경로만 지우는 rm -r 은 허용한다.

이 훅은 **실수를 막는 장치이지 보안 경계가 아니다.** 스크립트 파일 안의 명령, 변수로 조립한 명령,
python 코드 안의 삭제는 보지 못한다. 권한 자체를 줄이는 일은 계정·서버 권한으로 한다.

프로젝트에 맞게 check_* 함수를 더하거나 빼서 쓴다. 차단은 "사람이 확인하고 직접 실행"하라는 뜻이지,
다른 방법으로 우회하라는 뜻이 아니다. 고치면 tests/test_guard.py 에 막을 명령과 통과할 명령을 하나씩 더한다.
"""
import json
import os
import re
import signal
import sys

try:
    import guard_sensitive_writes as sensitive
except ImportError:  # 이 파일만 복사해 쓰는 경우
    sensitive = None

SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
INTERPRETERS = {"python", "node", "perl", "ruby", "php"}
DB_CLIENTS = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "sqlplus", "mongosh"}
KEYWORDS = {"{", "}", "!", "if", "then", "elif", "else", "fi", "do", "done", "while", "until", "coproc"}
TMP_ROOTS = ("/tmp/", "/private/tmp/")
SQL_DELETE = re.compile(
    r"\b(DROP\s+(TABLE|DATABASE|SCHEMA|COLUMN)\b|TRUNCATE\s+[\w\"`\[.])|\bDELETE\s+FROM\s+[\w.\"`]+\s*(;|$)", re.I)
FETCH = re.compile(r"[$<]\(\s*(curl|wget)\b")
MAX_DEPTH = 5
LIMIT = 3  # 초. 훅 설정의 timeout(5초)을 넘기면 막지 못하므로 그 전에 스스로 멈춘다


# ---------- 셸 문장을 명령으로 나누기 ----------

class Heredocs:
    """<<EOF 를 만나면 기억해 두었다가, 다음 줄부터 나오는 본문을 지나간다.

    끝표시를 못 찾으면 본문을 버리지 않고 그대로 두어 명령으로 검사하게 한다.
    """
    START = re.compile(r"<<(-?)[ \t]*((?:\\.|'[^'\n]*'|\"[^\"\n]*\"|[^\s;&|<>()'\"\\`])+)")

    def __init__(self, text, in_paren=False):
        self.text, self.pending, self.missing = text, [], set()
        self.after = r"(?=\r?$|\))" if in_paren else r"(?=\r?$)"

    def open(self, i, owner=None):
        """text[i:]가 << 로 시작할 때, 끝표시를 기억하고 그 다음 자리를 돌려준다."""
        m = self.START.match(self.text, i)
        if not m:
            return i + 2
        end = re.sub(r"\\(.)|['\"]", r"\1", m.group(2))
        self.pending.append((r"^" + (r"\t*" if m.group(1) else "") + re.escape(end) + self.after, end != m.group(2), owner))
        return m.end()

    def skip(self, i):
        """text[i]가 줄 첫머리일 때, 기다리던 본문들을 지나간 자리를 돌려준다."""
        waiting, self.pending = self.pending, []
        for n, (pattern, quoted, owner) in enumerate(waiting):
            if n:  # 앞 본문의 끝표시 다음 줄부터
                line_end = self.text.find("\n", i)
                i = len(self.text) if line_end < 0 else line_end + 1
            m = None if pattern in self.missing else re.compile(pattern, re.M).search(self.text, i)
            if not m:
                self.missing.add(pattern)
                break
            if owner is not None:
                owner.stdin.append((self.text[i:m.start()], quoted))
            i = m.end()
        return i


def close_paren(text, i):
    """text[i]가 여는 괄호 바로 다음일 때 짝이 되는 닫는 괄호의 자리."""
    depth, n, docs = 1, len(text), Heredocs(text, in_paren=True)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 1
        elif c == "'":
            i = text.find("'", i + 1)
            if i < 0:
                return n
        elif c == '"':
            i = close_quote(text, i + 1)
        elif c == "#" and text[i - 1] in " \t\n;&|(":
            i = text.find("\n", i)
            if i < 0:
                return n
            continue
        elif text.startswith("<<<", i):
            i += 2
        elif text.startswith("<<", i):
            i = docs.open(i)
            continue
        elif c == "\n" and docs.pending:
            i = docs.skip(i + 1)
            continue
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if not depth:
                return i
        i += 1
    return n


def close_quote(text, i):
    n = len(text)
    while i < n and text[i] != '"':
        if text[i] == "\\":
            i += 1
        elif text.startswith("$(", i):
            i = close_paren(text, i + 2)
        elif text[i] == "`":
            i = max(i, text.find("`", i + 1))
        i += 1
    return min(i, n)


def substitutions(text):
    """큰따옴표나 heredoc 안에서 실제로 실행되는 $( ) 와 ` ` 의 내용."""
    out, i = [], 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text.startswith("$((", i):
            i += 3
        elif text.startswith("$(", i):
            end = close_paren(text, i + 2)
            out.append(text[i + 2:end])
            i = end + 1
        elif text[i] == "`":
            end = text.find("`", i + 1)
            end = len(text) if end < 0 else end
            out.append(text[i + 1:end])
            i = end + 1
        else:
            i += 1
    return out


class Command:
    def __init__(self, piped=False):
        self.words, self.writes, self.piped = [], [], piped
        self.stdin = []  # <<EOF 본문과 <<< "글": (글, 따옴표로 감쌌나)


PLAIN = re.compile(r"[^\s\\'\"$<>`#;()&|]+")  # 셸에서 특별한 뜻이 없는 글자들


def add(word, piece):
    """만들고 있는 낱말에 조각을 더한다. 글자열을 이어 붙이면 긴 낱말에서 제곱으로 느려져 목록에 모은다."""
    word = [] if word is None else word
    word.append(piece)
    return word


def split_commands(text):
    """(명령 목록, 안에서 실행되는 명령 글 목록)"""
    commands, inner, docs = [Command()], [], Heredocs(text)
    word, target, i, n = None, None, 0, len(text)

    def end_word():
        nonlocal word, target
        if word is not None:
            word = "".join(word)
            if target is None:
                commands[-1].words.append(word)
            elif target == "<<<":
                commands[-1].stdin.append((word, True))
            elif target in (">", ">>", ">|", "<>", ">&", "&>"):
                commands[-1].writes.append(word)
            word, target = None, None

    def end_command(piped=False):
        nonlocal target
        end_word()
        target = None
        if commands[-1].words or commands[-1].writes:
            commands.append(Command(piped))
        else:
            commands[-1].piped = piped or commands[-1].piped

    while i < n:
        c = text[i]
        if c == "\\":
            if text[i + 1:i + 2] != "\n":  # 줄 끝의 \ 는 다음 줄로 이어 쓴 것
                word = add(word, text[i + 1:i + 2])
            i += 2
        elif c == "'":
            end = text.find("'", i + 1)
            end = n if end < 0 else end
            word = add(word, text[i + 1:end])
            i = end + 1
        elif c == '"':
            end = close_quote(text, i + 1)
            body = text[i + 1:end]
            inner += substitutions(body)
            word = add(word, re.sub(r'\\(["\\$`])', r"\1", body.replace("\\\n", "")))
            i = end + 1
        elif text.startswith(("$(", "<(", ">("), i):
            end = close_paren(text, i + 2)
            inner.append(text[i + 2:end])
            word = add(word, text[i:end + 1])
            i = end + 1
        elif c == "`":
            end = text.find("`", i + 1)
            end = n if end < 0 else end
            inner.append(text[i + 1:end])
            word = add(word, text[i:end + 1])
            i = end + 1
        elif c in " \t\r":
            end_word()
            i += 1
        elif c == "#" and word is None:
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif c == "\n":
            end_command()
            i = docs.skip(i + 1)
        elif c in ";()":
            end_command()
            i += 1
        elif c == "&" and text[i + 1:i + 2] == ">":
            end_word()
            target = "&>"
            i += 3 if text[i + 2:i + 3] == ">" else 2
        elif c == "&":
            end_command()
            i += 1
        elif c == "|":
            double = text[i + 1:i + 2] == "|"
            end_command(piped=not double)
            i += 2 if text[i + 1:i + 2] in ("|", "&") else 1
        elif c in "<>":
            if word is not None and "".join(word).isdigit():
                word = None  # 2> 의 2
            end_word()
            target = re.match(r"<<<|<<|<>|<&|>>|>&|>\||<|>", text[i:i + 3]).group(0)
            if target == "<<":
                target, i = None, docs.open(i, commands[-1])
            else:
                i += len(target)
        else:
            m = PLAIN.match(text, i)
            word = add(word, m.group(0) if m else c)
            i = m.end() if m else i + 1
    end_command()
    for cmd in commands:
        for body, quoted in cmd.stdin:
            inner += [] if quoted else substitutions(body)  # 따옴표 없는 heredoc 은 $( ) 가 실행됨
    return [cmd for cmd in commands if cmd.words or cmd.writes], inner


# ---------- 명령마다 보는 규칙 ----------

def flags(args, valued=""):
    """짧은 옵션 글자 모음과 긴 옵션 목록(-- 앞까지). valued 글자 뒤는 붙여 쓴 값이라 보지 않는다(-bfix/1)."""
    short, long = set(), set()
    for a in args:
        if a == "--":
            break
        if a.startswith("--"):
            long.add(a.split("=")[0])
        elif a.startswith("-") and len(a) > 1:
            for ch in a[1:]:
                short.add(ch)
                if ch in valued:
                    break
    return short, long


def positionals(args, with_value=()):
    """옵션이 아닌 낱말. with_value 는 다음 낱말을 값으로 받는 옵션."""
    out, skip, only = [], False, False
    for a in args:
        if skip:
            skip = False
        elif only or not a.startswith("-") or a == "-":
            out.append(a)
        elif a == "--":
            only = True
        elif a in with_value:
            skip = True
    return out


def all_in_tmp(targets):
    for t in targets:
        root = next((r for r in TMP_ROOTS if t.startswith(r)), None)
        if not root or ".." in t or re.search(r"[*?$`~{]", t) or not t[len(root):].strip("/"):
            return False
    return bool(targets)


def check_rm(args, _):
    short, long = flags(args)
    if short & {"r", "R"} or "--recursive" in long or "--no-preserve-root" in long:
        if not all_in_tmp(positionals(args)):
            return "폴더 재귀 삭제: 삭제 대상(Git이 추적하지 않는 DB·업로드 포함)을 확인한 뒤 사람이 실행"


def check_find(args, _):
    if "-delete" in args:
        return "find -delete 일괄 삭제"
    for i, a in enumerate(args[:-1]):
        if a in ("-exec", "-execdir", "-ok", "-okdir"):
            tail = args[i + 1:]
            stop = next((n for n, w in enumerate(tail) if w in (";", "+")), len(tail))
            if os.path.basename(tail[0]) == "rm":
                return "find -exec rm 일괄 삭제"
            reason = check_words(tail[:stop])
            if reason:
                return reason


def check_copy(args, _):
    """cp·mv 가 비밀값 파일을 덮는가. 덮어쓰지 않는 -n 은 허용."""
    short, long = flags(args, "tS")
    pos = positionals(args, ("-t", "--target-directory", "-S", "--suffix"))
    if sensitive and len(pos) > 1 and "n" not in short and "--no-clobber" not in long and sensitive.check(pos[-1]):
        return f"비밀값·설정 파일을 덮어쓸 수 있음({pos[-1]}). 새로 만드는 것이면 -n 을 붙이면 허용"


GIT_ATTACHED = {"push": "o", "clean": "e", "checkout": "bB", "switch": "cC", "branch": "u", "restore": "s"}
GIT_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env")


def check_git(args, _):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in GIT_VALUE else 1
    sub, rest = (args[i], args[i + 1:]) if i < len(args) else ("", [])
    short, long = flags(rest, GIT_ATTACHED.get(sub, ""))
    if sub == "push":
        refs = positionals(rest, ("-o", "--push-option", "--repo", "--receive-pack", "--exec"))
        if (short & {"f", "d"} or long & {"--force", "--force-with-lease", "--delete", "--mirror", "--prune"}
                or any(r.startswith(("+", ":")) for r in refs)):
            return "강제 push·원격 브랜치 삭제"
    if sub == "reset" and "--hard" in long:
        return "git reset --hard: 작업물 손실"
    if sub == "clean" and ("f" in short or "--force" in long) and not ("n" in short or "--dry-run" in long):
        return "git clean -f: 추적 안 되는 파일 손실"
    if sub == "branch" and ("D" in short or (("d" in short or "--delete" in long) and ("f" in short or "--force" in long))):
        return "병합 안 된 브랜치 강제 삭제"
    if sub == "checkout" and ("f" in short or "--force" in long or "." in rest or ("--" in rest and rest[-1] != "--")):
        return "작업 변경 폐기"
    if sub == "switch" and ("f" in short or long & {"--force", "--discard-changes"}):
        return "작업 변경 폐기"
    if sub == "restore":
        staged_only = ("S" in short or "--staged" in long) and not ("W" in short or "--worktree" in long)
        if not staged_only:
            return "작업 변경 폐기"
    if sub == "stash" and rest[:1] and rest[0] in ("drop", "clear"):
        return "보관한 변경 손실"
    if sub == "worktree" and "remove" in rest[:1]:
        return "작업 폴더 삭제: Git 제외 파일(개발 DB·업로드)까지 지워질 수 있음"
    if sub in ("filter-branch", "filter-repo") or (sub == "reflog" and "expire" in rest[:1]):
        return "Git 기록 다시 쓰기"


NODE_VALUE = ("--prefix", "-C", "--dir", "--cwd", "--filter", "-F", "--workspace", "--registry", "--cache", "--userconfig",
              "--loglevel", "--omit", "--include", "--tag", "--audit-level", "--before", "--network-timeout", "--mutex")


def check_node_packages(args, name):
    values = NODE_VALUE + (("-w",) if name == "npm" else ())
    pos = positionals(args, values)
    if name == "yarn":
        pos = pos[1:] if pos[:1] == ["global"] else pos[2:] if pos[:1] == ["workspace"] else pos
    sub, names = (pos[0], pos[1:]) if pos else ("", [])
    if sub in ("install", "i", "add", "in") and [p for p in names if p != "." and not p.isdigit()]:  # 숫자는 옵션 값
        return "패키지 추가: 의존성 변경은 사람 확인 (npm install·npm ci 단독은 허용)"
    if sub in ("uninstall", "remove", "rm", "un", "unlink"):
        return "패키지 제거"
    if sub in ("update", "up", "upgrade") or (sub == "audit" and "fix" in names):
        return "패키지 판올림: 의존성 변경은 사람 확인"


PIP_VALUE = ("-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-i", "--index-url", "--extra-index-url",
             "-f", "--find-links", "-t", "--target", "--prefix", "--root", "--python-version", "--platform",
             "--progress-bar", "--timeout", "--retries", "--proxy", "--cache-dir", "--log", "--trusted-host",
             "--no-binary", "--only-binary", "--abi", "--implementation", "--report", "--upgrade-strategy")


def check_pip(args, _):
    pos = positionals(args, PIP_VALUE)
    if pos[:1] == ["install"] and [p for p in pos[1:] if not p.startswith(".")]:
        return "pip 패키지 추가 (-r requirements, . 은 허용)"
    if pos[:1] == ["uninstall"]:
        return "pip 패키지 제거"


def check_docker(args, _):
    pos = positionals(args, ("-f", "--file", "-p", "--project-name", "--env-file", "--profile", "--context", "-H"))
    if pos[:2] == ["system", "prune"] or (pos[:1] == ["volume"] and pos[1:2] and pos[1] in ("rm", "prune", "remove")):
        return "docker 데이터 일괄 삭제"
    if "down" in args and ("-v" in args or "--volumes" in args):
        return "docker compose down -v: 개발 DB 볼륨까지 삭제"


# 뒤에 다른 명령을 받아 돌리는 것. 값은 그 앞에 와야 하는 하위 명령(None 이면 늘)
RUNNERS = {
    "ssh": None, "kubectl": None, "npx": None, "pnpx": None, "bunx": None, "corepack": None,
    "flock": None, "setsid": None, "watch": None, "strace": None, "chroot": None,
    "docker": ("exec", "run"), "podman": ("exec", "run"), "docker-compose": ("exec", "run"),
    "poetry": ("run",), "uv": ("run",), "pipenv": ("run",),
    "npm": ("exec", "x"), "pnpm": ("exec", "dlx"), "yarn": ("exec", "dlx"),
}
TAKES_WORDS = {"which", "type", "whereis", "man", "echo", "printf", "grep", "ls", "cat", "head", "tail", "test"}


def check_tail(args):
    """명령이 어디서 시작하는지 모를 때, 뒤쪽 낱말 가운데 규칙이 있는 명령을 찾아 확인."""
    for i in range(len(args)):
        name = command_name(args[i])
        if name in TAKES_WORDS:  # 뒤는 명령이 아니라 찾거나 보여 줄 글
            return None
        if name in RULES or name in SHELLS or name in DB_CLIENTS or name == "python":
            reason = check_words(args[i:], runners=False)
            if reason:
                return reason
        if " " in args[i]:
            reason = check(args[i])
            if reason:
                return reason


def check_su(args, _):
    for i, a in enumerate(args[:-1]):
        if a in ("-c", "--command"):
            return check(args[i + 1])


def check_uv(args, _):
    pos = positionals(args)
    if pos[:1] == ["pip"]:
        return check_pip(args[args.index("pip") + 1:], None)
    if pos[:1] and pos[0] in ("add", "remove"):
        return "패키지 추가·제거"


def check_gh(args, _):
    pos = positionals(args, ("-R", "--repo", "-X", "--method", "-H", "-f", "-F"))
    method = [args[i + 1].upper() for i, a in enumerate(args[:-1]) if a in ("-X", "--method")]
    method += [m.group(1).upper() for m in (re.match(r"(?:-X|--method)=?(\w+)$", a) for a in args) if m]
    if pos[:2] in (["repo", "delete"], ["release", "delete"]) or (pos[:1] == ["api"] and "DELETE" in method):
        return "GitHub 삭제 호출"


def check_perm(args, name):
    short, long = flags(args)
    if "R" in short or "--recursive" in long or (name == "chmod" and any(re.fullmatch(r"[0-7]?777|a\+rwx", a) for a in args)):
        return "권한 재귀 변경·777"


def always(reason):
    return lambda args, name: reason


def when_first(words, reason):
    return lambda args, name: reason if args[:1] and args[0] in words else None


RULES = {
    "rm": check_rm,
    "find": check_find,
    "cp": check_copy, "mv": check_copy,
    "git": check_git,
    "npm": check_node_packages, "pnpm": check_node_packages, "yarn": check_node_packages, "bun": check_node_packages,
    "pip": check_pip, "pipenv": check_pip,
    "uv": check_uv,
    "poetry": when_first(("add", "remove"), "패키지 추가·제거"),
    "docker": check_docker, "podman": check_docker, "docker-compose": check_docker,
    "gh": check_gh,
    "su": check_su, "runuser": check_su,
    "chmod": check_perm, "chown": check_perm,
    "sudo": always("관리자 권한 명령: 사람이 직접 실행"),
    "doas": always("관리자 권한 명령: 사람이 직접 실행"),
    "shutdown": always("시스템 종료"), "reboot": always("시스템 종료"),
    "halt": always("시스템 종료"), "poweroff": always("시스템 종료"),
    "pkill": always("프로세스 일괄 종료"), "killall": always("프로세스 일괄 종료"),
    "crontab": when_first(("-r", "-e"), "예약 작업 변경"),
    "launchctl": when_first(("load", "unload", "bootstrap", "bootout"), "서비스 변경"),
    "systemctl": when_first(("stop", "disable", "mask"), "서비스 변경"),
}


def command_name(word):
    """경로와 판 번호를 뗀 이름. /usr/bin/python3.12 → python, pip3 → pip"""
    return re.sub(r"^(python|pip)[\d.]+$", r"\1", os.path.basename(word))


WRAPPER_VALUE = {"xargs": ("-d", "-a", "-E", "-I", "-L", "-n", "-P", "-s"), "env": ("-u", "-C"), "nice": ("-n",),
                 "ionice": ("-c", "-n"), "timeout": ("-s", "-k"), "stdbuf": ("-i", "-o", "-e"), "caffeinate": ("-t", "-w")}


def unwrap(words):
    """앞에 붙은 VAR=값, env, nohup, timeout 같은 껍데기를 벗긴다."""
    words = list(words)
    while words:
        name = os.path.basename(words[0])
        if words[0] == "function":
            del words[:2]
        elif words[0] == "time":
            words.pop(0)
            while words and words[0].startswith("-"):
                words.pop(0)
        elif words[0] in KEYWORDS or re.match(r"^[A-Za-z_]\w*\+?=", words[0]) or name in ("command", "builtin", "exec", "nohup"):
            words.pop(0)
        elif name in WRAPPER_VALUE:
            words.pop(0)
            while words and (words[0].startswith("-") or re.fullmatch(r"\d+(\.\d+)?[smhd]?|[A-Za-z_]\w*=.*", words[0])):
                opt = words.pop(0)
                if name == "env" and opt == "-S" and words:
                    words[:1] = words[0].split()
                elif opt in WRAPPER_VALUE[name] and words:
                    words.pop(0)
            if name == "xargs" and words and os.path.basename(words[0]) == "rm":
                return ["rm", "--recursive", "(xargs)"]
            if name == "xargs":
                words.append("(xargs)")  # 앞 명령이 넘기는 이름들
        else:
            break
    return words


def shell_script(args):
    """(bash -c "글" 의 글 또는 None, 표준 입력을 명령으로 읽는가)"""
    code = stdin = False
    i = 0
    while i < len(args) and args[i][:1] in ("-", "+") and len(args[i]) > 1:
        a = args[i]
        i += 1
        if a == "--":
            break
        if a in ("--rcfile", "--init-file"):
            i += 1
        elif not a.startswith("--"):
            code, stdin = code or "c" in a, stdin or "s" in a
            i += 1 if "o" in a or "O" in a else 0  # -euo pipefail 의 pipefail
    if code:
        return args[i] if i < len(args) else "", False
    return None, stdin or i >= len(args) or args[i] in ("-", "/dev/stdin")


def python_module(args):
    """python -u -m pip … 에서 (모듈 이름, 그 뒤 낱말). -m 이 없으면 (None, [])."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        m = re.match(r"-[bBdEiIOPqsSuvx]*m(.*)$", args[i])
        if m:
            rest = ([m.group(1)] if m.group(1) else []) + args[i + 1:]
            return (rest[0], rest[1:]) if rest else (None, [])
        if args[i] in ("-c", "-"):
            break
        i += 2 if args[i] in ("-W", "-X") else 1
    return None, []


def check_words(words, depth=0, runners=True):
    """명령 하나를 보고 막을 이유를 돌려준다."""
    words = unwrap(words)
    if not words:
        return None
    name, args = command_name(words[0]), words[1:]
    if name.startswith("mkfs"):
        return "디스크 포맷"
    if name == "python" and python_module(args)[0] == "pip":
        name, args = "pip", python_module(args)[1]
    if (name in SHELLS | {"eval", "source", "."} and any(FETCH.search(a) for a in args)
            or name in INTERPRETERS and args and args[0].startswith("<(") and FETCH.search(args[0])):
        return "원격 스크립트를 바로 실행: 내용을 먼저 확인"
    if name in SHELLS or name == "eval":
        script = " ".join(args) if name == "eval" else shell_script(args)[0]
        return check(script, depth + 1) if script else None
    if name in DB_CLIENTS and SQL_DELETE.search(" ".join(args)):
        return "DB 표·데이터 삭제: 대상 DB가 운영인지 확인 후 사람이 실행"
    if sensitive and (name == "tee" or (name == "sed" and any(a.startswith("-i") for a in args))):
        reason = next(filter(None, map(sensitive.check, positionals(args))), None)
        if reason:
            return reason
    if words[0].startswith("$"):  # $PSQL -c "…" 처럼 이름이 변수면 뒤에 적힌 것으로 판단
        return "DB 표·데이터 삭제: 대상 DB가 운영인지 확인 후 사람이 실행" if SQL_DELETE.search(" ".join(args)) else check_tail(args)
    rule = RULES.get(name)
    reason = rule(args, name) if rule else None
    if not reason and runners and name in RUNNERS:
        first = 0 if RUNNERS[name] is None else next((i + 1 for i, a in enumerate(args) if a in RUNNERS[name]), len(args))
        reason = check_tail(args[first:])
    return reason


def reads_stdin_as_code(words):
    """파이프로 받은 글을 그대로 실행하는 명령인가(curl … | bash)."""
    words = unwrap(words)
    if words and words[0] == "sudo":
        words = unwrap(words[1:])
    if not words:
        return False
    name, args = command_name(words[0]), words[1:]
    if name in SHELLS:
        return shell_script(args)[1]
    return name in INTERPRETERS and (not args or args[0] == "-")


def check(text, depth=0):
    """막을 이유를 돌려준다. 막지 않으면 None."""
    if depth > MAX_DEPTH:
        return "명령이 너무 깊게 겹쳐 있어 확인하지 못함: 나눠서 실행"
    commands, inner = split_commands(text)
    run, fetched, piped_text = [], False, ""
    for cmd in commands:
        names = {command_name(w) for w in unwrap(cmd.words)[:1]}
        used = {command_name(w) for w in cmd.words}  # docker exec -i db psql 처럼 뒤에 나오는 것까지
        if not cmd.piped:
            fetched, piped_text = False, ""
        if cmd.stdin:
            piped_text = "\n".join(body for body, _ in cmd.stdin)
        if fetched and reads_stdin_as_code(cmd.words):
            return "원격 스크립트를 바로 실행: 내용을 먼저 확인"
        if piped_text and used & DB_CLIENTS and SQL_DELETE.search(piped_text):
            return "DB 표·데이터 삭제: 대상 DB가 운영인지 확인 후 사람이 실행"
        if piped_text and (reads_stdin_as_code(cmd.words) and names & SHELLS or used & (SHELLS | {"ssh"}) and not names & SHELLS):
            run.append(piped_text)
        reason = check_words(cmd.words, depth)
        if reason:
            return reason
        if sensitive:
            reason = next(filter(None, map(sensitive.check, cmd.writes)), None)
            if reason:
                return reason
        fetched = fetched or bool(names & {"curl", "wget"})
        if names & {"echo", "printf"}:
            piped_text = " ".join(cmd.words[1:])
    for body in inner + run:
        reason = check(body, depth + 1)
        if reason:
            return reason
    return None


class TooSlow(Exception):
    """LIMIT 안에 판단하지 못함."""


def stop(*_):
    raise TooSlow


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    cmd = str(payload.get("tool_input", {}).get("command", ""))
    timer = hasattr(signal, "setitimer")  # Windows 에는 없음
    try:
        if timer:
            signal.signal(signal.SIGALRM, stop)
            signal.setitimer(signal.ITIMER_REAL, LIMIT)
        reason = check(cmd) if cmd.strip() else None
    except (TooSlow, RecursionError, ValueError, IndexError):  # 확인하지 못한 것을 통과로 치지 않는다
        reason = "명령이 너무 길거나 복잡해 확인하지 못함: 짧게 나눠서 실행"
    finally:
        if timer:
            signal.setitimer(signal.ITIMER_REAL, 0)
    if reason:
        sys.stderr.write(f"[guard] 차단: {reason}\n[guard] 사람에게 확인받고 직접 실행하세요. 다른 방법으로 우회하지 마세요.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
