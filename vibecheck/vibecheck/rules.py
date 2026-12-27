"""점검 규칙 정의.

각 규칙은 한국어 제목, 설명, 고치는 방법, 그리고 AI 코딩 도구(Claude Code, Cursor 등)에
그대로 붙여넣을 수 있는 수정 프롬프트를 가진다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CRITICAL = "critical"
HIGH = "high"
MEDIUM = "medium"
LOW = "low"

SEVERITY_ORDER = {CRITICAL: 0, HIGH: 1, MEDIUM: 2, LOW: 3}
SEVERITY_KO = {CRITICAL: "치명", HIGH: "높음", MEDIUM: "보통", LOW: "낮음"}
SEVERITY_PENALTY = {CRITICAL: 25, HIGH: 12, MEDIUM: 5, LOW: 1}


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    title: str
    explain: str
    fix: str
    fix_prompt: str
    category: str = "code"


@dataclass(frozen=True)
class LineRule:
    """한 줄 단위 정규식 규칙."""

    rule: Rule
    pattern: re.Pattern
    extensions: frozenset = field(default_factory=frozenset)  # 비어 있으면 모든 텍스트 파일
    secret: bool = False  # 매치 값을 리포트에서 가린다


def _r(**kw) -> Rule:
    return Rule(**kw)


# ---------------------------------------------------------------------------
# 비밀 값(키, 토큰) 노출
# ---------------------------------------------------------------------------

_SECRET_FIX = (
    "1) 해당 키를 발급한 서비스 콘솔에서 키를 즉시 폐기하고 새로 발급하세요. "
    "코드에서 지우는 것만으로는 부족합니다. 이미 저장소 기록이나 배포 파일에 남아 있을 수 있습니다. "
    "2) 새 키는 서버 쪽 환경변수에만 두고, 브라우저로 내려가는 코드에서는 읽지 않게 하세요."
)


def _secret_prompt(name: str) -> str:
    return (
        f"이 프로젝트 코드에 {name}가 직접 적혀 있습니다. 다음을 해주세요: "
        "(1) 코드에 적힌 값을 모두 지우고 서버 쪽 환경변수에서 읽도록 바꿔줘. "
        "(2) 이 값이 브라우저(클라이언트) 번들에 포함되지 않도록, 이 키를 쓰는 호출은 서버 API 라우트나 "
        "서버 함수로 옮겨줘. (3) .env 파일이 .gitignore에 들어 있는지 확인하고 없으면 추가해줘. "
        "(4) .env.example에는 값 없이 변수 이름만 남겨줘. 키 폐기와 재발급은 내가 직접 할게."
    )


SECRET_RULES: list[LineRule] = [
    LineRule(
        _r(
            id="secret.openai",
            severity=CRITICAL,
            category="secret",
            title="OpenAI API 키가 코드에 노출됨",
            explain="이 키가 있으면 누구나 내 계정으로 OpenAI를 호출할 수 있고, 요금이 내 카드로 청구됩니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("OpenAI API 키"),
        ),
        re.compile(r"(?<![A-Za-z0-9])sk-(?!ant-)(?:proj-|svcacct-)?[A-Za-z0-9_\-]{32,}"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.anthropic",
            severity=CRITICAL,
            category="secret",
            title="Anthropic(Claude) API 키가 코드에 노출됨",
            explain="이 키가 있으면 누구나 내 계정으로 Claude API를 호출할 수 있고, 요금이 내 계정으로 청구됩니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("Anthropic API 키"),
        ),
        re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.aws",
            severity=CRITICAL,
            category="secret",
            title="AWS 액세스 키가 코드에 노출됨",
            explain="AWS 키가 새면 서버·저장소를 마음대로 쓰이거나 큰 요금이 청구될 수 있습니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("AWS 액세스 키"),
        ),
        re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.stripe",
            severity=CRITICAL,
            category="secret",
            title="Stripe 비밀 키가 코드에 노출됨",
            explain="결제 비밀 키가 새면 환불·결제 조회 등 결제 계정 전체가 위험해집니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("Stripe 비밀 키"),
        ),
        re.compile(r"(?:sk|rk)_live_[0-9A-Za-z]{20,}"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.github",
            severity=CRITICAL,
            category="secret",
            title="GitHub 토큰이 코드에 노출됨",
            explain="토큰 권한에 따라 저장소 코드 열람·수정이 가능해집니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("GitHub 토큰"),
        ),
        re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.slack",
            severity=HIGH,
            category="secret",
            title="Slack 토큰이 코드에 노출됨",
            explain="워크스페이스 메시지 읽기·보내기에 악용될 수 있습니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("Slack 토큰"),
        ),
        re.compile(r"xox[abposr]-[A-Za-z0-9\-]{10,}"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.private_key",
            severity=CRITICAL,
            category="secret",
            title="개인 키(Private Key)가 코드에 포함됨",
            explain="서버 접속 키나 인증서 개인 키가 새면 서버나 서비스를 사칭·탈취당할 수 있습니다.",
            fix=_SECRET_FIX,
            fix_prompt=_secret_prompt("개인 키(Private Key)"),
        ),
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
    LineRule(
        _r(
            id="secret.google_api",
            severity=MEDIUM,
            category="secret",
            title="Google API 키가 코드에 있음 (사용 제한 확인 필요)",
            explain=(
                "Firebase 웹 설정 키처럼 원래 공개되는 키일 수도 있습니다. 다만 사용 제한(허용 도메인, 허용 API)이 "
                "걸려 있지 않으면 남이 내 할당량과 요금으로 Google API를 쓸 수 있습니다."
            ),
            fix="Google Cloud 콘솔 > API 및 서비스 > 사용자 인증 정보에서 이 키에 HTTP 리퍼러(도메인) 제한과 API 제한을 거세요.",
            fix_prompt=(
                "이 프로젝트에 Google API 키가 코드에 있습니다. 이 키가 Firebase 웹 설정용인지, 서버에서만 써야 하는 "
                "키(예: Maps 서버 키, Gemini 키)인지 코드 사용처를 보고 알려줘. 서버 전용이면 서버 환경변수로 옮기고 "
                "브라우저 코드에서 빼줘. 키 제한 설정은 내가 콘솔에서 할게."
            ),
        ),
        re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
        secret=True,
    ),
    LineRule(
        _r(
            id="secret.generic_assignment",
            severity=MEDIUM,
            category="secret",
            title="비밀번호·비밀 키로 보이는 값이 코드에 직접 적혀 있음",
            explain="변수 이름이 password, secret, api_key 등이고 실제 값이 문자열로 들어 있습니다. 진짜 값이면 노출된 것입니다.",
            fix="실제 값이면 폐기·재발급하고 환경변수로 옮기세요. 예시 값이면 무시해도 됩니다.",
            fix_prompt=(
                "코드에 비밀번호나 비밀 키로 보이는 문자열이 직접 적혀 있습니다. 실제 값인지 예시 값인지 판단해서, "
                "실제 값이면 환경변수에서 읽도록 바꾸고 .env.example에 변수 이름만 추가해줘."
            ),
        ),
        re.compile(
            r"""(?i)\b(?:password|passwd|pwd|secret|secret_key|api_key|apikey|access_token|auth_token|client_secret)\b\s*[:=]\s*["']([^"'\s$\{]{8,})["']"""
        ),
        secret=True,
    ),
]

# JWT 형식 (Supabase service_role 키 판별에 사용)
JWT_RE = re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")

SUPABASE_SERVICE_ROLE_JWT = _r(
    id="secret.supabase_service_role",
    severity=CRITICAL,
    category="secret",
    title="Supabase service_role 키가 코드에 노출됨",
    explain=(
        "service_role 키는 RLS(행 수준 보안)를 모두 무시하는 관리자 키입니다. 이 키가 새면 데이터베이스 전체를 "
        "누구나 읽고 지울 수 있습니다."
    ),
    fix=(
        "Supabase 대시보드 > Project Settings > API에서 키를 재발급(JWT secret 교체)하세요. "
        "브라우저 코드에서는 anon 키만 쓰고, service_role 키는 서버에서만 쓰세요."
    ),
    fix_prompt=(
        "Supabase service_role 키가 코드에 들어 있습니다. (1) 코드에서 값을 지우고 서버 전용 환경변수 "
        "SUPABASE_SERVICE_ROLE_KEY에서 읽게 해줘. (2) 브라우저에서 실행되는 코드(컴포넌트, 'use client' 파일, "
        "NEXT_PUBLIC_/VITE_ 변수)에서는 anon 키만 쓰도록 바꿔줘. (3) service_role이 꼭 필요한 작업은 서버 API "
        "라우트로 옮기고, 그 라우트에 로그인 사용자 확인을 넣어줘."
    ),
)

# ---------------------------------------------------------------------------
# 브라우저로 내려가는 환경변수에 비밀 값
# ---------------------------------------------------------------------------

PUBLIC_ENV_SECRET = LineRule(
    _r(
        id="env.public_prefix_secret",
        severity=HIGH,
        category="config",
        title="브라우저에 공개되는 환경변수에 비밀 값이 들어감",
        explain=(
            "NEXT_PUBLIC_, VITE_, REACT_APP_, EXPO_PUBLIC_, PUBLIC_ 로 시작하는 변수는 빌드할 때 브라우저 코드에 "
            "그대로 박힙니다. 여기에 비밀 키를 넣으면 사이트 방문자 누구나 개발자 도구로 볼 수 있습니다."
        ),
        fix="비밀 키는 접두사 없는 서버 전용 변수로 옮기고, 그 키를 쓰는 호출은 서버 API로 옮기세요.",
        fix_prompt=(
            "공개 접두사(NEXT_PUBLIC_, VITE_ 등)가 붙은 환경변수에 비밀 키가 들어 있습니다. 이 변수를 접두사 없는 "
            "서버 전용 변수로 바꾸고, 이 키를 쓰는 외부 API 호출을 서버 API 라우트로 옮겨줘. 브라우저 코드는 그 "
            "서버 API만 호출하게 해줘."
        ),
    ),
    re.compile(
        r"\b(?:NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|PUBLIC|NUXT_PUBLIC|GATSBY)_[A-Z0-9_]*"
        r"(?:SECRET|SERVICE_ROLE|PRIVATE|PASSWORD|DB_PASS|DATABASE_URL"
        r"|(?:OPENAI|ANTHROPIC|CLAUDE|GEMINI|GROQ|MISTRAL|COHERE|REPLICATE|ELEVENLABS|PERPLEXITY|DEEPSEEK|TOGETHER|FIREWORKS|RESEND|SENDGRID|TWILIO)_(?:API_)?(?:KEY|TOKEN))[A-Z0-9_]*"
    ),
)

# ---------------------------------------------------------------------------
# 코드 패턴
# ---------------------------------------------------------------------------

JS_EXT = frozenset({".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro"})
PY_EXT = frozenset({".py"})
CODE_EXT = JS_EXT | PY_EXT | frozenset({".rb", ".php", ".go", ".java", ".kt", ".cs"})

_SQL_HEAD = r"(?:SELECT\b[^{q}]*?\bFROM|INSERT\s+INTO|UPDATE\s+[\w.\"]+\s+SET|DELETE\s+FROM)\b"


def _sql_concat_re() -> re.Pattern:
    parts = []
    for q in ('"', "'"):
        body = _SQL_HEAD.format(q=q) + r"(?:\\.|[^{q}\\])*".format(q=q)
        parts.append(q + r"\s*" + body + q + r"\s*(?:\+|%\s*\(?|\.format\()")  # "..." + x / % / .format
        parts.append(r"\bf" + q + body.replace(r"[^" + q, r"[^{}" + q) + r"\{")  # f"... {x}"
    parts.append(r"`\s*" + _SQL_HEAD.format(q="`") + r"[^`]*\$\{")  # `... ${x}`
    return re.compile("(?i)(?:" + "|".join(parts) + ")")


_SQL_CONCAT_RE = _sql_concat_re()


CODE_RULES: list[LineRule] = [
    LineRule(
        _r(
            id="code.sql_concat",
            severity=HIGH,
            title="SQL을 문자열 이어붙이기로 만듦 (SQL 인젝션 위험)",
            explain=(
                "사용자 입력이 SQL 문장에 그대로 끼어들면, 입력값 하나로 다른 사람 데이터를 읽거나 테이블을 지울 수 "
                "있습니다."
            ),
            fix="쿼리 파라미터(placeholder, ? 또는 $1)나 ORM의 조건 메서드를 쓰세요.",
            fix_prompt=(
                "SQL 문을 문자열 이어붙이기나 템플릿 문자열로 만드는 코드가 있습니다. 모두 파라미터 바인딩 방식"
                "(예: db.query('... WHERE id = $1', [id]))이나 ORM 조건 메서드로 바꿔줘. 동작은 그대로 유지해줘."
            ),
        ),
        _SQL_CONCAT_RE,
        CODE_EXT,
    ),
    LineRule(
        _r(
            id="code.jwt_no_verify",
            severity=HIGH,
            title="로그인 토큰(JWT) 서명 검증을 끔",
            explain="서명을 검증하지 않으면 누구나 토큰을 위조해 다른 사용자나 관리자로 로그인할 수 있습니다.",
            fix="jwt.verify(또는 verify_signature=True)로 서명을 반드시 검증하고, 허용 알고리즘을 명시하세요.",
            fix_prompt=(
                "JWT를 서명 검증 없이 디코드하는 코드가 있습니다. 서명을 검증하는 함수(jwt.verify, "
                "jwt.decode(..., algorithms=[...]))로 바꾸고, 검증 실패 시 401을 돌려주게 해줘."
            ),
        ),
        re.compile(
            r"""(?:verify_signature["']?\s*:\s*False|verify\s*=\s*False|algorithms?\s*[:=]\s*\[?\s*["']none["']|jwt\.decode\([^)]*complete\s*:\s*true)"""
        ),
        CODE_EXT,
    ),
    LineRule(
        _r(
            id="code.eval",
            severity=MEDIUM,
            title="eval / new Function 사용",
            explain="외부 입력이 들어가면 서버나 브라우저에서 임의 코드가 실행될 수 있습니다.",
            fix="JSON.parse, 명시적 분기 등 eval 없는 방식으로 바꾸세요.",
            fix_prompt="eval 또는 new Function을 쓰는 코드를 같은 동작의 안전한 코드(JSON.parse, 조건 분기 등)로 바꿔줘.",
        ),
        re.compile(r"(?<![A-Za-z0-9_.])(?:eval\s*\(|new\s+Function\s*\()"),
        CODE_EXT,
    ),
    LineRule(
        _r(
            id="code.dangerous_html",
            severity=MEDIUM,
            title="HTML을 그대로 화면에 넣음 (XSS 위험)",
            explain="사용자가 입력한 글에 스크립트가 섞여 있으면 다른 방문자의 브라우저에서 실행되어 로그인 정보가 털릴 수 있습니다.",
            fix="가능하면 텍스트로 렌더링하고, HTML이 꼭 필요하면 DOMPurify 같은 sanitizer를 거치세요.",
            fix_prompt=(
                "dangerouslySetInnerHTML 또는 innerHTML에 값을 넣는 코드가 있습니다. 사용자 입력이 들어갈 수 있는 "
                "곳이면 DOMPurify로 정화한 뒤 넣거나 텍스트로 렌더링하도록 바꿔줘."
            ),
        ),
        re.compile(r"(?:dangerouslySetInnerHTML|\.innerHTML\s*=|v-html\s*=|\{@html\s)"),
        JS_EXT | frozenset({".html"}),
    ),
    LineRule(
        _r(
            id="config.cors_wildcard",
            severity=MEDIUM,
            category="config",
            title="CORS를 모든 사이트에 열어 둠",
            explain="아무 사이트에서나 내 API를 호출할 수 있습니다. 로그인 쿠키와 함께 쓰이면 다른 사이트가 사용자 대신 요청을 보낼 수 있습니다.",
            fix="허용할 내 도메인만 목록으로 지정하세요.",
            fix_prompt="CORS 설정이 모든 출처(*)를 허용합니다. 내 서비스 도메인만 허용하도록 환경변수 ALLOWED_ORIGINS 목록 기반으로 바꿔줘.",
        ),
        re.compile(
            r"""(?:Access-Control-Allow-Origin["']?\s*[,:]\s*["']\*["']|origin\s*:\s*["']\*["']|origin\s*:\s*true\b|allow_origins\s*=\s*\[\s*["']\*["']\s*\]|CORS_ALLOW_ALL_ORIGINS\s*=\s*True)"""
        ),
        CODE_EXT,
    ),
    LineRule(
        _r(
            id="config.debug_on",
            severity=MEDIUM,
            category="config",
            title="디버그 모드가 켜져 있음",
            explain="운영 서버에서 디버그 모드가 켜져 있으면 오류 화면에 코드와 설정값이 노출되고, 일부 프레임워크는 원격 코드 실행까지 가능합니다.",
            fix="운영 환경에서는 환경변수로 디버그를 끄세요.",
            fix_prompt="디버그 모드가 코드에 켜져 있습니다. 환경변수(예: DEBUG)로 제어하고 기본값은 꺼짐이 되도록 바꿔줘.",
        ),
        re.compile(r"(?:\bDEBUG\s*=\s*True\b|\.run\([^)]*debug\s*=\s*True)"),
        PY_EXT,
    ),
    LineRule(
        _r(
            id="code.token_localstorage",
            severity=LOW,
            title="로그인 토큰을 localStorage에 저장",
            explain="XSS가 하나라도 생기면 localStorage의 토큰은 바로 털립니다. HttpOnly 쿠키가 더 안전합니다.",
            fix="가능하면 HttpOnly, Secure, SameSite 쿠키로 세션을 관리하세요.",
            fix_prompt="로그인 토큰을 localStorage에 저장하고 있습니다. 가능한 범위에서 HttpOnly·Secure·SameSite 쿠키 기반 세션으로 바꾸는 방법을 제안하고 적용해줘.",
        ),
        re.compile(r"""localStorage\.setItem\(\s*["'`][^"'`]*(?:token|jwt|session|auth)[^"'`]*["'`]""", re.I),
        JS_EXT,
    ),
    LineRule(
        _r(
            id="code.http_url",
            severity=LOW,
            title="암호화되지 않은 http:// 주소로 API 호출",
            explain="http로 보내는 데이터는 중간에서 엿보거나 바꿀 수 있습니다.",
            fix="https:// 주소를 쓰세요.",
            fix_prompt="코드에서 외부 API를 http:// 주소로 호출하는 곳을 https://로 바꿔줘(로컬 주소 제외).",
        ),
        re.compile(r"""fetch\(\s*["'`]http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0)"""),
        JS_EXT,
    ),
]

