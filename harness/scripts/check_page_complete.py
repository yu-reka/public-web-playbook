#!/usr/bin/env python3
"""화면을 "끝까지" 확인: 상태 코드만이 아니라 HTML 끝 태그와 금지 문구까지 본다.

쓰는 법
  python3 check_page_complete.py http://localhost:8080/ http://localhost:8080/list
  python3 check_page_complete.py --file urls.txt --forbid "Exception" --forbid "예시 글"

- 각 주소에서: 상태 코드 2xx, 응답이 끝까지 옴, 응답 끝에 </html>(HTML일 때), 금지 문구 없음
- 다른 주소로 옮겨지면(예: 로그인 화면) 실패로 본다. 옮겨지는 것이 맞는 주소면 --allow-redirect
- 하나라도 실패하면 exit 1. 한 주소에서 문제가 나도 나머지 주소는 계속 확인한다
- 서버 로그는 이 스크립트가 보지 않는다. QA 때 로그도 따로 확인한다.
"""
import argparse
import http.client
import re
import sys
import urllib.error
import urllib.parse
import urllib.request


def without_tail_comments(html):
    """서버가 끝에 붙이는 <!-- 12ms --> 같은 주석을 뗀 글."""
    html = html.rstrip()
    while html.endswith("-->") and "<!--" in html:
        html = html[:html.rindex("<!--")].rstrip()
    return html


def ascii_url(url):
    """한글이 든 주소를 보낼 수 있는 모양으로 바꾼다. http(s) 주소가 아니면 ValueError."""
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ValueError("http:// 또는 https:// 로 시작하는 주소가 아님")
    host = p.netloc if p.netloc.isascii() else p.hostname.encode("idna").decode("ascii") + (f":{p.port}" if p.port else "")
    keep = "/%:@!$&'()*+,;=~-._"
    return urllib.parse.urlunsplit((p.scheme, host, urllib.parse.quote(p.path, safe=keep),
                                    urllib.parse.quote(p.query, safe=keep + "?"), ""))


def decode(body, header_charset):
    m = re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", body[:2048], re.I)
    for name in (header_charset, m and m.group(1).decode("ascii", "ignore")):
        try:
            if name:
                return body.decode(name, errors="replace")
        except LookupError:
            continue
    return body.decode("utf-8", errors="replace")


def moved_to(asked, final):
    """화면이 다른 주소로 옮겨졌으면 그 주소. http→https, 끝의 / 차이는 같은 주소로 본다."""
    a, b = urllib.parse.urlsplit(asked), urllib.parse.urlsplit(final)
    if a.hostname != b.hostname:
        return f"{b.hostname}{b.path}"
    return None if a.path.rstrip("/") == b.path.rstrip("/") else b.path


def check(url, forbid, timeout=15, allow_redirect=False):
    try:
        target = ascii_url(url)
        with urllib.request.urlopen(target, timeout=timeout) as res:
            status, final = res.status, res.geturl()
            ctype = res.headers.get("Content-Type", "")
            body = decode(res.read(), res.headers.get_content_charset())
    except urllib.error.HTTPError as e:
        return [f"상태 코드 {e.code}"]
    except http.client.IncompleteRead:
        return ["응답이 중간에 끊김(받기로 한 길이보다 짧음)"]
    except (http.client.HTTPException, OSError, ValueError) as e:
        return [f"열리지 않음: {getattr(e, 'reason', None) or e}"]
    problems = []
    if not 200 <= status < 300:
        problems.append(f"상태 코드 {status}")
    where = moved_to(target, final)
    if where and not allow_redirect:
        problems.append(f"다른 주소로 옮겨짐({where}). 원래 화면은 확인하지 못함")
    if "html" in ctype.lower() and not without_tail_comments(body).lower().endswith("</html>"):
        problems.append("끝 태그 </html> 없음(화면이 중간에 끊겼을 수 있음)")
    return problems + [f"금지 문구 발견: {word}" for word in forbid if word in body]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--file", help="한 줄에 주소 하나")
    ap.add_argument("--forbid", action="append", default=[], help="나오면 안 되는 문구(여러 번 가능)")
    ap.add_argument("--allow-redirect", action="store_true", help="다른 주소로 옮겨져도 실패로 보지 않음")
    args = ap.parse_args(argv)
    urls = list(args.urls)
    if args.file:
        with open(args.file, encoding="utf-8-sig") as fh:
            urls += [l.strip() for l in fh if l.strip() and not l.startswith("#")]
    if not urls:
        ap.error("확인할 주소가 없습니다")
    failed = 0
    for url in urls:
        problems = check(url, args.forbid, allow_redirect=args.allow_redirect)
        print(("통과 " if not problems else "실패 ") + url + ("" if not problems else " — " + "; ".join(problems)))
        failed += bool(problems)
    print(f"결과: {len(urls) - failed}/{len(urls)} 통과")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
