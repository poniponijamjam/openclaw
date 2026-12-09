"""점검 결과를 한국어 Markdown / HTML 리포트로 만든다."""

from __future__ import annotations

import datetime as _dt
import html
import json
from collections import OrderedDict

from . import __version__
from . import rules as R
from .scanner import ScanResult

SCOPE_NOTE = (
    "이 리포트는 자동 규칙 점검 결과입니다. 침투 테스트, 보안 인증, 법률 검토가 아니며, 점검 규칙에 없는 문제는 "
    "찾지 못할 수 있습니다. 탐지 결과 중 일부는 실제 위험이 아닌 오탐일 수 있으니 위치를 직접 확인해 주세요."
)


def _group(result: ScanResult):
    groups: "OrderedDict[str, list]" = OrderedDict()
    for f in result.findings:
        groups.setdefault(f.rule_id, []).append(f)
    return groups


def _loc(f) -> str:
    return f"{f.file}:{f.line}" if f.line else f.file


def combined_prompt(result: ScanResult) -> str:
    groups = _group(result)
    if not groups:
        return ""
    parts = [
        "아래는 출시 전 보안 점검에서 나온 문제 목록이야. 심각도 순서대로 하나씩 고쳐줘. "
        "각 항목을 고친 뒤 무엇을 바꿨는지 짧게 알려주고, 동작이 바뀌는 수정이나 판단이 필요한 부분은 고치기 전에 나에게 물어봐줘.\n"
    ]
    for i, (rid, items) in enumerate(groups.items(), 1):
        rule = R.ALL_RULES[rid]
        locs = ", ".join(_loc(f) for f in items[:8])
        if len(items) > 8:
            locs += f" 외 {len(items) - 8}곳"
        parts.append(f"{i}. [{R.SEVERITY_KO[items[0].severity]}] {rule.title}\n   위치: {locs}\n   요청: {rule.fix_prompt}\n")
    return "\n".join(parts)


def to_markdown(result: ScanResult, project_name: str | None = None) -> str:
    name = project_name or result.root
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# 출시 전 보안 점검 리포트: {name}",
        "",
        f"- 점검 일시: {now}",
        f"- 점검 파일 수: {result.files_scanned}",
        f"- 점수: {result.score}점 / 100 (등급 {result.grade})",
        f"- 판정: {result.verdict}",
        f"- 발견 항목: 치명 {result.count(R.CRITICAL)} · 높음 {result.count(R.HIGH)} · 보통 {result.count(R.MEDIUM)} · 낮음 {result.count(R.LOW)}",
        "",
        "> " + SCOPE_NOTE,
        "",
    ]
    groups = _group(result)
    if not groups:
        lines += ["## 결과", "", "점검 규칙에 걸린 항목이 없습니다.", ""]
    else:
        lines += ["## 발견 항목", ""]
        for i, (rid, items) in enumerate(groups.items(), 1):
            rule = R.ALL_RULES[rid]
            lines += [
                f"### {i}. [{R.SEVERITY_KO[items[0].severity]}] {rule.title}",
                "",
                f"**왜 위험한가:** {rule.explain}",
                "",
                f"**고치는 방법:** {rule.fix}",
                "",
                "**위치:**",
                "",
            ]
            for f in items:
                extra = f" ({f.detail})" if f.detail else ""
                src = f" [{f.source}]" if f.source != "vibecheck" else ""
                snippet = f" — `{f.snippet}`" if f.snippet else ""
                lines.append(f"- `{_loc(f)}`{extra}{src}{snippet}")
            lines += ["", "**AI 코딩 도구에 붙여넣을 수정 요청:**", "", "```", rule.fix_prompt, "```", ""]
        lines += ["## 한 번에 붙여넣는 전체 수정 요청", "", "```", combined_prompt(result), "```", ""]
    lines += ["## 사용한 점검 도구", "", f"- vibecheck 자체 규칙 {len(R.ALL_RULES)}개 (v{__version__})"]
    for tool, status in result.tools.items():
        lines.append(f"- {tool}: {status}")
    lines.append("")
    return "\n".join(lines)


