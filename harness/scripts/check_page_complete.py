#!/usr/bin/env python3
"""화면을 "끝까지" 확인: 상태 코드만이 아니라 HTML 끝 태그와 금지 문구까지 본다.

쓰는 법
  python3 check_page_complete.py http://localhost:8080/ http://localhost:8080/list
  python3 check_page_complete.py --file urls.txt --forbid "Exception" --forbid "예시 글"

- 각 주소에서: 상태 코드 2xx, 응답 끝에 </html>(HTML일 때), 금지 문구 없음
- 하나라도 실패하면 exit 1
- 서버 로그는 이 스크립트가 보지 않는다. QA 때 로그도 따로 확인한다.
"""
import argparse
import sys
import urllib.error
import urllib.request


def check(url, forbid, timeout=15):
    problems = []
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            status = res.status
            ctype = res.headers.get("Content-Type", "")
            body = res.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return [f"상태 코드 {e.code}"]
    except (urllib.error.URLError, OSError) as e:
        return [f"열리지 않음: {getattr(e, 'reason', e)}"]
    if not 200 <= status < 300:
        problems.append(f"상태 코드 {status}")
    if "html" in ctype.lower() and not body.rstrip().lower().endswith("</html>"):
        problems.append("끝 태그 </html> 없음(화면이 중간에 끊겼을 수 있음)")
    for word in forbid:
        if word in body:
            problems.append(f"금지 문구 발견: {word}")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--file", help="한 줄에 주소 하나")
    ap.add_argument("--forbid", action="append", default=[], help="나오면 안 되는 문구(여러 번 가능)")
    args = ap.parse_args(argv)
    urls = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            urls += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if not urls:
        ap.error("확인할 주소가 없습니다")
    failed = 0
    for url in urls:
        problems = check(url, args.forbid)
        print(("통과 " if not problems else "실패 ") + url + ("" if not problems else " — " + "; ".join(problems)))
        failed += bool(problems)
    print(f"결과: {len(urls) - failed}/{len(urls)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
