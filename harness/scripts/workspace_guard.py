#!/usr/bin/env python3
"""작업 폴더 검사: 커밋하기 전에 "맞는 저장소, 맞는 브랜치, 내 구역의 파일"인지 확인한다(읽기만 함).

쓰는 법(검사와 커밋은 반드시 && 로 잇는다. ; 로 이으면 검사가 막아도 커밋이 진행된다)
  python3 workspace_guard.py --config workspaces.json --actor claude && npm run verify && git commit -m "..."

설정 파일(workspaces.json) 예시는 harness/workspaces.example.json
- root: 이 행위자가 써야 하는 저장소 폴더(실제 Git 최상위와 같아야 함)
- allowed_paths: 고쳐도 되는 경로 접두어 목록
- protected_branches: 직접 커밋하면 안 되는 브랜치
- 검사 대상 파일: --files 로 주거나, 없으면 스테이징된 파일(git diff --cached). 옮긴 파일은 옛 자리와 새 자리를 모두 본다
- 스테이징된 파일이 없으면 막는다. git commit -a 는 검사 뒤에 파일이 더해지므로 git add 를 먼저 한다
- 통과하면 "guard: pass"를 출력하고 exit 0, 아니면 이유를 출력하고 exit 1
"""
import argparse
import json
import os
import posixpath
import subprocess
import sys


def git(root, *args):
    res = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or "git 명령 실패")
    return res.stdout.strip("\n")


def check(conf, actor, cwd, files=None):
    """문제 목록을 돌려준다. 비어 있으면 통과."""
    ws = conf.get("actors", {}).get(actor)
    if not ws:
        return [f"설정에 행위자 '{actor}'가 없습니다"]
    problems = []
    top = os.path.realpath(git(cwd, "rev-parse", "--show-toplevel"))
    want = os.path.realpath(os.path.expanduser(ws["root"]))
    if top != want:
        problems.append(f"다른 저장소에서 작업 중입니다(기대: {ws['root']})")
    try:
        branch = git(cwd, "symbolic-ref", "--short", "HEAD")  # 커밋 없는 새 저장소에서도 동작
    except RuntimeError:
        branch = None
        problems.append("브랜치 위에 있지 않습니다(detached HEAD). 커밋이 어느 브랜치에도 남지 않습니다")
    if branch in ws.get("protected_branches", ["main"]):
        problems.append(f"보호 브랜치 '{branch}'에 직접 커밋하려고 합니다. 작업 브랜치를 만드세요")
    if files is None:
        files = [f for f in git(cwd, "diff", "--cached", "-z", "--no-renames", "--name-only").split("\0") if f]
        if not files:
            problems.append("커밋할 파일이 없습니다(git add 를 먼저 하세요)")
    else:
        files = [posixpath.normpath(f) for f in files if f]  # backend/../frontend/a.js
        if not files:
            problems.append("--files 뒤에 파일이 없습니다")
    allowed = ws.get("allowed_paths", [])
    for f in files:
        if allowed and not any(f == a.rstrip("/") or f.startswith(a.rstrip("/") + "/") for a in allowed):
            problems.append(f"내 구역 밖의 파일: {f}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", required=True)
    ap.add_argument("--actor", required=True)
    ap.add_argument("--files", nargs="*", help="검사할 파일(저장소 기준 경로)")
    ap.add_argument("--cwd", default=".")
    args = ap.parse_args(argv)
    try:
        with open(args.config, encoding="utf-8") as fh:
            conf = json.load(fh)
    except (OSError, ValueError) as e:
        print(f"guard: 검사하지 못함 — 설정 파일을 읽을 수 없습니다: {e}")
        return 2
    try:
        problems = check(conf, args.actor, args.cwd, args.files)
    except RuntimeError as e:
        problems = [f"Git 정보를 확인하지 못했습니다: {e}"]
    if problems:
        for p in problems:
            print("guard: blocked — " + p)
        return 1
    print("guard: pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
