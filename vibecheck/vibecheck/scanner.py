"""저장소(또는 압축 해제한 폴더)를 훑어 점검 결과를 만든다."""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from . import rules as R
from .external import run_gitleaks, run_npm_audit

SKIP_DIRS = {
    "node_modules", ".git", ".next", ".nuxt", ".svelte-kit", ".turbo", ".vercel", ".netlify",
    "dist", "build", "out", "coverage", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    "vendor", "Pods", ".expo", ".cache", ".idea", ".vscode",
}
SKIP_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb", "poetry.lock", "Cargo.lock"}
TEXT_EXT = {
    ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".py", ".rb", ".php",
    ".go", ".java", ".kt", ".cs", ".html", ".json", ".yml", ".yaml", ".toml", ".env", ".sql", ".rules",
    ".sh", ".txt", ".md", ".ini", ".cfg", ".conf", ".xml", ".swift", ".dart",
}
MAX_BYTES = 1_000_000
PLACEHOLDER_RE = re.compile(
    r"(?i)(your[_\-]|xxx|<|example|changeme|change_me|placeholder|dummy|sample|replace|todo|\*\*\*|test123|password123?$"
    r"|^env\(|^\$\{|^\$[A-Z_]|process\.env|os\.environ)"
)
IGNORE_MARK = "vibecheck:ignore"
ENV_FILE_RE = re.compile(r"^\.env(\..+)?$")
ENV_TEMPLATE_RE = re.compile(r"(?i)\.(example|sample|template|dist|defaults?)$")
TEST_PATH_RE = re.compile(
    r"(?i)(^|/)(tests?|__tests__|e2e|cypress|playwright|fixtures?|mocks?|__mocks__|docs?)(/|$)"
    r"|\.(test|spec|stories)\.[a-z]+$|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.mdx?$"
)
# 비밀 규칙(구체적인 키 형식)은 테스트·문서에서도 검사하고, 그 외 코드 규칙은 건너뛴다
ALWAYS_RULE_PREFIXES = ("secret.", "env.")
SKIP_IN_TESTS = {"secret.generic_assignment"}
# 알려진 안전 사용: shadcn/ui chart.tsx는 CSS 변수를 <style>에 넣으려고 dangerouslySetInnerHTML을 쓴다
SAFE_FILES = {
    "code.dangerous_html": re.compile(r"(^|/)components/ui/chart\.(t|j)sx$|(^|/)sanitize[^/]*$"),
    # 문서와 예시 파일은 변수 이름을 설명할 뿐 값을 담지 않는다(12/26 Next.js 표본). 실제 키 값은 secret.* 규칙이 따로 잡는다
    "env.public_prefix_secret": re.compile(r"(?i)\.(md|mdx|txt)$|\.(example|sample|template)$|(^|/)docs?/"),
}
# 자리표시자 값(ghp_xxxx..., sk-****)은 실제 키가 아니다
FILLER_VALUE_RE = re.compile(r"x{6,}|X{6,}|\*{4,}|0{12,}|\.{6,}")
PUBLIC_ENV_PREFIX_RE = re.compile(r"^(NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|PUBLIC|NUXT_PUBLIC|GATSBY)_")
# 접두사가 없어도 성격상 공개되는 값 (Lovable 등이 자동 생성하는 .env에 흔함)
PUBLIC_ENV_NAME_RE = re.compile(r"(?:_URL|_PROJECT_ID|_PROJECT_REF|_PUBLISHABLE_KEY|_ANON_KEY)$")
# 사용자 입력이 아닌 관리용 스크립트 경로: 코드 패턴 규칙의 심각도를 한 단계 낮춘다
ADMIN_SCRIPT_RE = re.compile(r"(?i)(^|/)(scripts?|tools?|verification|bin|seed|seeds)(/|$)")
_DOWNGRADE = {R.CRITICAL: R.HIGH, R.HIGH: R.MEDIUM, R.MEDIUM: R.LOW, R.LOW: R.LOW}
SERVER_PATH_PARTS = {"api", "server", "servers", "functions", "supabase", "scripts", "backend", "workers", "edge-functions", "migrations"}


@dataclass
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int | None = None
    snippet: str = ""
    detail: str = ""
    source: str = "vibecheck"

    @property
    def rule(self) -> R.Rule:
        return R.ALL_RULES[self.rule_id]

    def key(self):
        return (self.rule_id, self.file, self.line, self.detail)