# ---------------------------------------------------------------------------
# 파일 단위 규칙 (scanner.py에서 사용)
# ---------------------------------------------------------------------------

ENV_FILE_COMMITTED = _r(
    id="config.env_file_present",
    severity=HIGH,
    category="config",
    title=".env 파일이 저장소(또는 배포 파일)에 포함됨",
    explain=".env 파일에는 보통 비밀 키가 들어 있습니다. 저장소에 올라가면 저장소를 볼 수 있는 누구나 키를 가져갈 수 있습니다.",
    fix=(
        "저장소에서 .env 파일을 지우고(git rm --cached .env) .gitignore에 추가하세요. 이미 올라간 적이 있다면 "
        "안에 든 키는 모두 폐기·재발급해야 합니다."
    ),
    fix_prompt=(
        ".env 파일이 저장소에 포함되어 있습니다. (1) .gitignore에 .env, .env.local, .env.*.local을 추가해줘. "
        "(2) git rm --cached로 추적에서 빼줘(파일 자체는 로컬에 남겨). (3) 값 없이 변수 이름만 있는 .env.example을 "
        "만들어줘. 키 재발급은 내가 직접 할게."
    ),
)

ENV_FILE_PUBLIC_ONLY = _r(
    id="config.env_file_public_only",
    severity=LOW,
    category="config",
    title=".env 파일이 저장소에 있음 (현재는 공개용 값만 들어 있음)",
    explain=(
        "지금 들어 있는 값은 브라우저 공개용 변수(VITE_, NEXT_PUBLIC_ 등)뿐이라 당장 위험하지는 않습니다. "
        "다만 나중에 같은 파일에 비밀 키를 추가하면 그대로 저장소에 올라갑니다."
    ),
    fix=".env는 .gitignore에 넣고, 공개 값은 배포 플랫폼 환경변수나 .env.example로 관리하세요.",
    fix_prompt=ENV_FILE_COMMITTED.fix_prompt,
)

