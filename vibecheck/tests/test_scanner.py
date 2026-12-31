import tempfile
import unittest
from pathlib import Path

from vibecheck import report
from vibecheck.scanner import mask, scan

from sample_apps import build_clean, build_vulnerable


class VulnerableAppTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.root = build_vulnerable(Path(cls._td.name))
        cls.result = scan(cls.root, use_external=False)
        cls.ids = {f.rule_id for f in cls.result.findings}

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_expected_rules_fire(self):
        expected = {
            "secret.openai",
            "secret.aws",
            "secret.supabase_service_role",
            "env.public_prefix_secret",
            "config.env_file_present",
            "supabase.rls_disabled",
            "supabase.policy_true",
            "supabase.service_role_in_client",
            "firebase.rules_open",
            "code.sql_concat",
            "code.dangerous_html",
            "code.token_localstorage",
            "config.cors_wildcard",
            "config.debug_on",
            "api.route_no_auth",
        }
        self.assertTrue(expected <= self.ids, f"누락: {expected - self.ids}")

    def test_rls_reports_only_missing_table(self):
        tables = {f.detail for f in self.result.findings if f.rule_id == "supabase.rls_disabled"}
        self.assertEqual(tables, {"orders"})

    def test_select_only_true_policy_is_low(self):
        sevs = sorted(f.severity for f in self.result.findings if f.rule_id == "supabase.policy_true")
        self.assertEqual(sevs, ["high", "low"])

    def test_anon_jwt_not_flagged_as_service_role(self):
        files = {f.file for f in self.result.findings if f.rule_id == "secret.supabase_service_role"}
        self.assertEqual(files, {"scripts/seed.js"})

    def test_secrets_are_masked_in_output(self):
        md = report.to_markdown(self.result, "sample")
        html = report.to_html(self.result, "sample")
        for f in self.result.findings:
            if f.rule_id == "secret.openai":
                self.assertIn("****", f.snippet)
        self.assertNotIn("A1b2C3d4E5f6G7h8I9j0", md)
        self.assertNotIn("A1b2C3d4E5f6G7h8I9j0", html)
        self.assertNotIn("Z3Q4R5S6T7U8V9W0", md)

    def test_verdict_and_grade(self):
        self.assertEqual(self.result.verdict, "출시 보류")
        self.assertEqual(self.result.grade, "F")

    def test_combined_prompt_lists_every_rule(self):
        prompt = report.combined_prompt(self.result)
        for rid in self.ids:
            from vibecheck.rules import ALL_RULES

            self.assertIn(ALL_RULES[rid].title, prompt)


class CleanAppTest(unittest.TestCase):
    def test_clean_app_has_no_findings(self):
        with tempfile.TemporaryDirectory() as td:
            result = scan(build_clean(Path(td)), use_external=False)
            self.assertEqual(
                [(f.rule_id, f.file, f.line) for f in result.findings], [],
            )
            self.assertEqual(result.score, 100)
            self.assertEqual(result.verdict, "출시 가능")