@dataclass
class ScanResult:
    root: str
    files_scanned: int = 0
    findings: list[Finding] = field(default_factory=list)
    tools: dict[str, str] = field(default_factory=dict)  # 외부 도구 이름 -> 상태 메모

    @property
    def score(self) -> int:
        # 같은 규칙이 여러 번 나와도 감점은 규칙당 최대 2회까지만 반영 (한 원인으로 점수가 0이 되는 것 방지)
        counted: dict[str, int] = {}
        total = 0
        for f in self.findings:
            n = counted.get(f.rule_id, 0)
            if n < 2:
                total += R.SEVERITY_PENALTY[f.severity]
                counted[f.rule_id] = n + 1
        return max(0, 100 - total)

    @property
    def grade(self) -> str:
        s = self.score
        if s >= 90:
            return "A"
        if s >= 75:
            return "B"
        if s >= 60:
            return "C"
        if s >= 40:
            return "D"
        return "F"

    def count(self, severity: str) -> int:
        return sum(1 for f in self.findings if f.severity == severity)

    @property
    def verdict(self) -> str:
        if self.count(R.CRITICAL):
            return "출시 보류"
        if self.count(R.HIGH):
            return "수정 후 출시"
        return "출시 가능"


def mask(value: str) -> str:
    v = value.strip()
    if len(v) <= 8:
        return "****"
    return f"{v[:4]}****{v[-2:]}"


def _list_files(root: Path) -> list[Path]:
    """git 저장소면 추적 중인 파일 + 무시되지 않은 새 파일, 아니면 폴더 전체를 훑는다."""
    if (root / ".git").exists():
        try:
            out = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                capture_output=True, check=True, timeout=60,
            ).stdout.decode("utf-8", "replace")
            files = [root / p for p in out.split("\0") if p]
            return [p for p in files if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS)]
        except (subprocess.SubprocessError, FileNotFoundError):
            pass
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            found.append(Path(dirpath) / name)
    return found


def _is_text_candidate(p: Path) -> bool:
    if p.name in SKIP_FILES:
        return False
    if ENV_FILE_RE.match(p.name) or p.name.endswith(".rules") or p.name == "Dockerfile":
        return True
    return p.suffix.lower() in TEXT_EXT


def _read(p: Path) -> str | None:
    try:
        if p.stat().st_size > MAX_BYTES:
            return None
        data = p.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None
    return data.decode("utf-8", "replace")


def jwt_payload(token: str) -> dict:
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        return data if isinstance(data, dict) else {}
    except (ValueError, IndexError, json.JSONDecodeError):
        return {}


def is_supabase_demo_jwt(token: str) -> bool:
    """Supabase 로컬 개발 환경(supabase start)의 공개 기본 키. 운영 키가 아니므로 비밀 노출로 보지 않는다."""
    return jwt_payload(token).get("iss") == "supabase-demo"


def _jwt_role(token: str) -> str | None:
    if is_supabase_demo_jwt(token):
        return None
    return jwt_payload(token).get("role")


def _is_client_file(rel: Path, text: str) -> bool:
    if re.search(r"""^\s*["']use client["']""", text, re.M):
        return True
    if set(p.lower() for p in rel.parts[:-1]) & SERVER_PATH_PARTS:
        return False
    if re.search(r"""^\s*["']use server["']""", text, re.M):
        return False
    return rel.suffix in {".jsx", ".tsx", ".vue", ".svelte"}


def _scan_lines(rel: Path, text: str, out: list[Finding]) -> None:
    ext = rel.suffix.lower()
    rel_s = rel.as_posix()
    is_test = bool(TEST_PATH_RE.search(rel_s))
    for lineno, line in enumerate(text.splitlines(), 1):
        if IGNORE_MARK in line or len(line) > 2000:
            continue
        hits: list[tuple[R.LineRule, str]] = []
        secrets: set[str] = set()
        for lr in R.LINE_RULES:
            if lr.extensions and ext not in lr.extensions:
                continue
            rid = lr.rule.id
            if is_test and (rid in SKIP_IN_TESTS or not rid.startswith(ALWAYS_RULE_PREFIXES)):
                continue
            if rid in SAFE_FILES and SAFE_FILES[rid].search(rel_s):
                continue
            m = lr.pattern.search(line)
            if not m:
                continue
            value = m.group(1) if m.groups() else m.group(0)
            if lr.rule.id == "secret.generic_assignment" and PLACEHOLDER_RE.search(value):
                continue
            if lr.secret and FILLER_VALUE_RE.search(value):
                continue
            hits.append((lr, value))
            if lr.secret:
                secrets.add(value)
        jwt_service = False
        for m in R.JWT_RE.finditer(line):
            secrets.add(m.group(0))  # anon 키라도 리포트에는 가려서 보여준다
            if _jwt_role(m.group(0)) == "service_role":
                jwt_service = True
        # 같은 줄을 구체적인 비밀 규칙이 이미 잡았으면 일반 규칙은 생략
        specific = any(lr.secret and lr.rule.id != "secret.generic_assignment" for lr, _ in hits) or jwt_service
        snippet = line.strip()
        for s in sorted(secrets, key=len, reverse=True):
            snippet = snippet.replace(s, mask(s))
        snippet = snippet[:200]
        for lr, _ in hits:
            if specific and lr.rule.id == "secret.generic_assignment":
                continue
            sev, detail = lr.rule.severity, ""
            if lr.rule.id.startswith("code.") and ADMIN_SCRIPT_RE.search(rel_s):
                sev, detail = _DOWNGRADE[sev], "관리용 스크립트 경로라 위험도 한 단계 낮춤"
            out.append(Finding(lr.rule.id, sev, str(rel), lineno, snippet, detail=detail))
        if jwt_service:
            out.append(Finding(R.SUPABASE_SERVICE_ROLE_JWT.id, R.CRITICAL, str(rel), lineno, snippet))


