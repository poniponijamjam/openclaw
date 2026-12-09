"""설치되어 있으면 함께 쓰는 외부 스캐너 (gitleaks: MIT, npm audit).

없으면 건너뛰고, 리포트에 '사용하지 않음'으로 남긴다.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def _which(name: str, env: str) -> str | None:
    return os.environ.get(env) or shutil.which(name)


def run_gitleaks(root: Path):
    from . import rules as R
    from .scanner import Finding, is_supabase_demo_jwt, jwt_payload, mask

    exe = _which("gitleaks", "VIBECHECK_GITLEAKS")
    if not exe:
        return [], "설치되지 않아 사용하지 않음"
    with tempfile.TemporaryDirectory() as td:
        report = Path(td) / "gl.json"
        try:
            proc = subprocess.run(
                [exe, "dir", str(root), "--report-format", "json", "--report-path", str(report),
                 "--exit-code", "0", "--no-banner", "--log-level", "error"],
                capture_output=True, timeout=300,
            )
        except (subprocess.SubprocessError, OSError) as e:
            return [], f"실행 실패: {e.__class__.__name__}"
        if proc.returncode != 0 or not report.exists():
            return [], f"실행 실패(종료 코드 {proc.returncode})"
        try:
            data = json.loads(report.read_text() or "[]")
        except json.JSONDecodeError:
            return [], "결과 해석 실패"
    out = []
    for item in data:
        file = item.get("File", "")
        try:
            rel = str(Path(file).resolve().relative_to(root))
        except ValueError:
            rel = file
        if set(Path(rel).parts) & {"node_modules", ".git"}:
            continue
        secret = item.get("Secret") or item.get("Match") or ""
        if secret.startswith("eyJ") and (is_supabase_demo_jwt(secret) or jwt_payload(secret).get("role") == "anon"):
            continue  # Supabase 로컬 기본 키, anon(공개용) 키
        if secret.startswith("sb_publishable_"):
            continue  # Supabase 공개용(publishable) 키
        line = (item.get("Match") or "").replace(secret, mask(secret)) if secret else item.get("Match", "")
        rule_id = item.get("RuleID", "")
        # generic-api-key는 형식이 정해지지 않은 추정 규칙이라 오탐이 많다: 보통으로 두고 확인을 요청한다
        sev = R.MEDIUM if rule_id == "generic-api-key" else R.CRITICAL
        detail = f"{rule_id} (형식 추정 탐지, 실제 비밀 값인지 확인 필요)" if sev == R.MEDIUM else rule_id
        out.append(
            Finding(R.GITLEAKS_FINDING.id, sev, rel, item.get("StartLine"), line[:200],
                    detail=detail, source="gitleaks")
        )
    return out, f"사용함 ({len(out)}건)"


_NPM_SEV = {"critical": "critical", "high": "high", "moderate": "medium", "low": "low", "info": "low"}


def run_npm_audit(root: Path):
    from . import rules as R
    from .scanner import Finding

    lock = root / "package-lock.json"
    if not lock.exists():
        return [], "package-lock.json 없음, 건너뜀"
    npm = shutil.which("npm")
    if not npm:
        return [], "npm 없음, 건너뜀"
    try:
        proc = subprocess.run(
            [npm, "audit", "--json", "--package-lock-only"], cwd=root, capture_output=True, timeout=180,
        )
        data = json.loads(proc.stdout or b"{}")
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as e:
        return [], f"실행 실패: {e.__class__.__name__}"
    vulns = data.get("vulnerabilities") or {}
    out = []
    for name, v in sorted(vulns.items()):
        sev = _NPM_SEV.get(v.get("severity", "low"), "low")
        via = [x.get("title") for x in v.get("via", []) if isinstance(x, dict) and x.get("title")]
        detail = f"{name} {v.get('range', '')}".strip()
        out.append(
            Finding(R.DEP_VULN.id, sev, "package-lock.json", None,
                    "; ".join(via)[:200] or detail, detail=detail, source="npm audit")
        )
    return out, f"사용함 ({len(out)}개 패키지)"