GITIGNORE_MISSING_ENV = _r(
    id="config.gitignore_env",
    severity=LOW,
    category="config",
    title=".gitignore에 .env가 없음",
    explain="지금은 .env가 없더라도, 나중에 만들면 실수로 저장소에 올라갈 수 있습니다.",
    fix=".gitignore에 .env와 .env*.local을 추가하세요.",
    fix_prompt=".gitignore에 .env, .env.local, .env.*.local 항목을 추가해줘.",
)

SUPABASE_NO_RLS = _r(
    id="supabase.rls_disabled",
    severity=HIGH,
    category="database",
    title="Supabase 테이블에 RLS(행 수준 보안)가 켜져 있지 않음",
    explain=(
        "RLS가 꺼진 테이블은 브라우저에 들어 있는 anon 키만으로 누구나 전체 데이터를 읽고, 고치고, 지울 수 "
        "있습니다. 바이브코딩 앱에서 가장 흔한 사고 원인입니다."
    ),
    fix=(
        "모든 테이블에 alter table ... enable row level security; 를 실행하고, 로그인한 본인 데이터만 다루는 정책"
        "(auth.uid() = user_id)을 추가하세요."
    ),
    fix_prompt=(
        "Supabase 마이그레이션에서 RLS가 켜지지 않은 테이블이 있습니다. 새 마이그레이션 파일을 만들어 해당 테이블마다 "
        "(1) alter table ... enable row level security; 를 추가하고 (2) 로그인 사용자가 자기 행만 조회·수정·삭제할 "
        "수 있는 정책(auth.uid() = user_id 형태, 컬럼 이름은 실제 스키마에 맞게)을 만들어줘. 공개 조회가 필요한 "
        "테이블이 있으면 나에게 먼저 물어봐줘."
    ),
)