def _scan_supabase_sql(files: dict[Path, str], out: list[Finding], uses_supabase: bool = True) -> None:
    create_re = re.compile(
        r"create\s+table\s+(?:if\s+not\s+exists\s+)?(?:\"?(\w+)\"?\.)?\"?(\w+)\"?", re.I
    )
    rls_re = re.compile(
        r"alter\s+table\s+(?:only\s+)?(?:if\s+exists\s+)?(?:\"?(\w+)\"?\.)?\"?(\w+)\"?\s+enable\s+row\s+level\s+security",
        re.I,
    )
    created: dict[str, tuple[Path, int]] = {}
    enabled: set[str] = set()
    dynamic_rls = False
    policies: dict[tuple[str, str], Finding] = {}
    sql_keywords = {"for", "if", "as", "the", "to", "with", "from", "table"}
    for rel, raw in sorted(files.items(), key=lambda kv: str(kv[0])):
        # 주석을 같은 길이의 공백으로 바꿔 줄 번호를 유지한다
        text = re.sub(r"--[^\n]*", lambda m: " " * len(m.group(0)), raw)
        text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
        if re.search(r"format\(\s*'[^']*enable\s+row\s+level\s+security", text, re.I):
            dynamic_rls = True
        for m in create_re.finditer(text):
            schema = (m.group(1) or "public").lower()
            if schema not in {"public"}:
                continue  # auth, storage 등 Supabase 내부 스키마는 제외
            name = m.group(2).lower()
            if name in sql_keywords:
                continue
            created.setdefault(name, (rel, text.count("\n", 0, m.start()) + 1))
        for m in rls_re.finditer(text):
            enabled.add(m.group(2).lower())
        for stmt_m in re.finditer(r"(?:create|drop)\s+(?:policy|table)[^;]*;", text, re.I | re.S):
            stmt = stmt_m.group(0)
            drop_pol = re.match(
                r"drop\s+policy\s+(?:if\s+exists\s+)?(\"[^\"]+\"|\w+)\s+on\s+(?:\"?\w+\"?\.)?\"?(\w+)\"?",
                stmt, re.I)
            if drop_pol:
                policies.pop((drop_pol.group(2).lower(), drop_pol.group(1).strip('"').lower()), None)
                continue
            drop_tbl = re.match(r"drop\s+table\s+(?:if\s+exists\s+)?(?:\"?\w+\"?\.)?\"?(\w+)\"?", stmt, re.I)
            if drop_tbl:
                t = drop_tbl.group(1).lower()
                for k in [k for k in policies if k[0] == t]:
                    del policies[k]
                continue
            pol = re.match(
                r"create\s+policy\s+(\"[^\"]+\"|\w+)\s+on\s+(?:\"?\w+\"?\.)?\"?(\w+)\"?", stmt, re.I)
            if not pol:
                continue
            key = (pol.group(2).lower(), pol.group(1).strip('"').lower())
            policies.pop(key, None)  # 같은 이름으로 다시 만들면 마지막 정의만 본다
            if re.search(r"\bto\s+service_role\b", stmt, re.I):
                continue  # 서버 전용 역할에만 허용하는 정책은 안전
            if re.search(r"(?:using|with\s+check)\s*\(\s*true\s*\)", stmt, re.I):
                line = text.count("\n", 0, stmt_m.start()) + 1
                if re.search(r"\bfor\s+select\b", stmt, re.I):
                    sev, detail = R.LOW, "조회(select) 전용 공개 정책: 의도한 공개 데이터인지 확인"
                elif re.search(r"\bfor\s+insert\b", stmt, re.I):
                    sev, detail = R.MEDIUM, "추가(insert) 전용: 누구나 행을 추가할 수 있음. 공개 신청 양식처럼 의도한 경우인지, 스팸 대책이 있는지 확인"
                else:
                    sev, detail = R.HIGH, ""
                if re.search(r"service|system", key[1]):
                    detail = (detail + " " if detail else "") + "정책 이름은 서버용이지만 TO service_role이 없어 모든 사용자에게 적용됨"
                policies[key] = Finding(R.SUPABASE_OPEN_POLICY.id, sev, str(rel), line,
                                        " ".join(stmt.split())[:200], detail=detail)
    out.extend(policies.values())
    for name, (rel, line) in sorted(created.items()):
        if not uses_supabase and "supabase/" not in str(rel).replace("\\", "/"):
            continue  # Supabase를 쓰지 않는 Postgres(Prisma 등)는 브라우저에서 직접 테이블에 닿지 않아 RLS가 필수는 아님
        if name not in enabled:
            if dynamic_rls:
                out.append(Finding(R.SUPABASE_NO_RLS.id, R.MEDIUM, str(rel), line, f"테이블: {name}",
                                   detail=f"{name} (반복문으로 RLS를 켜는 코드가 있어 정적 확인 불가, Supabase 대시보드에서 확인 필요)"))
            else:
                out.append(Finding(R.SUPABASE_NO_RLS.id, R.HIGH, str(rel), line, f"테이블: {name}", detail=name))


