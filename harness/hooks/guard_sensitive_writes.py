#!/usr/bin/env python3
"""PreToolUse(Write|Edit) 훅: 비밀값 파일과 AI 도구 설정 파일에 쓰는 것을 막는다.

- .env, 키·인증서 파일, credentials, AI 도구 권한 설정 파일, 이 훅 파일 자체에 쓰면 exit 2로 차단
- .env.example 같은 예시 파일은 허용. 프로젝트의 .npmrc 도 허용(토큰이 들어가면 공개 전 검사가 찾음)
"""
import json
import re
import sys

SENSITIVE = re.compile(
    r"((^|/)\.env(\.[\w.-]+)?$|(^|/)\.envrc$|(^|/)\.claude/settings(\.local)?\.json$|(^|/)\.(ssh|aws|gnupg|kube)/"
    r"|(^|/)\.(netrc|pypirc)$|^(~|/root|/(home|Users)/[^/]+)/\.npmrc$|(^|/)id_(rsa|dsa|ed25519|ecdsa)$|(^|/)credentials(\.\w+)?$"
    r"|(^|/)secrets?\.(json|ya?ml|toml|env)$|(^|/)service-account[\w-]*\.json$|\.(pem|key|p12|pfx|keystore|jks)$"
    r"|(^|/)harness/(hooks|git-hooks)/)"
)
TEMPLATE = re.compile(r"\.(example|sample|template)(\.\w+)?$")


def check(path):
    if not path or TEMPLATE.search(path):
        return None
    if SENSITIVE.search(path):
        return f"민감 파일 쓰기: {path}"
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if payload.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
        return 0
    reason = check(str(payload.get("tool_input", {}).get("file_path", "")))
    if reason:
        sys.stderr.write(f"[guard] 차단: {reason}\n[guard] 비밀값·권한 설정은 사람이 직접 고치세요.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
