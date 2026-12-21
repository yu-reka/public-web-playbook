#!/usr/bin/env python3
"""PreToolUse(Bash) 훅: 되돌리기 어려운 명령을 막고 사람에게 직접 실행을 안내한다.

동작
- 표준 입력으로 받은 훅 JSON에서 Bash 명령을 꺼내 규칙과 비교한다.
- 걸리면 exit 2(차단). 이유는 stderr로 AI 도구에 전달된다. 아니면 exit 0.
- 규칙은 명령 단위(&&, ||, ;, |, 줄바꿈)로 본다. 원격 스크립트 파이프만 전체 문자열로 본다.
- git commit -m "..." 의 메시지 본문은 검사하지 않는다(메시지에 rm 같은 단어가 있어도 오차단하지 않게).
- /tmp 아래 리터럴 경로만 지우는 rm -r 은 허용한다.

프로젝트에 맞게 RULES를 더하거나 빼서 쓴다. 차단은 "사람이 확인하고 직접 실행"하라는 뜻이지,
다른 방법으로 우회하라는 뜻이 아니다.
"""
import json
import re
import sys

B = r"(^|[\s;&|(`])"  # 명령이 시작하는 경계
RM_RECURSIVE = B + r"rm (?:-[a-zA-Z]+ |--\w+ )*?(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b"
TMP_ROOTS = ("/tmp/", "/private/tmp/")

RULES = [
    # 삭제
    (RM_RECURSIVE, "폴더 재귀 삭제: 삭제 대상(Git이 추적하지 않는 DB·업로드 포함)을 확인한 뒤 사람이 실행"),
    (B + r"find\b.* -delete\b", "find -delete 일괄 삭제"),
    (B + r"find\b.*-exec rm\b", "find -exec rm 일괄 삭제"),
    # git 작업물·이력 손실
    (r"\bgit push\b.*( -f\b|--force\b|--force-with-lease\b|--delete\b| :[\w./-]+)", "강제 push·원격 브랜치 삭제"),
    (r"\bgit reset\b.*--hard\b", "git reset --hard: 작업물 손실"),
    (r"\bgit clean\b.*-[a-zA-Z]*f", "git clean -f: 추적 안 되는 파일 손실"),
    (r"\bgit branch\b.*( -D\b|--delete --force)", "병합 안 된 브랜치 강제 삭제"),
    (r"\bgit checkout (-- |\.( |$)|-f\b|--force\b)", "작업 변경 폐기"),
    (r"\bgit restore\b(?!.*--staged)", "작업 변경 폐기"),
    (r"\bgit stash (drop|clear)\b", "보관한 변경 손실"),
    (r"\bgit worktree remove\b", "작업 폴더 삭제: Git 제외 파일(개발 DB·업로드)까지 지워질 수 있음"),
    # 의존성 변경
    (B + r"(npm|pnpm) (install|i|add) (?:-\S+ )*(?![-&|;])\S", "패키지 추가: 의존성 변경은 사람 확인 (npm install·npm ci 단독은 허용)"),
    (B + r"(npm|yarn|pnpm) (uninstall|remove|rm|un)\b", "패키지 제거"),
    (B + r"yarn add\b", "패키지 추가"),
    (B + r"pip3? install (?!.*(-r|--requirement) )(?!-e \.)(?:-\S+ )*(?![-&|;])\S", "pip 패키지 추가 (-r requirements, -e . 는 허용)"),
    # 시스템·운영
    (B + r"sudo\b", "관리자 권한 명령: 사람이 직접 실행"),
    (B + r"(shutdown|reboot|halt|mkfs)\b", "시스템 종료·포맷"),
    (B + r"(pkill|killall)\b", "프로세스 일괄 종료"),
    (B + r"(chmod -R|chown -R|chmod (-\S+ )*[0-7]*777)\b", "권한 재귀 변경·777"),
    (B + r"(crontab (-r|-e)|launchctl (load|unload|bootstrap|bootout)|systemctl (stop|disable|mask))\b", "서비스·스케줄러 변경"),
    (B + r"docker (system prune|volume (rm|prune))\b", "docker 데이터 일괄 삭제"),
    (B + r"gh (repo delete|release delete)\b", "GitHub 삭제 호출"),
    (r"\b(DROP (TABLE|DATABASE|SCHEMA)|TRUNCATE)\b", "DB 표·데이터 삭제: 대상 DB가 운영인지 확인 후 사람이 실행"),
]
WHOLE_RULES = [
    (r"\b(curl|wget)\b[^|]*\| ?(sudo )?(sh|bash|zsh|python3?|node)\b", "원격 스크립트를 바로 실행: 내용을 먼저 확인"),
]


def strip_commit_messages(text):
    """git commit/tag -m '...' 메시지 본문은 검사에서 뺀다($( ) 나 ` 를 품은 큰따옴표 메시지는 남김)."""
    def repl(m):
        msg = m.group(2)
        if msg.startswith('"') and re.search(r"\$\(|`", msg):
            return m.group(0)
        return m.group(1) + "MSG"
    return re.sub(
        r"(\bgit\s+(?:commit|tag)\b[^;&|\n]*?\s(?:-m|--message)(?:=|\s+))(\"(?:[^\"\\]|\\.)*\"|'[^']*')",
        repl, text, flags=re.S)


def norm(s):
    s = re.sub(r"\s+", " ", s)
    return re.sub(r"\bgit (-C \S+ |--no-pager )+", "git ", s).strip()


def rm_targets_all_tmp(segment):
    toks = segment.split(" ")
    if "rm" not in toks:
        return False
    args = [t.strip("'\"") for t in toks[toks.index("rm") + 1:] if t and not t.startswith("-")]
    if not args:
        return False
    for a in args:
        if not a.startswith(TMP_ROOTS) or ".." in a or re.search(r"[*?$`~{]", a):
            return False
        rest = next(a[len(r):] for r in TMP_ROOTS if a.startswith(r))
        if not rest.strip("/"):
            return False
    return True


def check(cmd):
    """막을 이유를 돌려준다. 막지 않으면 None."""
    text = strip_commit_messages(cmd.replace("\\\n", " "))
    whole = norm(text)
    for pattern, reason in WHOLE_RULES:
        if re.search(pattern, whole):
            return reason
    for seg in (norm(p) for p in re.split(r"&&|\|\||;|\||\n", text)):
        if not seg:
            continue
        for pattern, reason in RULES:
            if re.search(pattern, seg, flags=re.I if "DROP" in pattern else 0):
                if pattern == RM_RECURSIVE and rm_targets_all_tmp(seg):
                    continue
                return reason
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if payload.get("tool_name") != "Bash":
        return 0
    cmd = str(payload.get("tool_input", {}).get("command", ""))
    reason = check(cmd) if cmd.strip() else None
    if reason:
        sys.stderr.write(f"[guard] 차단: {reason}\n[guard] 사람에게 확인받고 직접 실행하세요. 다른 방법으로 우회하지 마세요.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