def _scan_firebase(rel: Path, text: str, out: list[Finding]) -> None:
    if rel.name.endswith(".rules"):
        for lineno, line in enumerate(text.splitlines(), 1):
            if re.search(r"allow\s+[\w\s,]+:\s*if\s+true\s*;", line) or re.search(r"allow\s+[\w\s,]+;\s*$", line):
                out.append(Finding(R.FIREBASE_OPEN_RULES.id, R.CRITICAL, str(rel), lineno, line.strip()))
    elif rel.name in {"database.rules.json", "firebase.rules.json"}:
        for lineno, line in enumerate(text.splitlines(), 1):
            if re.search(r"\"\.(read|write)\"\s*:\s*(true|\"true\")", line):
                out.append(Finding(R.FIREBASE_OPEN_RULES.id, R.CRITICAL, str(rel), lineno, line.strip()))


# --- 서버 API 인증 누락 -------------------------------------------------------
# Next.js app router(route.ts), pages/api, Supabase Edge Function 만 본다.
API_ROUTE_FILE_RE = re.compile(
    r"(^|/)app/(.+/)?route\.(t|j)sx?$|(^|/)pages/api/.+\.(t|j)sx?$|(^|/)supabase/functions/[^/]+/index\.(t|j)s$"
)
MUTATING_HANDLER_RE = re.compile(
    r"export\s+(?:async\s+)?(?:function\s+|const\s+)(POST|PUT|PATCH|DELETE)\b"
    r"|req(?:uest)?\.method\s*={2,3}\s*['\"](POST|PUT|PATCH|DELETE)['\"]"
)
EDGE_FN_RE = re.compile(r"\b(Deno\.)?serve\s*\(")
DB_WRITE_RE = re.compile(
    # Supabase: .from('t')...insert/upsert/update/delete(
    r"\.from\(\s*['\"`][^)]*\)(?:(?!\n\s*\n)[\s\S]){0,160}?\.(insert|upsert|update|delete)\s*\("
    # Prisma·Drizzle 계열: prisma.post.create({ / db.user.delete({
    r"|\b(prisma|db|tx)\.\w+\.(create|createMany|update|updateMany|upsert|delete|deleteMany)\s*\("
    r"|\b(db|tx)\.(insert|update|delete)\s*\("
    # 직접 SQL
    r"|\b(INSERT\s+INTO|UPDATE\s+[\w.\"]+\s+SET|DELETE\s+FROM)\b",
    re.I,
)
AUTH_CHECK_RE = re.compile(
    r"auth\.getUser\s*\(|auth\.getSession\s*\(|getServerSession\s*\(|getSession\s*\(|currentUser\s*\("
    r"|\bauth\s*\(\s*\)|getAuth\s*\(|verifyIdToken\s*\(|jwt\.verify\s*\(|jwtVerify\s*\(|verifyToken\s*\("
    r"|requireAuth|withAuth|requireUser|getUserOrThrow|validateRequest\s*\("
    r"|headers?\.get\(\s*['\"]authorization['\"]|headers\[\s*['\"]authorization['\"]|headers\.authorization"
    r"|x-api-key|CRON_SECRET|webhooks\.constructEvent|constructEventAsync|verifySignature|verifyWebhook"
    r"|createHmac|timingSafeEqual|svix|Webhook\s*\("
    # 프로젝트 자체 헬퍼(getServerProfile, getCurrentUser 등)와 401/403 응답
    r"|\bget\w*(User|Profile|Session)\s*\(|\b(?:require|verify|resolve|check|ensure|authenticate)\w*(?:Auth|User|Session)\w*\s*\(|['\"`]Unauthorized|status:\s*40[13]\b|\bstatus\(\s*40[13]\s*\)",
    re.I,
)
PUBLIC_GUARD_RE = re.compile(
    r"rate_?limit|ratelimit|captcha|turnstile|searchParams\.get\(\s*['\"]token['\"]", re.I
)
SERVICE_CLIENT_RE = re.compile(r"SERVICE_ROLE|service_?role_?key|serviceRole", re.I)
# Next.js 16부터 middleware.ts 대신 proxy.ts도 쓴다
MIDDLEWARE_FILE_RE = re.compile(r"^(src/)?(middleware|proxy)\.(t|j)s$")


HELPER_IMPORT_RE = re.compile(
    r"import\s*\{([^}]*)\}\s*from\s*['\"]([^'\"]*(?:/db|/database|/prisma|/supabase|/repo\w*|/models?|/queries|/data)(?:/[^'\"]*)?)['\"]"
)
MUTATING_NAME_RE = re.compile(
    r"^(?:create|insert|update|upsert|delete|remove|save|add|record|publish|set|write|store|destroy)[A-Z_]\w*$"
)


