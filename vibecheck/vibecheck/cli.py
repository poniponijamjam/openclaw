"""명령줄 실행: python -m vibecheck <폴더> [--url 배포주소] [-o 리포트경로]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report
from . import rules as R
from .scanner import ScanResult, scan
from .web import check_site


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vibecheck", description="바이브코딩 웹앱 출시 전 보안 점검")
    p.add_argument("path", nargs="?", help="점검할 프로젝트 폴더(생략하면 --url 점검만)")
    p.add_argument("--url", help="배포된 사이트 주소도 밖에서 점검(사이트 주인이 동의한 경우에만 사용)")
    p.add_argument("-o", "--out", help="리포트 저장 경로(.html / .md / .json). 생략하면 터미널에 Markdown 출력")
    p.add_argument("--name", help="리포트에 표시할 프로젝트 이름")
    p.add_argument("--deps", action="store_true", help="npm audit로 의존성 취약점도 점검(네트워크 필요)")
    p.add_argument("--no-external", action="store_true", help="gitleaks 등 외부 도구를 쓰지 않음")
    p.add_argument("--fail-on", choices=["critical", "high", "medium", "low", "never"], default="never",
                   help="해당 심각도 이상이 있으면 종료 코드 1 (CI용)")
    a = p.parse_args(argv)

    if not a.path and not a.url:
        p.error("점검할 폴더나 --url 중 하나는 필요합니다")
    if a.path:
        root = Path(a.path)
        if not root.is_dir():
            print(f"폴더를 찾을 수 없습니다: {root}", file=sys.stderr)
            return 2
        result = scan(root, use_external=not a.no_external, deps=a.deps)
        name = a.name or root.resolve().name
    else:
        result = ScanResult(root=a.url)
        name = a.name or a.url
    if a.url:
        web_findings, status = check_site(a.url)
        result.tools["배포 사이트 점검"] = status
        if status.startswith("접속 실패") and not a.path:
            print(f"사이트에 접속하지 못했습니다: {a.url}", file=sys.stderr)
            return 2
        result.findings = sorted(
            result.findings + web_findings,
            key=lambda f: (R.SEVERITY_ORDER[f.severity], f.rule_id, f.file, f.line or 0),
        )

    if a.out:
        out = Path(a.out)
        if out.suffix == ".html":
            out.write_text(report.to_html(result, name), "utf-8")
        elif out.suffix == ".json":
            out.write_text(report.to_json(result), "utf-8")
        else:
            out.write_text(report.to_markdown(result, name), "utf-8")
        print(f"{name}: {result.score}점 ({result.grade}) · {result.verdict} · 발견 {len(result.findings)}건 → {out}")
    else:
        print(report.to_markdown(result, name))

    order = ["critical", "high", "medium", "low"]
    if a.fail_on != "never":
        limit = order.index(a.fail_on)
        if any(order.index(f.severity) <= limit for f in result.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