SUPABASE_OPEN_POLICY = _r(
    id="supabase.policy_true",
    severity=HIGH,
    category="database",
    title="Supabase 정책이 모든 사용자에게 허용(using (true))",
    explain="RLS는 켜져 있지만 정책 조건이 true라서 사실상 누구에게나 열려 있습니다. 쓰기·삭제 정책이면 특히 위험합니다.",
    fix="정책 조건을 auth.uid() = user_id처럼 본인 데이터로 좁히세요. 공개 조회가 의도된 테이블이면 select에만 두세요.",
    fix_prompt=(
        "Supabase 정책 중 using (true) 또는 with check (true)인 것이 있습니다. 공개 조회가 의도된 select 정책이 "
        "아니라면 auth.uid() = user_id 형태로 본인 데이터만 허용하도록 고쳐줘. 각 정책의 의도가 불분명하면 목록으로 "
        "보여주고 나에게 물어봐줘."
    ),
)

FIREBASE_OPEN_RULES = _r(
    id="firebase.rules_open",
    severity=CRITICAL,
    category="database",
    title="Firebase 보안 규칙이 누구에게나 읽기·쓰기를 허용",
    explain="if true 규칙은 로그인하지 않은 사람도 데이터베이스나 저장소 파일을 전부 읽고 덮어쓰고 지울 수 있게 합니다.",
    fix="request.auth != null 이고 request.auth.uid == 문서 소유자 id 인 경우만 허용하도록 규칙을 바꾸세요.",
    fix_prompt=(
        "Firebase 보안 규칙(firestore.rules / storage.rules / database.rules.json)이 모두에게 열려 있습니다. 로그인한 "
        "사용자가 자기 문서만 읽고 쓸 수 있도록(request.auth.uid == resource.data.ownerId 등, 실제 필드명에 맞게) "
        "규칙을 다시 작성해줘. 공개로 둘 컬렉션이 있으면 나에게 먼저 물어봐줘."
    ),
)