def _writes_via_helper(text: str) -> bool:
    """`import { recordPayment } from '@/lib/db'`처럼 DB 모듈의 쓰기 함수를 불러 쓰는지(12/26 Next.js 표본에서 놓친 경우)."""
    for m in HELPER_IMPORT_RE.finditer(text):
        for name in m.group(1).split(","):
            name = name.strip().split(" as ")[-1].strip()
            if name and MUTATING_NAME_RE.match(name) and not re.search(r"(Client|Instance|Connection|Pool)$", name) and re.search(rf"\b{re.escape(name)}\s*\(", text[m.end():]):
                return True
    return False


def _has_auth_middleware(files: list[Path], root: Path) -> bool:
    for p in files:
        rel = p.relative_to(root).as_posix()
        if MIDDLEWARE_FILE_RE.match(rel):
            text = _read(p) or ""
            if re.search(r"\bauthMiddleware\b|\bwithAuth\b", text):
                return True  # 기본값이 보호인 미들웨어
            # 세션 갱신만 하는 미들웨어(12/26 표본)는 인증으로 보지 않는다: 막는 코드(redirect, 401/403, protect)가 있어야 한다
            signal = AUTH_CHECK_RE.search(text) or re.search(r"clerkMiddleware|updateSession", text)
            # redirect는 로그인 화면으로 보내거나 로그인 안 된 조건 뒤에 있을 때만 인정한다
            # (언어 경로로만 보내는 미들웨어를 인증으로 착각하던 문제, 12/29)
            block_re = (
                r"redirect\s*\([^;]{0,160}(?:log-?in|sign-?in|auth|unauthori[sz]ed)"
                r"|if\s*\(\s*!\s*\(?\s*(?:await\s+)?[\w.]*(?:user|session|token|claims)\w*[^)]{0,60}\)[^;]{0,200}redirect\s*\("
                r"|status:\s*40[13]\b|['\"`]Unauthorized|\.protect\s*\("
            )
            blocks = re.search(block_re, text)
            if not blocks and "updateSession" in text:
                # Supabase 템플릿은 updateSession 정의 파일(utils/supabase/middleware.ts 등)에서 막는다
                for q in files:
                    qt = _read(q) or "" if q.suffix in {".ts", ".js"} else ""
                    if re.search(r"(?:function|const)\s+updateSession\b", qt) and re.search(block_re, qt):
                        blocks = True
                        break
            if signal and blocks:
                return True
    return False


def _scan_api_route(rel: Path, text: str, out: list[Finding], auth_middleware: bool) -> None:
    rel_s = rel.as_posix()
    if not API_ROUTE_FILE_RE.search(rel_s) or TEST_PATH_RE.search(rel_s) or IGNORE_MARK in text:
        return
    is_edge = "supabase/functions/" in rel_s
    handler = MUTATING_HANDLER_RE.search(text) or (EDGE_FN_RE.search(text) if is_edge else None)
    if not handler or not (DB_WRITE_RE.search(text) or _writes_via_helper(text)) or AUTH_CHECK_RE.search(text):
        return
    lineno = text.count("\n", 0, handler.start()) + 1
    snippet = text.splitlines()[lineno - 1].strip()[:200]
    if auth_middleware:
        sev, detail = R.LOW, "미들웨어에서 인증을 처리하는 것으로 보여 위험도를 낮춤. 이 경로가 미들웨어 적용 범위에 들어가는지 확인 필요"
    elif PUBLIC_GUARD_RE.search(text):
        sev, detail = R.MEDIUM, ("로그인 없이 쓰도록 만든 공개 엔드포인트로 보임(요청 횟수 제한·CAPTCHA·링크 토큰 확인 코드가 있음). "
                                 "의도한 공개 기능인지, 입력 검증이 충분한지 확인")
    elif SERVICE_CLIENT_RE.search(text):
        sev, detail = R.HIGH, "service_role 키로 DB에 쓰므로 RLS가 적용되지 않음"
    else:
        sev, detail = R.API_ROUTE_NO_AUTH.severity, ""
    out.append(Finding(R.API_ROUTE_NO_AUTH.id, sev, str(rel), lineno, snippet, detail=detail))


CORS_CREDENTIALS_RE = re.compile(
    r"Access-Control-Allow-Credentials[\"']?\s*[,:]\s*[\"']?true|credentials\s*:\s*true|supports_credentials\s*=\s*True"
    r"|CORS_ALLOW_CREDENTIALS\s*=\s*True|allow_credentials\s*=\s*True",
    re.I,
)
CORS_REFLECT_RE = re.compile(r"origin\s*:\s*true\b|headers\.get\(\s*['\"]origin['\"]\s*\)", re.I)
COOKIE_AUTH_RE = re.compile(r"cookies?\(\)|req\.cookies|document\.cookie|Set-Cookie|getCookie|express-session|cookie-session", re.I)


