"""테스트·샘플 리포트용 가짜 앱을 임시 폴더에 만든다.

가짜 키 문자열도 저장소에 그대로 두면 GitHub 비밀 탐지에 걸릴 수 있어, 실행할 때 조각을 이어 붙여 만든다.
여기 나오는 키는 모두 실존하지 않는 값이다.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path


def _b64(obj) -> str:
    return base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip("=")


def fake_jwt(role: str) -> str:
    return ".".join([_b64({"alg": "HS256", "typ": "JWT"}), _b64({"iss": "supabase", "role": role, "ref": "abcd"}), "c2lnbmF0dXJlLWZha2UtZm9yLXRlc3RzLW9ubHk"])


def _w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, "utf-8")


def build_vulnerable(root: Path) -> Path:
    """흔한 바이브코딩 실수를 모아 둔 Next.js + Supabase 스타일 앱."""
    openai_key = "sk-" + "proj-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8"
    aws_key = "AKIA" + "Z3Q4R5S6T7U8V9W0"
    service_jwt = fake_jwt("service_role")
    anon_jwt = fake_jwt("anon")

    _w(root, ".gitignore", "node_modules\n.next\n")
    _w(root, ".env.local", f"NEXT_PUBLIC_SUPABASE_ANON_KEY={anon_jwt}\nNEXT_PUBLIC_OPENAI_API_KEY={openai_key}\n")
    _w(root, ".env.example", "NEXT_PUBLIC_SUPABASE_URL=\nNEXT_PUBLIC_SUPABASE_ANON_KEY=\n")
    _w(
        root,
        "lib/openai.ts",
        f'import OpenAI from "openai";\nexport const client = new OpenAI({{ apiKey: "{openai_key}" }});\n',
    )
    _w(
        root,
        "app/admin/page.tsx",
        '"use client";\nimport { createClient } from "@supabase/supabase-js";\n'
        "const supabase = createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, "
        "process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY!);\n"
        "export default function Admin({ bio }: { bio: string }) {\n"
        "  localStorage.setItem('auth_token', 'x');\n"
        "  return <div dangerouslySetInnerHTML={{ __html: bio }} />;\n}\n",
    )
    _w(
        root,
        "app/api/orders/route.ts",
        "import { db } from '@/lib/db';\n"
        "export async function GET(req: Request) {\n"
        "  const id = new URL(req.url).searchParams.get('id');\n"
        "  const rows = await db.query(`SELECT * FROM orders WHERE user_id = ${id}`);\n"
        "  return new Response(JSON.stringify(rows), { headers: { 'Access-Control-Allow-Origin': '*' } });\n}\n",
    )
    _w(
        root,
        "app/api/profile/route.ts",
        "import { createClient } from '@supabase/supabase-js';\n"
        "const admin = createClient(process.env.SUPABASE_URL!, process.env.SUPABASE_SERVICE_ROLE_KEY!);\n"
        "export async function POST(req: Request) {\n"
        "  const { userId, bio } = await req.json();\n"
        "  await admin.from('profiles').update({ bio }).eq('user_id', userId);\n"
        "  return Response.json({ ok: true });\n}\n",
    )
    _w(
        root,
        "app/api/posts/[id]/route.ts",
        "import { prisma } from '@/lib/prisma';\n"
        "import { getServerSession } from 'next-auth';\n"
        "export async function DELETE(req: Request, { params }: { params: { id: string } }) {\n"
        "  const session = await getServerSession();\n"
        "  if (!session) return new Response('Unauthorized', { status: 401 });\n"
        "  await prisma.post.delete({ where: { id: params.id } });\n"
        "  return Response.json({ ok: true });\n}\n",
    )
    _w(root, "scripts/seed.js", f"const SUPABASE_KEY = '{service_jwt}';\nconst AWS = '{aws_key}';\n")
    _w(
        root,
        "supabase/migrations/0001_init.sql",
        "create table public.profiles (id uuid primary key, user_id uuid, bio text);\n"
        "create table public.orders (id serial primary key, user_id uuid, total int);\n"
        "alter table public.profiles enable row level security;\n"
        'create policy "anyone can update" on public.profiles for update using (true);\n'
        'create policy "public read" on public.profiles for select using (true);\n',
    )
    _w(
        root,
        "firestore.rules",
        "rules_version = '2';\nservice cloud.firestore {\n  match /databases/{db}/documents {\n"
        "    match /{document=**} {\n      allow read, write: if true;\n    }\n  }\n}\n",
    )
    _w(root, "server/app.py", "from flask import Flask\napp = Flask(__name__)\napp.run(debug=True)\n")
    return root


def build_clean(root: Path) -> Path:
    """기본 수칙을 지킨 앱. 발견 항목이 없어야 한다."""
    _w(root, ".gitignore", "node_modules\n.env*\n!.env.example\n")
    _w(root, ".env.example", "NEXT_PUBLIC_SUPABASE_URL=\nNEXT_PUBLIC_SUPABASE_ANON_KEY=\nOPENAI_API_KEY=\n")
    _w(
        root,
        "app/api/chat/route.ts",
        "import OpenAI from 'openai';\nconst client = new OpenAI({ apiKey: process.env.OPENAI_API_KEY });\n"
        "export async function POST(req: Request) {\n  const { q } = await req.json();\n"
        "  const r = await client.responses.create({ model: 'gpt', input: q });\n  return Response.json(r);\n}\n",
    )
    _w(
        root,
        "app/api/orders/route.ts",
        "import { db } from '@/lib/db';\nexport async function GET(req: Request) {\n"
        "  const id = new URL(req.url).searchParams.get('id');\n"
        "  const rows = await db.query('SELECT * FROM orders WHERE user_id = $1', [id]);\n"
        "  return Response.json(rows);\n}\n",
    )
    _w(
        root,
        "supabase/migrations/0001_init.sql",
        "create table public.orders (id serial primary key, user_id uuid, total int);\n"
        "alter table public.orders enable row level security;\n"
        'create policy "own orders" on public.orders for select using (auth.uid() = user_id);\n',
    )
    _w(
        root,
        "firestore.rules",
        "rules_version = '2';\nservice cloud.firestore {\n  match /databases/{db}/documents {\n"
        "    match /users/{uid} {\n      allow read, write: if request.auth != null && request.auth.uid == uid;\n"
        "    }\n  }\n}\n",
    )
    return root