SERVICE_ROLE_IN_CLIENT = _r(
    id="supabase.service_role_in_client",
    severity=CRITICAL,
    category="database",
    title="브라우저 코드에서 Supabase service_role 키를 사용",
    explain="브라우저에서 실행되는 파일이 service_role 키를 읽고 있습니다. 빌드 결과물에 키가 들어가 RLS가 전부 무력화됩니다.",
    fix="브라우저 코드에서는 anon 키만 쓰고, service_role 작업은 서버 API로 옮기세요.",
    fix_prompt=SUPABASE_SERVICE_ROLE_JWT.fix_prompt,
)

API_ROUTE_NO_AUTH = _r(
    id="api.route_no_auth",
    severity=MEDIUM,
    category="auth",
    title="로그인 확인 없이 데이터를 바꾸는 서버 API",
    explain=(
        "데이터를 추가·수정·삭제하는 서버 API(POST/PUT/PATCH/DELETE)에서 로그인 사용자 확인 코드를 찾지 못했습니다. "
        "주소만 알면 누구나 호출해 데이터를 바꿀 수 있습니다. service_role 키나 관리자 DB 연결을 쓰면 DB 권한 설정(RLS)도 적용되지 않아 더 위험합니다. "
        "미들웨어 등 다른 곳에서 확인한다면 오탐일 수 있습니다."
    ),
    fix=(
        "핸들러 맨 앞에서 로그인 사용자를 확인하고(Supabase: auth.getUser(), NextAuth: getServerSession(), Clerk: auth()), "
        "없으면 401을 돌려주세요. 바꾸려는 데이터가 그 사용자 것인지도 확인하세요. 웹훅이라면 서명 검증을 넣으세요."
    ),
    fix_prompt=(
        "이 서버 API 핸들러는 로그인 확인 없이 데이터를 바꾸고 있어. 핸들러 맨 앞에서 로그인 사용자를 확인하고 없으면 401을 돌려주게 해줘. "
        "수정·삭제하는 데이터가 그 사용자 소유인지도 검사해줘. 외부 서비스 웹훅이면 로그인 대신 서명 검증을 넣어줘. "
        "service_role 키를 쓰고 있다면 꼭 필요한지 검토하고, 가능하면 사용자 세션 기반 클라이언트로 바꿔줘."
    ),
)

