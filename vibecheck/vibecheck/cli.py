"""명령줄 실행: python -m vibecheck <폴더> [-o 리포트경로]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report
from .scanner import scan


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vibecheck", description="바이브코딩 웹앱 출시 전 보안 점검")
    p.add_argument("path", help="점검할 프로젝트 폴더")
    p.add_argument("-o", "--out", help="리포트 저장 경로(.html / .md / .json). 생략하면 터미널에 Markdown 출력")
    p.add_argument("--name", help="리포트에 표시할 프로젝트 이름")
    p.add_argument("--deps", action="store_true", help="npm audit로 의존성 취약점도 점검(네트워크 필요)")
    p.add_argument("--no-external", action="store_true", help="gitleaks 등 외부 도구를 쓰지 않음")
    p.add_argument("--fail-on", choices=["critical", "high", "medium", "low", "never"], default="never",
                   help="해당 심각도 이상이 있으면 종료 코드 1 (CI용)")
    a = p.parse_args(argv)

    root = Path(a.path)
    if not root.is_dir():
        print(f"폴더를 찾을 수 없습니다: {root}", file=sys.stderr)
        return 2
    result = scan(root, use_external=not a.no_external, deps=a.deps)
    name = a.name or root.resolve().name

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