def _tune_cors(text: str, findings: list[Finding], start: int) -> None:
    """CORS 전체 허용의 실제 위험도를 파일 내용으로 조정한다(12/25, 공개 앱 13개에서 135건이 나온 문제)."""
    cors = [f for f in findings[start:] if f.rule_id == "config.cors_wildcard"]
    if not cors:
        return
    creds = CORS_CREDENTIALS_RE.search(text) is not None
    if creds and CORS_REFLECT_RE.search(text):
        sev, detail = R.HIGH, "요청한 사이트의 출처를 그대로 허용하면서 자격 증명(쿠키)도 허용함: 다른 사이트가 로그인한 사용자 대신 요청하고 응답을 읽을 수 있음"
    elif creds or COOKIE_AUTH_RE.search(text):
        sev, detail = R.MEDIUM, "쿠키·자격 증명을 쓰는 코드와 함께 있어 위험할 수 있음"
    else:
        sev, detail = R.LOW, ("쿠키를 쓰지 않고 Authorization 헤더로 인증하는 API라면 위험이 낮음"
                              "(Supabase Edge Function 기본 예제 코드). 쿠키 인증을 쓰면 내 도메인만 허용하도록 바꾸기")
    # 한 파일에서 여러 줄이 걸리면 첫 줄만 남긴다
    for f in cors[1:]:
        findings.remove(f)
    cors[0].severity = sev
    cors[0].detail = detail


OWNER_TOKEN_RE = re.compile(
    r"user_?id|userId|owner|author|created_?by|createdBy|session\.user|user\.id|auth\.uid|profile_?id|profileId"
    r"|account_?id|accountId|member|tenant|org_?id|orgId|workspace_?id|workspaceId|team_?id|teamId",
    re.I,
)
SUPABASE_MUTATION_RE = re.compile(
    r"\.from\(\s*['\"`][^'\"`]+['\"`]\s*\)(?:(?!;|\n\s*\n)[\s\S]){0,400}?\.(update|delete|upsert)\s*\((?:(?!;|\n\s*\n)[\s\S]){0,400}"
)
ORM_MUTATION_RE = re.compile(
    r"\b(?:prisma|db|tx)\.\w+\.(update|delete|updateMany|deleteMany|upsert)\s*\(\s*\{(?:(?!\n\s*\n)[\s\S]){0,400}?\}\s*\)"
)
# id 값 식: .eq('id', EXPR) / where: { id: EXPR } / where: { id }(변수 id)
# 행을 고르는 키와 값: .eq('key', VALUE) / where: { key: VALUE } / where: { key }(같은 이름 변수)
WEBHOOK_SIGNATURE_RE = re.compile(
    r"constructEvent|verify\w*Signature|verifyWebhook|svix|createHmac|timingSafeEqual|new\s+Webhook\s*\(", re.I
)
KEY_VALUE_RE = re.compile(
    r"\.(?:eq|match)\(\s*['\"`](?P<k1>\w+)['\"`]\s*,\s*(?P<v1>[^),]+)"
    r"|where\s*:\s*\{\s*(?P<k2>\w+)\s*(?::\s*(?P<v2>[^,}]+))?\s*[,}]"
)
# id 외에 slug, uuid, xxxId, xxx_id 같은 식별자 이름도 본다(12/31)
ID_KEY_RE = re.compile(r"^(?:id|uuid|slug|\w+_id|\w+Id|\w+_uuid|\w+Uuid|\w+_slug|\w+Slug)$")
REQUEST_EXPR_RE = re.compile(r"(?:params|body|req\.body|request\.body|query|req\.query|searchParams|url\.searchParams|payload|input)\b")
REQUEST_SOURCE_RE = re.compile(r"params|body|\.json\(\)|query|searchParams|formData|payload|input")


def _request_derived_names(text: str) -> set[str]:
    """요청(params, body, req.json(), searchParams)에서 꺼낸 변수 이름."""
    names: set[str] = set()
    for m in re.finditer(r"(?:const|let|var)\s*\{([^}]*)\}\s*=\s*([^;\n]+)", text):
        if REQUEST_SOURCE_RE.search(m.group(2)):
            for part in m.group(1).split(","):
                part = part.split("=")[0].strip()
                if ":" in part:
                    part = part.split(":")[1].strip()
                if re.fullmatch(r"\w+", part or ""):
                    names.add(part)
    for m in re.finditer(r"(?:const|let|var)\s+(\w+)\s*=\s*([^;\n]+)", text):
        if REQUEST_SOURCE_RE.search(m.group(2)):
            names.add(m.group(1))
    # 중간 변수를 거친 경우: json = await req.json(); const { fileId } = json (12/30 미탐 측정에서 놓친 경우)
    assigns = [(m.group(1), m.group(2)) for m in re.finditer(r"(?:const|let|var)\s*\{([^}]*)\}\s*=\s*([^;\n]+)", text)]
    singles = [(m.group(1), m.group(2)) for m in re.finditer(r"(?:\b(?:const|let|var)\s+|^\s*)(\w+)\s*=\s*(?!=)([^;\n]+)", text, re.M)]
    for _ in range(3):
        before = len(names)
        known = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b") if names else None
        if not known:
            break
        for lhs, rhs in assigns:
            if known.search(rhs):
                for part in lhs.split(","):
                    part = part.split("=")[0].strip()
                    if ":" in part:
                        part = part.split(":")[1].strip()
                    if re.fullmatch(r"\w+", part or ""):
                        names.add(part)
        for lhs, rhs in singles:
            if known.search(rhs) or REQUEST_SOURCE_RE.search(rhs):
                names.add(lhs)
        if len(names) == before:
            break
    return names