API_MISSING_OWNERSHIP = _r(
    id="api.missing_ownership",
    severity=MEDIUM,
    category="auth",
    title="로그인은 확인하지만 남의 데이터도 바꿀 수 있는 서버 API (검토 필요)",
    explain=(
        "로그인 확인은 있지만, 요청으로 받은 id로 데이터를 수정·삭제하면서 그 데이터가 로그인한 사용자 것인지 조건을 걸지 않았습니다. "
        "로그인한 사람이 다른 사람의 id를 넣으면 남의 데이터를 바꾸거나 지울 수 있습니다. "
        "관리자 DB 연결(Prisma 등)이나 service_role 키는 DB 권한 설정(RLS)이 적용되지 않아 코드에서 직접 확인해야 합니다. "
        "앞에서 소유자를 따로 확인했다면 오탐일 수 있습니다."
    ),
    fix="수정·삭제 조건에 소유자 조건(예: user_id = 로그인 사용자 id)을 함께 넣거나, 먼저 조회해 소유자가 맞는지 확인한 뒤 바꾸세요.",
    fix_prompt=(
        "이 서버 API는 로그인 확인은 하지만, 요청으로 받은 id로 데이터를 수정·삭제할 때 그 데이터가 로그인 사용자 것인지 확인하지 않아. "
        "수정·삭제 조건에 소유자 조건(user_id 또는 owner_id = 현재 로그인 사용자 id)을 추가해줘. "
        "관리자 권한이 필요한 동작이면 역할(role) 확인을 넣고, 둘 다 아니면 403을 돌려주게 해줘."
    ),
)