_CSS = """
:root{--bg:#f7f6f3;--fg:#1d1c1a;--mute:#6a665f;--card:#fff;--line:#e4e0d8;--crit:#b3261e;--high:#c2410c;--med:#a16207;--low:#4b5563;--ok:#15803d;--code:#f1efe9}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#161514;--fg:#ece8e2;--mute:#a39d94;--card:#201e1c;--line:#36322d;--crit:#f2867f;--high:#fb923c;--med:#facc15;--low:#9ca3af;--ok:#4ade80;--code:#2a2724}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.65 -apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif}
.wrap{max-width:820px;margin:0 auto;padding:24px 16px 64px}h1{font-size:22px;margin:0 0 6px}h2{font-size:18px;margin:36px 0 10px}h3{font-size:16px;margin:0 0 8px}
.sub{color:var(--mute);font-size:13px}.hero{display:flex;gap:16px;flex-wrap:wrap;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin:16px 0}
.grade{font-size:44px;font-weight:800;width:84px;height:84px;border-radius:16px;display:flex;align-items:center;justify-content:center;border:2px solid currentColor}
.g-A,.g-B{color:var(--ok)}.g-C{color:var(--med)}.g-D{color:var(--high)}.g-F{color:var(--crit)}
.counts{display:flex;gap:8px;flex-wrap:wrap;margin-top:6px}.pill{border:1px solid var(--line);border-radius:99px;padding:1px 10px;font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:12px 0}
.sev{font-size:12px;font-weight:700;border-radius:6px;padding:1px 7px;margin-right:6px;color:#fff}
.s-critical{background:var(--crit)}.s-high{background:var(--high)}.s-medium{background:var(--med)}.s-low{background:var(--low)}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .sev{color:#111}}
ul{padding-left:18px;margin:6px 0}code,pre{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}
code{background:var(--code);border-radius:4px;padding:0 4px;word-break:break-all}pre{background:var(--code);border-radius:8px;padding:10px 12px;white-space:pre-wrap;word-break:break-word;margin:6px 0}
.note{border-left:3px solid var(--med);padding:6px 12px;background:var(--card);border-radius:0 8px 8px 0;font-size:13.5px}
button{font:inherit;font-size:13px;border:1px solid var(--line);background:var(--card);color:var(--fg);border-radius:8px;padding:3px 10px;cursor:pointer}
"""

_JS = """
document.querySelectorAll('button[data-copy]').forEach(b=>b.addEventListener('click',()=>{
 const t=document.getElementById(b.dataset.copy).textContent;
 (navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{b.textContent='복사됨'},()=>{b.textContent='복사 실패'});
 setTimeout(()=>{b.textContent='복사'},1500);}));
"""


def to_html(result: ScanResult, project_name: str | None = None) -> str:
    e = html.escape
    name = project_name or result.root
    now = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    groups = _group(result)
    out = [
        "<!doctype html><html lang='ko'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        f"<title>보안 점검 리포트 - {e(name)}</title><style>{_CSS}</style></head><body><div class='wrap'>",
        f"<h1>출시 전 보안 점검 리포트</h1><div class='sub'>{e(name)} · {now} · 파일 {result.files_scanned}개 점검</div>",
        f"<div class='hero'><div class='grade g-{result.grade}'>{result.grade}</div><div>",
        f"<div style='font-size:20px;font-weight:700'>{result.score}점 · {e(result.verdict)}</div><div class='counts'>",
    ]
    for sev in (R.CRITICAL, R.HIGH, R.MEDIUM, R.LOW):
        out.append(f"<span class='pill'><span class='sev s-{sev}'>{R.SEVERITY_KO[sev]}</span>{result.count(sev)}</span>")
    out.append("</div></div></div>")
    out.append(f"<div class='note'>{e(SCOPE_NOTE)}</div>")

    if not groups:
        out.append("<h2>결과</h2><p>점검 규칙에 걸린 항목이 없습니다.</p>")
    else:
        out.append("<h2>발견 항목</h2>")
        for i, (rid, items) in enumerate(groups.items(), 1):
            rule = R.ALL_RULES[rid]
            sev = items[0].severity
            out.append(f"<div class='card'><h3><span class='sev s-{sev}'>{R.SEVERITY_KO[sev]}</span>{i}. {e(rule.title)}</h3>")
            out.append(f"<p><b>왜 위험한가</b><br>{e(rule.explain)}</p><p><b>고치는 방법</b><br>{e(rule.fix)}</p><b>위치</b><ul>")
            for f in items:
                extra = f" ({e(f.detail)})" if f.detail else ""
                src = f" <span class='sub'>[{e(f.source)}]</span>" if f.source != "vibecheck" else ""
                snip = f"<br><code>{e(f.snippet)}</code>" if f.snippet else ""
                out.append(f"<li><code>{e(_loc(f))}</code>{extra}{src}{snip}</li>")
            pid = f"p{i}"
            out.append(
                f"</ul><b>AI 코딩 도구에 붙여넣을 수정 요청</b> <button data-copy='{pid}'>복사</button>"
                f"<pre id='{pid}'>{e(rule.fix_prompt)}</pre></div>"
            )
        out.append(
            "<h2>한 번에 붙여넣는 전체 수정 요청</h2><button data-copy='pall'>복사</button>"
            f"<pre id='pall'>{e(combined_prompt(result))}</pre>"
        )
    out.append("<h2>사용한 점검 도구</h2><ul>")
    out.append(f"<li>vibecheck 자체 규칙 {len(R.ALL_RULES)}개 (v{__version__})</li>")
    for tool, status in result.tools.items():
        out.append(f"<li>{e(tool)}: {e(status)}</li>")
    out.append(f"</ul></div><script>{_JS}</script></body></html>")
    return "".join(out)


def to_json(result: ScanResult) -> str:
    return json.dumps(
        {
            "root": result.root,
            "score": result.score,
            "grade": result.grade,
            "verdict": result.verdict,
            "files_scanned": result.files_scanned,
            "tools": result.tools,
            "findings": [
                {
                    "rule_id": f.rule_id, "severity": f.severity, "title": f.rule.title, "file": f.file,
                    "line": f.line, "snippet": f.snippet, "detail": f.detail, "source": f.source,
                }
                for f in result.findings
            ],
        },
        ensure_ascii=False,
        indent=2,
    )