class IgnoreAndPlaceholderTest(unittest.TestCase):
    def test_ignore_comment_and_placeholders(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env\n")
            (root / "a.py").write_text(
                'password = "your-password-here"\n'
                'api_key = "realLookingValue123"  # vibecheck:ignore\n'
                'secret = "Zx9QwErTy7Ui"\n'
            )
            result = scan(root, use_external=False)
            hits = [(f.rule_id, f.line) for f in result.findings]
            self.assertEqual(hits, [("secret.generic_assignment", 3)])


class RealWorldFalsePositiveTest(unittest.TestCase):
    """공개 저장소(vercel/nextjs-subscription-payments, mckaywrigley/chatbot-ui)에서 실제로 나왔던 오탐 재현."""

    def test_known_false_positives_are_not_reported(self):
        from sample_apps import _b64

        demo = ".".join([_b64({"alg": "HS256"}), _b64({"iss": "supabase-demo", "role": "service_role"}), "c2lnbmF0dXJlLWZha2U"])
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n")
            (root / "supabase").mkdir()
            (root / "supabase" / "config.toml").write_text('auth_token = "env(SUPABASE_AUTH_TOKEN)"\nsecret = "env(SECRET_VALUE)"\n')
            (root / "setup.sql").write_text(f"service_role_key TEXT := '{demo}';\n")
            (root / "settings.tsx").write_text("const org = process.env.NEXT_PUBLIC_OPENAI_ORGANIZATION_ID;\n")
            result = scan(root, use_external=False)
            self.assertEqual([(f.rule_id, f.file) for f in result.findings], [])

    def test_public_env_secret_names_still_caught(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n")
            (root / "a.ts").write_text(
                "const a = process.env.NEXT_PUBLIC_OPENAI_API_KEY;\n"
                "const b = import.meta.env.VITE_ANTHROPIC_KEY;\n"
                "const c = process.env.NEXT_PUBLIC_STRIPE_SECRET_KEY;\n"
                "const d = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;\n"
            )
            lines = [f.line for f in scan(root, use_external=False).findings if f.rule_id == "env.public_prefix_secret"]
            self.assertEqual(lines, [1, 2, 3])

    def test_vibe_app_false_positives(self):
        """Lovable·shadcn 계열 공개 앱 6곳 점검에서 나온 오탐 재현."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text("node_modules\n")
            (root / ".env").write_text(
                'SUPABASE_PROJECT_ID="abc"\nSUPABASE_URL="https://x.supabase.co"\n'
                'VITE_SUPABASE_URL="https://x.supabase.co"\nVITE_SUPABASE_PUBLISHABLE_KEY="sb_publishable_abc"\n'
            )
            ui = root / "src" / "components" / "ui"
            ui.mkdir(parents=True)
            (ui / "chart.tsx").write_text("<style dangerouslySetInnerHTML={{ __html: css }} />\n")
            (root / "src" / "Editor.tsx").write_text(
                "<button aria-label={`Delete ${post.title}`} />\n"
                "if (window.confirm(`Delete ${post.title}?`)) {}\n"
                "// 이 함수는 service_role 권한으로 실행됨\n"
            )
            (root / "src" / "login.test.ts").write_text('login({ password: "Abcdef123!" });\n')
            mig = root / "supabase" / "migrations"
            mig.mkdir(parents=True)
            (mig / "1.sql").write_text(
                "-- Create table for user XP\n"
                "create table public.xp (id int, user_id uuid);\n"
                "do $$ declare t text; begin for t in select tablename from pg_tables loop\n"
                "execute format('alter table public.%I enable row level security', t); end loop; end $$;\n"
                'create policy "svc" on public.xp for all to service_role using (true);\n'
            )
            (root / "scripts").mkdir()
            (root / "scripts" / "audit.mjs").write_text("q(`select * from public.${table}`);\n")
            result = scan(root, use_external=False)
            got = sorted((f.rule_id, f.severity, f.file) for f in result.findings)
            self.assertEqual(
                got,
                [
                    ("code.sql_concat", "medium", "scripts/audit.mjs"),
                    ("config.env_file_public_only", "low", ".env"),
                    ("supabase.rls_disabled", "medium", "supabase/migrations/1.sql"),
                ],
            )

    def test_real_sql_concat_still_caught(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env\n")
            (root / "q.ts").write_text(
                "db.query(`DELETE FROM posts WHERE id = ${id}`);\n"
                "db.query('SELECT * FROM users WHERE email = \\'' + email + '\\'');\n"
                "db.query(`UPDATE users SET name = ${name}`);\n"
            )
            (root / "q.py").write_text('cur.execute(f"INSERT INTO t VALUES ({v})")\n')
            hits = sorted((f.file, f.line) for f in scan(root, use_external=False).findings if f.rule_id == "code.sql_concat")
            self.assertEqual(hits, [("q.py", 1), ("q.ts", 1), ("q.ts", 2), ("q.ts", 3)])


class MaskTest(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(mask("short"), "****")
        self.assertEqual(mask("abcdefghijkl"), "abcd****kl")



class ApiRouteAuthTest(unittest.TestCase):
    """서버 API 인증 누락 규칙(api.route_no_auth)."""

    def _scan(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
            res = scan(root, use_external=False)
            return [(f.file, f.severity) for f in res.findings if f.rule_id == "api.route_no_auth"]

    def test_detects_unauthenticated_writes(self):
        hits = self._scan({
            "app/api/a/route.ts": "export async function POST(req: Request) {\n  await supabase.from('t').insert({ x: 1 });\n}\n",
            "pages/api/b.ts": "export default async function h(req, res) {\n  if (req.method === 'DELETE') {\n"
                              "    await prisma.post.delete({ where: { id: req.query.id } });\n  }\n}\n",
            "supabase/functions/c/index.ts": "Deno.serve(async (req) => {\n  await db.from('t').upsert({ a: 1 });\n});\n",
            "app/api/d/route.ts": "const admin = createClient(url, process.env.SUPABASE_SERVICE_ROLE_KEY!);\n"
                                  "export const PATCH = async () => { await admin.from('t').update({ a: 1 }); };\n",
        })
        self.assertEqual(sorted(hits), [
            ("app/api/a/route.ts", "medium"),
            ("app/api/d/route.ts", "high"),
            ("pages/api/b.ts", "medium"),
            ("supabase/functions/c/index.ts", "medium"),
        ])

    def test_auth_webhook_and_read_only_are_not_flagged(self):
        hits = self._scan({
            "app/api/a/route.ts": "export async function POST() {\n  const { data: { user } } = await supabase.auth.getUser();\n"
                                  "  if (!user) return new Response(null, { status: 401 });\n  await supabase.from('t').insert({ u: user.id });\n}\n",
            "app/api/stripe/route.ts": "export async function POST(req) {\n  const ev = stripe.webhooks.constructEvent(body, sig, secret);\n"
                                       "  await db.from('orders').update({ paid: true });\n}\n",
            "app/api/list/route.ts": "export async function GET() {\n  return Response.json(await db.from('t').select('*'));\n}\n",
            "app/api/chat/route.ts": "export async function POST(req) {\n  return Response.json(await openai.responses.create({ input: 'x' }));\n}\n",
            "app/api/clerk/route.ts": "import { auth } from '@clerk/nextjs/server';\nexport async function DELETE() {\n"
                                      "  const { userId } = await auth();\n  await db.from('t').delete().eq('owner', userId);\n}\n",
        })
        self.assertEqual(hits, [])

    def test_auth_middleware_lowers_severity(self):
        hits = self._scan({
            "middleware.ts": "export async function middleware(req) {\n  return await updateSession(req);\n}\n",
            "utils/supabase/middleware.ts":
                "export async function updateSession(request) {\n"
                "  const { data: { user } } = await supabase.auth.getUser();\n"
                "  if (!user) return NextResponse.redirect(new URL('/login', request.url));\n}\n",
            "app/api/a/route.ts": "export async function POST() {\n  await supabase.from('t').insert({ x: 1 });\n}\n",
        })
        self.assertEqual(hits, [("app/api/a/route.ts", "low")])

    def test_session_refresh_only_middleware_does_not_lower(self):
        # 12/26 Next.js 표본: 세션만 갱신하고 막지 않는 proxy.ts
        hits = self._scan({
            "proxy.ts": "export async function proxy(req) {\n  await supabase.auth.getSession();\n  return NextResponse.next();\n}\n",
            "app/api/a/route.ts": "export async function POST() {\n  await supabase.from('t').insert({ x: 1 });\n}\n",
        })
        self.assertEqual(hits, [("app/api/a/route.ts", "medium")])

    def test_write_through_db_helper(self):
        # 12/26 Next.js 표본: '@/lib/db'의 쓰기 함수를 불러 쓰는 라우트를 놓쳤던 문제
        hits = self._scan({
            "src/app/api/pay/route.ts":
                "import { recordPayment } from '@/lib/db';\n"
                "export async function POST(req) {\n  const b = await req.json();\n  return Response.json(await recordPayment(b.email, b.txn));\n}\n",
            "src/app/api/read/route.ts":
                "import { createClient } from '@/utils/supabase/server';\n"
                "export async function POST(req) {\n  const s = createClient();\n  return Response.json(await s.from('t').select());\n}\n",
        })
        self.assertEqual(hits, [("src/app/api/pay/route.ts", "medium")])



class MigrationHistoryTest(unittest.TestCase):
    """12/24 공개 앱 재검증에서 나온 오탐: 나중에 지운 정책, 의도한 공개 insert, 자체 인증 헬퍼."""

    def _scan(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
            return scan(root, use_external=False).findings

    def test_dropped_policy_is_not_reported(self):
        found = self._scan({
            "supabase/migrations/20260101_a.sql":
                "create table public.api_keys (id int);\n"
                "alter table public.api_keys enable row level security;\n"
                'CREATE POLICY "Service role can manage api_keys" ON public.api_keys FOR ALL USING (true) WITH CHECK (true);\n',
            "supabase/migrations/20260201_b.sql":
                'DROP POLICY IF EXISTS "Service role can manage api_keys" ON public.api_keys;\n'
                'CREATE POLICY "Service role can manage api_keys" ON public.api_keys FOR ALL TO service_role USING (true);\n',
        })
        self.assertEqual([f for f in found if f.rule_id == "supabase.policy_true"], [])

    def test_undropped_service_named_policy_is_high_with_hint(self):
        found = self._scan({
            "supabase/migrations/20260101_a.sql":
                "create table public.quotas (id int);\n"
                "alter table public.quotas enable row level security;\n"
                'CREATE POLICY "Service role can manage quotas" ON public.quotas FOR ALL USING (true) WITH CHECK (true);\n',
        })
        pol = [f for f in found if f.rule_id == "supabase.policy_true"]
        self.assertEqual(len(pol), 1)
        self.assertEqual(pol[0].severity, "high")
        self.assertIn("TO service_role", pol[0].detail)

    def test_insert_only_open_policy_is_medium(self):
        found = self._scan({
            "supabase/migrations/20260101_a.sql":
                "create table public.subscribers (email text);\n"
                "alter table public.subscribers enable row level security;\n"
                'CREATE POLICY "Anyone can subscribe" ON public.subscribers FOR INSERT TO anon WITH CHECK (true);\n',
        })
        pol = [f for f in found if f.rule_id == "supabase.policy_true"]
        self.assertEqual([f.severity for f in pol], ["medium"])

    def test_project_auth_helper_counts_as_auth(self):
        found = self._scan({
            "supabase/functions/delete-item/index.ts":
                'import { resolveAuthUserOrBypass } from "../_shared/auth.ts";\n'
                "Deno.serve(async (req) => {\n"
                "  const user = await resolveAuthUserOrBypass(req);\n"
                "  await supabase.from('items').delete().eq('id', 1).eq('owner', user.id);\n"
                "});\n",
        })
        self.assertEqual([f for f in found if f.rule_id == "api.route_no_auth"], [])


    def test_rate_limited_public_endpoint_is_medium(self):
        found = self._scan({
            "supabase/functions/submit-lead/index.ts":
                'import { enforceRateLimit } from "../_shared/rate_limit.ts";\n'
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\n"
                "Deno.serve(async (req) => {\n"
                "  await enforceRateLimit(req, 'lead', 20, 60000);\n"
                "  await supabase.from('leads').insert({ email: 'x' });\n"
                "});\n",
            "supabase/functions/nightly-job/index.ts":
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\n"
                "Deno.serve(async (req) => {\n"
                "  await supabase.from('items').delete().lt('expires_at', 'now()');\n"
                "});\n",
        })
        sev = {f.file.split('/')[2]: f.severity for f in found if f.rule_id == "api.route_no_auth"}
        self.assertEqual(sev, {"submit-lead": "medium", "nightly-job": "high"})


class CorsTuningTest(unittest.TestCase):
    """CORS 전체 허용의 위험도를 파일 내용으로 조정(12/25)."""

    def _cors(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
            res = scan(root, use_external=False)
            return {f.file: f.severity for f in res.findings if f.rule_id == "config.cors_wildcard"}

    def test_cors_levels(self):
        found = self._cors({
            "supabase/functions/hello/index.ts":
                "const corsHeaders = {\n  'Access-Control-Allow-Origin': '*',\n};\n"
                "Deno.serve(() => new Response('ok', { headers: { 'Access-Control-Allow-Origin': '*' } }));\n",
            "server/app.js":
                "app.use(cors({ origin: true, credentials: true }));\n",
            "server/session.js":
                "app.use(require('express-session')({}));\napp.use(cors({ origin: '*' }));\n",
        })
        self.assertEqual(found, {
            "supabase/functions/hello/index.ts": "low",
            "server/app.js": "high",
            "server/session.js": "medium",
        })


class NextjsSampleFalsePositiveTest(unittest.TestCase):
    """12/26 Next.js 표본에서 나온 오탐."""

    def _scan(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
            return scan(root, use_external=False).findings

    def test_prisma_without_supabase_has_no_rls_finding(self):
        found = self._scan({
            "package.json": '{"dependencies": {"@prisma/client": "6.0.0"}}',
            "prisma/migrations/0001_init/migration.sql": 'CREATE TABLE "Design" (id text primary key);\n',
        })
        self.assertEqual([f.rule_id for f in found if f.rule_id == "supabase.rls_disabled"], [])

    def test_supabase_project_still_checks_rls(self):
        found = self._scan({
            "package.json": '{"dependencies": {"@supabase/supabase-js": "2.0.0"}}',
            "db/schema.sql": "create table public.notes (id int);\n",
        })
        self.assertEqual([f.rule_id for f in found if f.rule_id == "supabase.rls_disabled"], ["supabase.rls_disabled"])

    def test_docs_and_filler_values_are_skipped(self):
        found = self._scan({
            "README.md": "Set NEXT_PUBLIC_OPENAI_API_KEY in your env.\n",
            "src/Deploy.tsx": '<input placeholder="ghp_' + "x" * 36 + '" />\n',
        })
        self.assertEqual([f.rule_id for f in found if f.rule_id in ("env.public_prefix_secret", "secret.github")], [])


class OwnershipTest(unittest.TestCase):
    """소유권 확인 누락(api.missing_ownership) 초안, 12/27."""

    def _own(self, files: dict[str, str]):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            for rel, text in files.items():
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(text, "utf-8")
            return sorted(f.file for f in scan(root, use_external=False).findings if f.rule_id == "api.missing_ownership")

    AUTH = "  const { data: { user } } = await userClient.auth.getUser();\n  if (!user) return new Response('no', { status: 401 });\n"

    def test_request_id_without_owner_is_flagged(self):
        found = self._own({
            "supabase/functions/rate/index.ts":
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\nDeno.serve(async (req) => {\n" + self.AUTH +
                "  const { id, rating } = await req.json();\n"
                "  await admin.from('letters').update({ rating }).eq('id', id);\n});\n",
            "app/api/notes/[id]/route.ts":
                "export async function DELETE(req, { params }) {\n  const session = await getServerSession();\n"
                "  if (!session) return new Response('no', { status: 401 });\n"
                "  const { id } = await params;\n  await prisma.note.delete({ where: { id } });\n}\n",
        })
        self.assertEqual(found, ["app/api/notes/[id]/route.ts", "supabase/functions/rate/index.ts"])

    def test_id_through_intermediate_variable(self):
        # 12/30 미탐 측정: json = await req.json(); const { fileId } = json
        found = self._own({
            "app/api/files/route.ts":
                "export async function POST(req) {\n  const json = await req.json();\n  const { fileId } = json;\n"
                "  const profile = await getServerProfile();\n"
                "  const admin = createClient(url, process.env.SUPABASE_SERVICE_ROLE_KEY);\n"
                "  await admin.from('files').update({ tokens: 1 }).eq('id', fileId);\n}\n",
        })
        self.assertEqual(found, ["app/api/files/route.ts"])

    def test_slug_and_xxx_id_keys(self):
        # 12/31: id 외 식별자 이름도 본다. 서명 확인 웹훅은 제외
        found = self._own({
            "app/api/posts/[slug]/route.ts":
                "export async function DELETE(req, { params }) {\n  const session = await getServerSession();\n"
                "  const { slug } = await params;\n  await prisma.post.delete({ where: { slug } });\n}\n",
            "supabase/functions/orders/index.ts":
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\nDeno.serve(async (req) => {\n" + self.AUTH +
                "  const { orderId } = await req.json();\n"
                "  await admin.from('orders').update({ status: 'x' }).eq('order_id', orderId);\n});\n",
            "supabase/functions/mail-hook/index.ts":
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\nDeno.serve(async (req) => {\n"
                "  const ok = await verifyResendSignature(req);\n  if (!ok) return new Response('no', { status: 401 });\n"
                "  const event = await req.json();\n"
                "  await admin.from('sends').update({ e: 1 }).eq('resend_id', event.emailId);\n});\n",
        })
        self.assertEqual(found, ["app/api/posts/[slug]/route.ts", "supabase/functions/orders/index.ts"])

    def test_owner_condition_or_prior_check_is_not_flagged(self):
        found = self._own({
            "app/api/a/[id]/route.ts":
                "export async function DELETE(req, { params }) {\n  const session = await getServerSession();\n"
                "  const { id } = await params;\n  await prisma.note.deleteMany({ where: { id, userId: session.user.id } });\n}\n",
            "app/api/b/[id]/route.ts":
                "export async function PATCH(req, { params }) {\n  const session = await getServerSession();\n  const { id } = await params;\n"
                "  const access = await resolveNoteAccess(req, id);\n  if (!access.canEdit) return new Response('no', { status: 403 });\n"
                "  await prisma.note.update({ where: { id }, data: {} });\n}\n",
            "supabase/functions/job/index.ts":
                "const key = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY');\nDeno.serve(async (req) => {\n" + self.AUTH +
                "  const { data: rows } = await admin.from('jobs').select('*');\n"
                "  for (const row of rows) await admin.from('jobs').update({ done: true }).eq('id', row.id);\n});\n",
            "app/api/c/[id]/route.ts":
                "export async function DELETE(req, { params }) {\n  const { data: { user } } = await supabase.auth.getUser();\n"
                "  const { id } = await params;\n  await supabase.from('notes').delete().eq('id', id);\n}\n",
        })
        self.assertEqual(found, [])


class ReactAppPrefixTest(unittest.TestCase):
    """Next.js 프로젝트의 REACT_APP_ 변수(12/28)."""

    def _hits(self, pkg: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            (root / "package.json").write_text(pkg, "utf-8")
            (root / "app/api/u").mkdir(parents=True)
            (root / "app/api/u/route.ts").write_text("const s = process.env.REACT_APP_STREAM_SECRET;\n", "utf-8")
            return [f for f in scan(root, use_external=False).findings if f.rule_id == "env.public_prefix_secret"]

    def test_next_project_ignores_react_app(self):
        self.assertEqual(self._hits('{"dependencies": {"next": "16.0.0"}}'), [])

    def test_cra_project_still_flags_react_app(self):
        self.assertEqual(len(self._hits('{"dependencies": {"react-scripts": "5.0.1"}}')), 1)


class LocaleMiddlewareTest(unittest.TestCase):
    """언어 경로 redirect만 있는 미들웨어(12/29)."""

    def _sev(self, mw: str):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".gitignore").write_text(".env*\n", "utf-8")
            (root / "middleware.ts").write_text(mw, "utf-8")
            (root / "app/api/a").mkdir(parents=True)
            (root / "app/api/a/route.ts").write_text(
                "export async function POST() {\n  await supabase.from('t').insert({ x: 1 });\n}\n", "utf-8")
            return [f.severity for f in scan(root, use_external=False).findings if f.rule_id == "api.route_no_auth"]

    def test_locale_redirect_is_not_auth(self):
        mw = ("export async function middleware(req) {\n  await supabase.auth.getSession();\n"
              "  if (!hasLocale) return NextResponse.redirect(new URL(`/${locale}${pathname}`, req.url));\n}\n")
        self.assertEqual(self._sev(mw), ["medium"])

    def test_login_redirect_is_auth(self):
        mw = ("export async function middleware(req) {\n  const { data: { user } } = await supabase.auth.getUser();\n"
              "  if (!user) return NextResponse.redirect(new URL('/login', req.url));\n}\n")
        self.assertEqual(self._sev(mw), ["low"])

    def test_guard_condition_redirect_is_auth(self):
        mw = ("export async function middleware(req) {\n  const session = await getSession(req);\n"
              "  if (!session) { return NextResponse.redirect(new URL('/', req.url)); }\n}\n")
        self.assertEqual(self._sev(mw), ["low"])

if __name__ == "__main__":
    unittest.main()