# ---------------------------------------------------------------------------
# 배포된 사이트 외부 점검 (--url)
# ---------------------------------------------------------------------------

WEB_NO_HTTPS = _r(
    id="web.no_https",
    severity=HIGH,
    category="web",
    title="사이트가 HTTPS를 쓰지 않음",
    explain="접속 주소가 http:// 로 끝까지 열립니다. 로그인 정보와 데이터가 암호화되지 않은 채 오갑니다.",
    fix="호스팅(Vercel, Netlify 등)에서 HTTPS를 켜고 http 요청을 https로 자동 이동시키세요.",
    fix_prompt="배포된 사이트가 http로 열려. 호스팅 설정에서 HTTPS를 켜고, 모든 http 요청을 https로 리다이렉트하도록 설정 방법을 알려줘.",
)

WEB_MISSING_HEADERS = _r(
    id="web.missing_security_headers",
    severity=LOW,
    category="web",
    title="기본 보안 헤더가 빠져 있음",
    explain="브라우저가 사이트를 보호하도록 알려 주는 응답 헤더 일부가 없습니다. 바로 뚫리는 문제는 아니지만 XSS·클릭재킹 피해를 키울 수 있습니다.",
    fix="Content-Security-Policy, X-Content-Type-Options: nosniff, Referrer-Policy, X-Frame-Options(또는 CSP frame-ancestors), HSTS를 추가하세요.",
    fix_prompt=(
        "배포 사이트 응답에 보안 헤더가 빠져 있어. 이 프로젝트 프레임워크(예: next.config.js의 headers(), vercel.json, netlify.toml)에 맞게 "
        "X-Content-Type-Options, Referrer-Policy, X-Frame-Options, Strict-Transport-Security를 추가하고, "
        "Content-Security-Policy는 사이트가 깨지지 않도록 report-only로 먼저 넣는 방법을 알려줘."
    ),
)