def _owner_scoped_lookup(text: str) -> bool:
    """findFirst({ where: { id, userId } }) 처럼 소유자 조건으로 먼저 조회하는지."""
    for m in re.finditer(r"\.(?:findFirst|findUnique|findFirstOrThrow|findUniqueOrThrow)\s*\(\s*\{(?:(?!\n\s*\n)[\s\S]){0,300}?\}\s*\)", text):
        if re.search(r"\bid\b", m.group(0)) and OWNER_TOKEN_RE.search(m.group(0)):
            return True
    for m in re.finditer(r"\.from\([^)]*\)\s*\.select\((?:(?!;)[\s\S]){0,300}", text):
        if ".eq(" in m.group(0) and re.search(r"['\"`]id['\"`]", m.group(0)) and OWNER_TOKEN_RE.search(m.group(0)):
            return True
    return False
# 먼저 조회한 뒤 소유자를 비교하는 코드(design.userId !== user.id 등)
PRIOR_OWNER_CHECK_RE = re.compile(
    r"\.(?:user_?id|userId|owner_?id|ownerId|author_?id|authorId|created_?by|createdBy)\s*[!=]==?"
    r"|[!=]==?\s*[\w.]*\.(?:user_?id|userId|owner_?id|ownerId|author_?id|authorId)\b"
    r"|resolve\w*Access\s*\(|\bcan(?:Edit|Delete|Write|Update|Manage)\b"
    r"|assert\w*(?:Owner|Access|Permission)\w*\s*\(|(?:can|check|require|ensure|verify)\w*(?:Owner|Access|Permission|Edit)\w*\s*\(",
    re.I,
)
ADMIN_ROLE_RE = re.compile(
    r"role\s*(?:===?|!==?)\s*['\"`](?:admin|owner|superadmin)|isAdmin|requireAdmin|assertAdmin"
    r"|\.eq\(\s*['\"`]role['\"`]\s*,\s*['\"`](?:admin|superadmin)['\"`]|['\"`]Admin access required",
    re.I,
)


def _scan_ownership(rel: Path, text: str, out: list[Finding]) -> None:
    """로그인은 확인하지만 요청 id로 남의 행을 바꿀 수 있는 경우(12/27 초안, 휴리스틱)."""
    rel_s = rel.as_posix()
    if not API_ROUTE_FILE_RE.search(rel_s) or TEST_PATH_RE.search(rel_s) or IGNORE_MARK in text:
        return
    if not AUTH_CHECK_RE.search(text) or ADMIN_ROLE_RE.search(text) or PRIOR_OWNER_CHECK_RE.search(text):
        return  # 로그인 확인이 없으면 api.route_no_auth가 다룬다. 관리자 전용 API는 제외
    uses_orm = re.search(r"\b(?:prisma|db|tx)\.\w+\.", text) is not None
    if not (uses_orm or SERVICE_CLIENT_RE.search(text)):
        return  # 사용자 세션 기반 Supabase 클라이언트는 RLS가 소유자를 확인한다
    if WEBHOOK_SIGNATURE_RE.search(text):
        return  # 외부 서비스 웹훅은 서명으로 확인하며 사용자 소유 개념이 없다(12/31)
    req_names = _request_derived_names(text)
    if _owner_scoped_lookup(text):
        return  # 먼저 id와 소유자 조건으로 조회해 확인하는 코드
    for m in list(SUPABASE_MUTATION_RE.finditer(text)) + list(ORM_MUTATION_RE.finditer(text)):
        stmt = m.group(0)
        if OWNER_TOKEN_RE.search(stmt):
            continue
        from_request = False
        for km in KEY_VALUE_RE.finditer(stmt):
            key = km.group("k1") or km.group("k2")
            if not ID_KEY_RE.match(key):
                continue
            expr = (km.group("v1") or km.group("v2") or key).strip()
            root = re.split(r"[.\[(]", expr, maxsplit=1)[0]
            if REQUEST_EXPR_RE.match(expr) or root in req_names:
                from_request = True
                break
        if from_request:
            line = text.count("\n", 0, m.start()) + 1
            out.append(Finding("api.missing_ownership", R.MEDIUM, str(rel), line,
                               " ".join(stmt.split())[:200],
                               detail="소유자 조건 없이 요청에서 받은 식별자(id, slug 등)만으로 수정·삭제함. 앞에서 소유자를 따로 확인했는지 검토"))
            return  # 파일당 한 건


