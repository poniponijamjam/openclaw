"""배포된 사이트를 밖에서 점검한다.

고객이 점검을 맡긴(동의한) 사이트에만 실행한다. 공격 시도는 하지 않고,
누구나 브라우저로 받을 수 있는 공개 응답만 읽는다:
- HTTPS 사용 여부와 보안 헤더
- 실수로 공개된 .env / .git 경로
- 공개된 소스맵(.map)
- 브라우저로 내려가는 JS 번들 안의 비밀 키(코드 점검과 같은 비밀 규칙 사용)
"""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urljoin, urlparse

from . import rules as R

USER_AGENT = "vibecheck/0.1 (pre-launch security check; authorized by site owner)"
TIMEOUT = 10
MAX_BODY = 2_000_000
MAX_SCRIPTS = 15

SECURITY_HEADERS = {
    "content-security-policy": "Content-Security-Policy",
    "x-content-type-options": "X-Content-Type-Options",
    "referrer-policy": "Referrer-Policy",
}
ENV_PATHS = ("/.env", "/.env.local", "/.env.production")
ENV_BODY_RE = re.compile(r"^\s*(export\s+)?[A-Z][A-Z0-9_]{2,}\s*=", re.M)
GIT_PATHS = ("/.git/config", "/.git/HEAD")
GIT_BODY_RE = re.compile(r"^\s*\[core\]|^ref:\s*refs/", re.M)


class _ScriptParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.srcs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            src = dict(attrs).get("src")
            if src:
                self.srcs.append(src)


def _fetch(url: str) -> tuple[int, dict[str, str], str, str]:
    """(상태 코드, 소문자 헤더, 본문, 최종 URL). 연결 실패면 상태 0."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read(MAX_BODY).decode("utf-8", "replace")
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, body, resp.geturl()
    except urllib.error.HTTPError as e:
        try:
            body = e.read(MAX_BODY).decode("utf-8", "replace")
        except Exception:
            body = ""
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body, url
    except Exception:
        return 0, {}, "", url


def _origin(url: str) -> str:
    u = urlparse(url)
    return f"{u.scheme}://{u.netloc}"


def check_site(url: str):
    """사이트 하나를 점검해 (Finding 목록, 상태 메모)를 돌려준다."""
    from .scanner import Finding, _scan_lines  # 순환 import 방지

    findings: list[Finding] = []
    if not re.match(r"^https?://", url):
        url = "https://" + url
    status, headers, body, final = _fetch(url)
    if status == 0:
        return findings, f"접속 실패: {url}"
    label = _origin(final)

    # 1) HTTPS
    if urlparse(final).scheme != "https":
        findings.append(Finding(R.WEB_NO_HTTPS.id, R.WEB_NO_HTTPS.severity, label, None, final))
    elif "strict-transport-security" not in headers:
        findings.append(Finding(R.WEB_MISSING_HEADERS.id, R.LOW, label, None, "Strict-Transport-Security 없음"))

    # 2) 보안 헤더
    missing = [name for key, name in SECURITY_HEADERS.items() if key not in headers]
    framing = "x-frame-options" in headers or "frame-ancestors" in headers.get("content-security-policy", "")
    if not framing:
        missing.append("X-Frame-Options(또는 CSP frame-ancestors)")
    if missing:
        findings.append(Finding(R.WEB_MISSING_HEADERS.id, R.LOW, label, None, ", ".join(missing)))

    origin = _origin(final)

    # 3) 노출 경로: 상태 200 이면서 내용이 실제 .env / git 형식일 때만(SPA가 모든 경로에 index.html을 주는 경우 제외)
    for path in ENV_PATHS:
        st, _, b, _ = _fetch(origin + path)
        if st == 200 and ENV_BODY_RE.search(b) and "<html" not in b[:500].lower():
            names = sorted({m.group(0).split("=")[0].replace("export", "").strip() for m in ENV_BODY_RE.finditer(b)})
            findings.append(Finding(R.WEB_ENV_EXPOSED.id, R.CRITICAL, origin + path, None,
                                    "변수 이름: " + ", ".join(names[:10])))
            break
    for path in GIT_PATHS:
        st, _, b, _ = _fetch(origin + path)
        if st == 200 and GIT_BODY_RE.search(b) and "<html" not in b[:500].lower():
            findings.append(Finding(R.WEB_GIT_EXPOSED.id, R.HIGH, origin + path, None, b.strip().splitlines()[0][:120]))
            break

    # 4) 같은 출처 JS 번들: 비밀 키, 소스맵
    parser = _ScriptParser()
    try:
        parser.feed(body)
    except Exception:
        pass
    scripts = []
    for src in parser.srcs:
        full = urljoin(final, src)
        if _origin(full) == origin and full not in scripts:
            scripts.append(full)
    map_found = False
    for js_url in scripts[:MAX_SCRIPTS]:
        st, h, js, _ = _fetch(js_url)
        if st != 200 or not js:
            continue
        rel = PurePosixPath("web") / urlparse(js_url).path.lstrip("/")
        before = len(findings)
        # 압축된 번들은 한 줄이 매우 길어 줄 단위 규칙이 건너뛰므로 구분자마다 줄을 나눈다
        _scan_lines(rel, re.sub(r"([;,{}])", r"\1\n", js), findings)
        # 번들에서는 비밀 규칙만 남긴다(코드 스타일 규칙은 압축 코드에서 오탐이 많음)
        findings[before:] = [
            Finding(f.rule_id, f.severity, js_url, None, f.snippet, detail="브라우저로 내려가는 JS 번들에서 발견", source="web")
            for f in findings[before:]
            if f.rule_id.startswith("secret.") and f.rule_id != "secret.generic_assignment"
        ]
        if not map_found:
            map_ref = re.search(r"//[#@]\s*sourceMappingURL=(\S+)\s*$", js[-500:])
            map_url = urljoin(js_url, map_ref.group(1)) if map_ref and not map_ref.group(1).startswith("data:") else js_url + ".map"
            mst, _, mbody, _ = _fetch(map_url)
            if mst == 200 and '"sources"' in mbody[:5000]:
                findings.append(Finding(R.WEB_SOURCEMAP_EXPOSED.id, R.MEDIUM, map_url, None, "원본 소스 코드가 공개됨"))
                map_found = True

    for f in findings:
        f.source = "web"
    return findings, f"점검함: {origin} (JS 파일 {min(len(scripts), MAX_SCRIPTS)}개)"