WEB_ENV_EXPOSED = _r(
    id="web.env_exposed",
    severity=CRITICAL,
    category="web",
    title=".env 파일이 인터넷에 공개됨",
    explain="사이트 주소 뒤에 /.env 를 붙이면 환경변수 파일이 그대로 내려옵니다. 안에 든 키는 이미 유출된 것으로 봐야 합니다.",
    fix="즉시 해당 파일을 배포물에서 빼고, 파일 안의 모든 키를 폐기·재발급하세요.",
    fix_prompt=(
        "배포된 사이트에서 /.env 파일이 공개되어 있어. 이 파일이 배포 폴더(public, dist, build 등)에 들어가는 원인을 찾아서 막아줘. "
        "그리고 그 파일에 있던 키 목록을 정리해서 각각 어디서 폐기·재발급해야 하는지 알려줘."
    ),
)

WEB_GIT_EXPOSED = _r(
    id="web.git_exposed",
    severity=HIGH,
    category="web",
    title=".git 폴더가 인터넷에 공개됨",
    explain="사이트에서 /.git/ 경로가 열려 있어 소스 코드와 커밋 기록을 내려받을 수 있습니다. 과거 커밋의 비밀 키도 함께 노출됩니다.",
    fix="웹 서버에서 .git 경로를 차단하고 배포물에서 .git 폴더를 빼세요. 과거 커밋에 있던 키는 재발급하세요.",
    fix_prompt="배포된 사이트에서 /.git/ 경로가 열려 있어. 배포 방식에 맞게 .git 폴더가 업로드되지 않게 하고 서버에서 숨김 경로 접근을 막는 설정을 만들어줘.",
)

WEB_SOURCEMAP_EXPOSED = _r(
    id="web.sourcemap_exposed",
    severity=MEDIUM,
    category="web",
    title="소스맵(.map)이 공개되어 원본 코드가 보임",
    explain="배포된 JS의 소스맵이 열려 있어 누구나 압축 전 원본 코드를 볼 수 있습니다. 내부 API 경로나 실수로 넣은 값이 드러날 수 있습니다.",
    fix="운영 빌드에서 소스맵을 끄거나(Next.js: productionBrowserSourceMaps: false, Vite: build.sourcemap: false) 오류 추적 서비스에만 업로드하세요.",
    fix_prompt="운영 사이트에서 JS 소스맵이 공개돼. 이 프로젝트 빌드 설정에서 운영용 공개 소스맵을 끄고, 오류 추적용으로 필요하면 Sentry 등에만 업로드하도록 바꿔줘.",
)

DEP_VULN = _r(
    id="deps.npm_audit",
    severity=HIGH,
    category="dependency",
    title="알려진 취약점이 있는 npm 패키지 사용",
    explain="사용 중인 패키지 버전에 공개된 보안 취약점이 있습니다.",
    fix="npm audit fix 또는 해당 패키지를 패치된 버전으로 올리세요.",
    fix_prompt="npm audit에서 나온 취약 패키지를 패치된 버전으로 올려줘. 메이저 버전이 바뀌는 경우는 변경 사항을 먼저 알려줘.",
)

GITLEAKS_FINDING = _r(
    id="secret.gitleaks",
    severity=CRITICAL,
    category="secret",
    title="비밀 값 탐지(gitleaks)",
    explain="gitleaks가 비밀 키·토큰으로 판단한 값입니다.",
    fix=_SECRET_FIX,
    fix_prompt=_secret_prompt("비밀 키 또는 토큰"),
)

LINE_RULES: list[LineRule] = SECRET_RULES + [PUBLIC_ENV_SECRET] + CODE_RULES

ALL_RULES: dict[str, Rule] = {
    r.rule.id: r.rule for r in LINE_RULES
} | {
    r.id: r
    for r in (
        SUPABASE_SERVICE_ROLE_JWT,
        ENV_FILE_COMMITTED,
        ENV_FILE_PUBLIC_ONLY,
        GITIGNORE_MISSING_ENV,
        SUPABASE_NO_RLS,
        SUPABASE_OPEN_POLICY,
        FIREBASE_OPEN_RULES,
        SERVICE_ROLE_IN_CLIENT,
        API_ROUTE_NO_AUTH,
        API_MISSING_OWNERSHIP,
        WEB_NO_HTTPS,
        WEB_MISSING_HEADERS,
        WEB_ENV_EXPOSED,
        WEB_GIT_EXPOSED,
        WEB_SOURCEMAP_EXPOSED,
        DEP_VULN,
        GITLEAKS_FINDING,
    )
}