def _drop_react_app_in_next(all_files: list[Path], root: Path, findings: list[Finding]) -> None:
    """Next.js는 REACT_APP_ 변수를 브라우저에 넣지 않는다(브라우저 공개는 NEXT_PUBLIC_만). CRA(react-scripts)가 없을 때 제외(12/28)."""
    deps = ""
    for p in all_files:
        if p.name == "package.json" and "node_modules" not in p.parts:
            deps += _read(p) or ""
    if not re.search(r'"next"\s*:', deps) or re.search(r'"react-scripts"\s*:', deps):
        return
    for f in [f for f in findings if f.rule_id == "env.public_prefix_secret"]:
        names = re.findall(r"\b(?:NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|PUBLIC|NUXT_PUBLIC|GATSBY)_[A-Z0-9_]+", f.snippet)
        if names and all(n.startswith("REACT_APP_") for n in names):
            findings.remove(f)


def _env_file_finding(path: Path, rel: Path) -> Finding:
    text = _read(path) or ""
    names = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name = line.split("=", 1)[0].replace("export ", "").strip()
        value = line.split("=", 1)[1].strip().strip("'\"")
        if value:
            names.append(name)
    public_only = bool(names) and all(
        PUBLIC_ENV_PREFIX_RE.match(n) or PUBLIC_ENV_NAME_RE.search(n) for n in names
    ) and not any(
        R.PUBLIC_ENV_SECRET.pattern.search(n) for n in names
    )
    if public_only or not names:
        return Finding(R.ENV_FILE_PUBLIC_ONLY.id, R.LOW, str(rel), None, path.name,
                       detail="값이 비어 있음" if not names else "공개 변수만 있음")
    return Finding(R.ENV_FILE_COMMITTED.id, R.HIGH, str(rel), None, path.name)


def scan(root: str | os.PathLike, *, use_external: bool = True, deps: bool = False) -> ScanResult:
    root_p = Path(root).resolve()
    result = ScanResult(root=str(root_p))
    findings: list[Finding] = []
    sql_files: dict[Path, str] = {}
    has_gitignore_env = False
    any_env_file = False

    gi = root_p / ".gitignore"
    if gi.exists():
        gi_text = gi.read_text("utf-8", "replace")
        has_gitignore_env = bool(re.search(r"^\s*/?\.env(\*|\b)", gi_text, re.M))

    all_files = _list_files(root_p)
    auth_middleware = _has_auth_middleware(all_files, root_p)
    for path in all_files:
        rel = path.relative_to(root_p)
        if ENV_FILE_RE.match(path.name) and not ENV_TEMPLATE_RE.search(path.name):
            any_env_file = True
            findings.append(_env_file_finding(path, rel))
        if not _is_text_candidate(path):
            continue
        text = _read(path)
        if text is None:
            continue
        result.files_scanned += 1
        start = len(findings)
        _scan_lines(rel, text, findings)
        _tune_cors(text, findings, start)
        if path.suffix.lower() == ".sql":
            sql_files[rel] = text
        _scan_firebase(rel, text, findings)
        if path.suffix.lower() in R.JS_EXT:
            _scan_api_route(rel, text, findings, auth_middleware)
            _scan_ownership(rel, text, findings)
        if path.suffix.lower() in R.JS_EXT and "SERVICE_ROLE" in text.upper() and _is_client_file(rel, text):
            for lineno, line in enumerate(text.splitlines(), 1):
                code = line.strip()
                if code.startswith(("//", "*", "/*", "#")) or IGNORE_MARK in line:
                    continue
                if re.search(r"SERVICE_ROLE_KEY|service_?role_?key|serviceRole(Key)?\b", code, re.I):
                    findings.append(
                        Finding(R.SERVICE_ROLE_IN_CLIENT.id, R.CRITICAL, str(rel), lineno, line.strip()[:200])
                    )
                    break

    _drop_react_app_in_next(all_files, root_p, findings)
    uses_supabase = any(
        "supabase" in p.relative_to(root_p).as_posix().split("/")[0].lower()
        or (p.name == "package.json" and "@supabase/" in (_read(p) or ""))
        for p in all_files
    )
    _scan_supabase_sql(sql_files, findings, uses_supabase)

    if not has_gitignore_env and not any_env_file:
        findings.append(Finding(R.GITIGNORE_MISSING_ENV.id, R.LOW, ".gitignore", None, ""))

    if use_external:
        gl_findings, status = run_gitleaks(root_p)
        result.tools["gitleaks"] = status
        existing = {(f.file, f.line) for f in findings if f.rule.category == "secret"}
        for f in gl_findings:
            if (f.file, f.line) not in existing:
                findings.append(f)
    if deps:
        npm_findings, status = run_npm_audit(root_p)
        result.tools["npm audit"] = status
        findings.extend(npm_findings)

    seen = set()
    unique = []
    for f in findings:
        if f.key() not in seen:
            seen.add(f.key())
            unique.append(f)
    unique.sort(key=lambda f: (R.SEVERITY_ORDER[f.severity], f.rule_id, f.file, f.line or 0))
    result.findings = unique
    return result
