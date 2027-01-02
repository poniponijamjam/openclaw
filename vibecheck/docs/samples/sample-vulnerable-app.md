# 출시 전 보안 점검 리포트: sample-vulnerable-app

- 점검 일시: 2027-01-02 03:07
- 점검 파일 수: 11
- 점수: 0점 / 100 (등급 F)
- 판정: 출시 보류
- 발견 항목: 치명 6 · 높음 7 · 보통 3 · 낮음 3

> 이 리포트는 자동 규칙 점검 결과입니다. 침투 테스트, 보안 인증, 법률 검토가 아니며, 점검 규칙에 없는 문제는 찾지 못할 수 있습니다. 탐지 결과 중 일부는 실제 위험이 아닌 오탐일 수 있으니 위치를 직접 확인해 주세요.

## 발견 항목

### 1. [치명] Firebase 보안 규칙이 누구에게나 읽기·쓰기를 허용

**왜 위험한가:** if true 규칙은 로그인하지 않은 사람도 데이터베이스나 저장소 파일을 전부 읽고 덮어쓰고 지울 수 있게 합니다.

**고치는 방법:** request.auth != null 이고 request.auth.uid == 문서 소유자 id 인 경우만 허용하도록 규칙을 바꾸세요.

**위치:**

- `firestore.rules:5` — `allow read, write: if true;`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
Firebase 보안 규칙(firestore.rules / storage.rules / database.rules.json)이 모두에게 열려 있습니다. 로그인한 사용자가 자기 문서만 읽고 쓸 수 있도록(request.auth.uid == resource.data.ownerId 등, 실제 필드명에 맞게) 규칙을 다시 작성해줘. 공개로 둘 컬렉션이 있으면 나에게 먼저 물어봐줘.
```

### 2. [치명] AWS 액세스 키가 코드에 노출됨

**왜 위험한가:** AWS 키가 새면 서버·저장소를 마음대로 쓰이거나 큰 요금이 청구될 수 있습니다.

**고치는 방법:** 1) 해당 키를 발급한 서비스 콘솔에서 키를 즉시 폐기하고 새로 발급하세요. 코드에서 지우는 것만으로는 부족합니다. 이미 저장소 기록이나 배포 파일에 남아 있을 수 있습니다. 2) 새 키는 서버 쪽 환경변수에만 두고, 브라우저로 내려가는 코드에서는 읽지 않게 하세요.

**위치:**

- `scripts/seed.js:2` — `const AWS = 'AKIA****W0';`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
이 프로젝트 코드에 AWS 액세스 키가 직접 적혀 있습니다. 다음을 해주세요: (1) 코드에 적힌 값을 모두 지우고 서버 쪽 환경변수에서 읽도록 바꿔줘. (2) 이 값이 브라우저(클라이언트) 번들에 포함되지 않도록, 이 키를 쓰는 호출은 서버 API 라우트나 서버 함수로 옮겨줘. (3) .env 파일이 .gitignore에 들어 있는지 확인하고 없으면 추가해줘. (4) .env.example에는 값 없이 변수 이름만 남겨줘. 키 폐기와 재발급은 내가 직접 할게.
```

### 3. [치명] OpenAI API 키가 코드에 노출됨

**왜 위험한가:** 이 키가 있으면 누구나 내 계정으로 OpenAI를 호출할 수 있고, 요금이 내 카드로 청구됩니다.

**고치는 방법:** 1) 해당 키를 발급한 서비스 콘솔에서 키를 즉시 폐기하고 새로 발급하세요. 코드에서 지우는 것만으로는 부족합니다. 이미 저장소 기록이나 배포 파일에 남아 있을 수 있습니다. 2) 새 키는 서버 쪽 환경변수에만 두고, 브라우저로 내려가는 코드에서는 읽지 않게 하세요.

**위치:**

- `.env.local:2` — `NEXT_PUBLIC_OPENAI_API_KEY=sk-p****r8`
- `lib/openai.ts:2` — `export const client = new OpenAI({ apiKey: "sk-p****r8" });`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
이 프로젝트 코드에 OpenAI API 키가 직접 적혀 있습니다. 다음을 해주세요: (1) 코드에 적힌 값을 모두 지우고 서버 쪽 환경변수에서 읽도록 바꿔줘. (2) 이 값이 브라우저(클라이언트) 번들에 포함되지 않도록, 이 키를 쓰는 호출은 서버 API 라우트나 서버 함수로 옮겨줘. (3) .env 파일이 .gitignore에 들어 있는지 확인하고 없으면 추가해줘. (4) .env.example에는 값 없이 변수 이름만 남겨줘. 키 폐기와 재발급은 내가 직접 할게.
```

### 4. [치명] Supabase service_role 키가 코드에 노출됨

**왜 위험한가:** service_role 키는 RLS(행 수준 보안)를 모두 무시하는 관리자 키입니다. 이 키가 새면 데이터베이스 전체를 누구나 읽고 지울 수 있습니다.

**고치는 방법:** Supabase 대시보드 > Project Settings > API에서 키를 재발급(JWT secret 교체)하세요. 브라우저 코드에서는 anon 키만 쓰고, service_role 키는 서버에서만 쓰세요.

**위치:**

- `scripts/seed.js:1` — `const SUPABASE_KEY = 'eyJh****Hk';`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
Supabase service_role 키가 코드에 들어 있습니다. (1) 코드에서 값을 지우고 서버 전용 환경변수 SUPABASE_SERVICE_ROLE_KEY에서 읽게 해줘. (2) 브라우저에서 실행되는 코드(컴포넌트, 'use client' 파일, NEXT_PUBLIC_/VITE_ 변수)에서는 anon 키만 쓰도록 바꿔줘. (3) service_role이 꼭 필요한 작업은 서버 API 라우트로 옮기고, 그 라우트에 로그인 사용자 확인을 넣어줘.
```

### 5. [치명] 브라우저 코드에서 Supabase service_role 키를 사용

**왜 위험한가:** 브라우저에서 실행되는 파일이 service_role 키를 읽고 있습니다. 빌드 결과물에 키가 들어가 RLS가 전부 무력화됩니다.

**고치는 방법:** 브라우저 코드에서는 anon 키만 쓰고, service_role 작업은 서버 API로 옮기세요.

**위치:**

- `app/admin/page.tsx:3` — `const supabase = createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY!);`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
Supabase service_role 키가 코드에 들어 있습니다. (1) 코드에서 값을 지우고 서버 전용 환경변수 SUPABASE_SERVICE_ROLE_KEY에서 읽게 해줘. (2) 브라우저에서 실행되는 코드(컴포넌트, 'use client' 파일, NEXT_PUBLIC_/VITE_ 변수)에서는 anon 키만 쓰도록 바꿔줘. (3) service_role이 꼭 필요한 작업은 서버 API 라우트로 옮기고, 그 라우트에 로그인 사용자 확인을 넣어줘.
```

### 6. [높음] 로그인 확인 없이 데이터를 바꾸는 서버 API

**왜 위험한가:** 데이터를 추가·수정·삭제하는 서버 API(POST/PUT/PATCH/DELETE)에서 로그인 사용자 확인 코드를 찾지 못했습니다. 주소만 알면 누구나 호출해 데이터를 바꿀 수 있습니다. service_role 키나 관리자 DB 연결을 쓰면 DB 권한 설정(RLS)도 적용되지 않아 더 위험합니다. 미들웨어 등 다른 곳에서 확인한다면 오탐일 수 있습니다.

**고치는 방법:** 핸들러 맨 앞에서 로그인 사용자를 확인하고(Supabase: auth.getUser(), NextAuth: getServerSession(), Clerk: auth()), 없으면 401을 돌려주세요. 바꾸려는 데이터가 그 사용자 것인지도 확인하세요. 웹훅이라면 서명 검증을 넣으세요.

**위치:**

- `app/api/profile/route.ts:3` (service_role 키로 DB에 쓰므로 RLS가 적용되지 않음) — `export async function POST(req: Request) {`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
이 서버 API 핸들러는 로그인 확인 없이 데이터를 바꾸고 있어. 핸들러 맨 앞에서 로그인 사용자를 확인하고 없으면 401을 돌려주게 해줘. 수정·삭제하는 데이터가 그 사용자 소유인지도 검사해줘. 외부 서비스 웹훅이면 로그인 대신 서명 검증을 넣어줘. service_role 키를 쓰고 있다면 꼭 필요한지 검토하고, 가능하면 사용자 세션 기반 클라이언트로 바꿔줘.
```

### 7. [높음] SQL을 문자열 이어붙이기로 만듦 (SQL 인젝션 위험)

**왜 위험한가:** 사용자 입력이 SQL 문장에 그대로 끼어들면, 입력값 하나로 다른 사람 데이터를 읽거나 테이블을 지울 수 있습니다.

**고치는 방법:** 쿼리 파라미터(placeholder, ? 또는 $1)나 ORM의 조건 메서드를 쓰세요.

**위치:**

- `app/api/orders/route.ts:4` — `const rows = await db.query(`SELECT * FROM orders WHERE user_id = ${id}`);`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
SQL 문을 문자열 이어붙이기나 템플릿 문자열로 만드는 코드가 있습니다. 모두 파라미터 바인딩 방식(예: db.query('... WHERE id = $1', [id]))이나 ORM 조건 메서드로 바꿔줘. 동작은 그대로 유지해줘.
```

### 8. [높음] .env 파일이 저장소(또는 배포 파일)에 포함됨

**왜 위험한가:** .env 파일에는 보통 비밀 키가 들어 있습니다. 저장소에 올라가면 저장소를 볼 수 있는 누구나 키를 가져갈 수 있습니다.

**고치는 방법:** 저장소에서 .env 파일을 지우고(git rm --cached .env) .gitignore에 추가하세요. 이미 올라간 적이 있다면 안에 든 키는 모두 폐기·재발급해야 합니다.

**위치:**

- `.env.local` — `.env.local`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
.env 파일이 저장소에 포함되어 있습니다. (1) .gitignore에 .env, .env.local, .env.*.local을 추가해줘. (2) git rm --cached로 추적에서 빼줘(파일 자체는 로컬에 남겨). (3) 값 없이 변수 이름만 있는 .env.example을 만들어줘. 키 재발급은 내가 직접 할게.
```

### 9. [높음] 브라우저에 공개되는 환경변수에 비밀 값이 들어감

**왜 위험한가:** NEXT_PUBLIC_, VITE_, REACT_APP_, EXPO_PUBLIC_, PUBLIC_ 로 시작하는 변수는 빌드할 때 브라우저 코드에 그대로 박힙니다. 여기에 비밀 키를 넣으면 사이트 방문자 누구나 개발자 도구로 볼 수 있습니다.

**고치는 방법:** 비밀 키는 접두사 없는 서버 전용 변수로 옮기고, 그 키를 쓰는 호출은 서버 API로 옮기세요.

**위치:**

- `.env.local:2` — `NEXT_PUBLIC_OPENAI_API_KEY=sk-p****r8`
- `app/admin/page.tsx:3` — `const supabase = createClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY!);`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
공개 접두사(NEXT_PUBLIC_, VITE_ 등)가 붙은 환경변수에 비밀 키가 들어 있습니다. 이 변수를 접두사 없는 서버 전용 변수로 바꾸고, 이 키를 쓰는 외부 API 호출을 서버 API 라우트로 옮겨줘. 브라우저 코드는 그 서버 API만 호출하게 해줘.
```

### 10. [높음] Supabase 정책이 모든 사용자에게 허용(using (true))

**왜 위험한가:** RLS는 켜져 있지만 정책 조건이 true라서 사실상 누구에게나 열려 있습니다. 쓰기·삭제 정책이면 특히 위험합니다.

**고치는 방법:** 정책 조건을 auth.uid() = user_id처럼 본인 데이터로 좁히세요. 공개 조회가 의도된 테이블이면 select에만 두세요.

**위치:**

- `supabase/migrations/0001_init.sql:4` — `create policy "anyone can update" on public.profiles for update using (true);`
- `supabase/migrations/0001_init.sql:5` (조회(select) 전용 공개 정책: 의도한 공개 데이터인지 확인) — `create policy "public read" on public.profiles for select using (true);`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
Supabase 정책 중 using (true) 또는 with check (true)인 것이 있습니다. 공개 조회가 의도된 select 정책이 아니라면 auth.uid() = user_id 형태로 본인 데이터만 허용하도록 고쳐줘. 각 정책의 의도가 불분명하면 목록으로 보여주고 나에게 물어봐줘.
```

### 11. [높음] Supabase 테이블에 RLS(행 수준 보안)가 켜져 있지 않음

**왜 위험한가:** RLS가 꺼진 테이블은 브라우저에 들어 있는 anon 키만으로 누구나 전체 데이터를 읽고, 고치고, 지울 수 있습니다. 바이브코딩 앱에서 가장 흔한 사고 원인입니다.

**고치는 방법:** 모든 테이블에 alter table ... enable row level security; 를 실행하고, 로그인한 본인 데이터만 다루는 정책(auth.uid() = user_id)을 추가하세요.

**위치:**

- `supabase/migrations/0001_init.sql:2` (orders) — `테이블: orders`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
Supabase 마이그레이션에서 RLS가 켜지지 않은 테이블이 있습니다. 새 마이그레이션 파일을 만들어 해당 테이블마다 (1) alter table ... enable row level security; 를 추가하고 (2) 로그인 사용자가 자기 행만 조회·수정·삭제할 수 있는 정책(auth.uid() = user_id 형태, 컬럼 이름은 실제 스키마에 맞게)을 만들어줘. 공개 조회가 필요한 테이블이 있으면 나에게 먼저 물어봐줘.
```

### 12. [보통] 로그인은 확인하지만 남의 데이터도 바꿀 수 있는 서버 API (검토 필요)

**왜 위험한가:** 로그인 확인은 있지만, 요청으로 받은 id로 데이터를 수정·삭제하면서 그 데이터가 로그인한 사용자 것인지 조건을 걸지 않았습니다. 로그인한 사람이 다른 사람의 id를 넣으면 남의 데이터를 바꾸거나 지울 수 있습니다. 관리자 DB 연결(Prisma 등)이나 service_role 키는 DB 권한 설정(RLS)이 적용되지 않아 코드에서 직접 확인해야 합니다. 앞에서 소유자를 따로 확인했다면 오탐일 수 있습니다.

**고치는 방법:** 수정·삭제 조건에 소유자 조건(예: user_id = 로그인 사용자 id)을 함께 넣거나, 먼저 조회해 소유자가 맞는지 확인한 뒤 바꾸세요.

**위치:**

- `app/api/posts/[id]/route.ts:6` (소유자 조건 없이 요청에서 받은 식별자(id, slug 등)만으로 수정·삭제함. 앞에서 소유자를 따로 확인했는지 검토) — `prisma.post.delete({ where: { id: params.id } })`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
이 서버 API는 로그인 확인은 하지만, 요청으로 받은 id로 데이터를 수정·삭제할 때 그 데이터가 로그인 사용자 것인지 확인하지 않아. 수정·삭제 조건에 소유자 조건(user_id 또는 owner_id = 현재 로그인 사용자 id)을 추가해줘. 관리자 권한이 필요한 동작이면 역할(role) 확인을 넣고, 둘 다 아니면 403을 돌려주게 해줘.
```

### 13. [보통] HTML을 그대로 화면에 넣음 (XSS 위험)

**왜 위험한가:** 사용자가 입력한 글에 스크립트가 섞여 있으면 다른 방문자의 브라우저에서 실행되어 로그인 정보가 털릴 수 있습니다.

**고치는 방법:** 가능하면 텍스트로 렌더링하고, HTML이 꼭 필요하면 DOMPurify 같은 sanitizer를 거치세요.

**위치:**

- `app/admin/page.tsx:6` — `return <div dangerouslySetInnerHTML={{ __html: bio }} />;`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
dangerouslySetInnerHTML 또는 innerHTML에 값을 넣는 코드가 있습니다. 사용자 입력이 들어갈 수 있는 곳이면 DOMPurify로 정화한 뒤 넣거나 텍스트로 렌더링하도록 바꿔줘.
```

### 14. [보통] 디버그 모드가 켜져 있음

**왜 위험한가:** 운영 서버에서 디버그 모드가 켜져 있으면 오류 화면에 코드와 설정값이 노출되고, 일부 프레임워크는 원격 코드 실행까지 가능합니다.

**고치는 방법:** 운영 환경에서는 환경변수로 디버그를 끄세요.

**위치:**

- `server/app.py:3` — `app.run(debug=True)`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
디버그 모드가 코드에 켜져 있습니다. 환경변수(예: DEBUG)로 제어하고 기본값은 꺼짐이 되도록 바꿔줘.
```

### 15. [낮음] 로그인 토큰을 localStorage에 저장

**왜 위험한가:** XSS가 하나라도 생기면 localStorage의 토큰은 바로 털립니다. HttpOnly 쿠키가 더 안전합니다.

**고치는 방법:** 가능하면 HttpOnly, Secure, SameSite 쿠키로 세션을 관리하세요.

**위치:**

- `app/admin/page.tsx:5` — `localStorage.setItem('auth_token', 'x');`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
로그인 토큰을 localStorage에 저장하고 있습니다. 가능한 범위에서 HttpOnly·Secure·SameSite 쿠키 기반 세션으로 바꾸는 방법을 제안하고 적용해줘.
```

### 16. [낮음] CORS를 모든 사이트에 열어 둠

**왜 위험한가:** 아무 사이트에서나 내 API를 호출할 수 있습니다. 로그인 쿠키와 함께 쓰이면 다른 사이트가 사용자 대신 요청을 보낼 수 있습니다.

**고치는 방법:** 허용할 내 도메인만 목록으로 지정하세요.

**위치:**

- `app/api/orders/route.ts:5` (쿠키를 쓰지 않고 Authorization 헤더로 인증하는 API라면 위험이 낮음(Supabase Edge Function 기본 예제 코드). 쿠키 인증을 쓰면 내 도메인만 허용하도록 바꾸기) — `return new Response(JSON.stringify(rows), { headers: { 'Access-Control-Allow-Origin': '*' } });`

**AI 코딩 도구에 붙여넣을 수정 요청:**

```
CORS 설정이 모든 출처(*)를 허용합니다. 내 서비스 도메인만 허용하도록 환경변수 ALLOWED_ORIGINS 목록 기반으로 바꿔줘.
```

## 한 번에 붙여넣는 전체 수정 요청

```
아래는 출시 전 보안 점검에서 나온 문제 목록이야. 심각도 순서대로 하나씩 고쳐줘. 각 항목을 고친 뒤 무엇을 바꿨는지 짧게 알려주고, 동작이 바뀌는 수정이나 판단이 필요한 부분은 고치기 전에 나에게 물어봐줘.

1. [치명] Firebase 보안 규칙이 누구에게나 읽기·쓰기를 허용
   위치: firestore.rules:5
   요청: Firebase 보안 규칙(firestore.rules / storage.rules / database.rules.json)이 모두에게 열려 있습니다. 로그인한 사용자가 자기 문서만 읽고 쓸 수 있도록(request.auth.uid == resource.data.ownerId 등, 실제 필드명에 맞게) 규칙을 다시 작성해줘. 공개로 둘 컬렉션이 있으면 나에게 먼저 물어봐줘.

2. [치명] AWS 액세스 키가 코드에 노출됨
   위치: scripts/seed.js:2
   요청: 이 프로젝트 코드에 AWS 액세스 키가 직접 적혀 있습니다. 다음을 해주세요: (1) 코드에 적힌 값을 모두 지우고 서버 쪽 환경변수에서 읽도록 바꿔줘. (2) 이 값이 브라우저(클라이언트) 번들에 포함되지 않도록, 이 키를 쓰는 호출은 서버 API 라우트나 서버 함수로 옮겨줘. (3) .env 파일이 .gitignore에 들어 있는지 확인하고 없으면 추가해줘. (4) .env.example에는 값 없이 변수 이름만 남겨줘. 키 폐기와 재발급은 내가 직접 할게.

3. [치명] OpenAI API 키가 코드에 노출됨
   위치: .env.local:2, lib/openai.ts:2
   요청: 이 프로젝트 코드에 OpenAI API 키가 직접 적혀 있습니다. 다음을 해주세요: (1) 코드에 적힌 값을 모두 지우고 서버 쪽 환경변수에서 읽도록 바꿔줘. (2) 이 값이 브라우저(클라이언트) 번들에 포함되지 않도록, 이 키를 쓰는 호출은 서버 API 라우트나 서버 함수로 옮겨줘. (3) .env 파일이 .gitignore에 들어 있는지 확인하고 없으면 추가해줘. (4) .env.example에는 값 없이 변수 이름만 남겨줘. 키 폐기와 재발급은 내가 직접 할게.

4. [치명] Supabase service_role 키가 코드에 노출됨
   위치: scripts/seed.js:1
   요청: Supabase service_role 키가 코드에 들어 있습니다. (1) 코드에서 값을 지우고 서버 전용 환경변수 SUPABASE_SERVICE_ROLE_KEY에서 읽게 해줘. (2) 브라우저에서 실행되는 코드(컴포넌트, 'use client' 파일, NEXT_PUBLIC_/VITE_ 변수)에서는 anon 키만 쓰도록 바꿔줘. (3) service_role이 꼭 필요한 작업은 서버 API 라우트로 옮기고, 그 라우트에 로그인 사용자 확인을 넣어줘.

5. [치명] 브라우저 코드에서 Supabase service_role 키를 사용
   위치: app/admin/page.tsx:3
   요청: Supabase service_role 키가 코드에 들어 있습니다. (1) 코드에서 값을 지우고 서버 전용 환경변수 SUPABASE_SERVICE_ROLE_KEY에서 읽게 해줘. (2) 브라우저에서 실행되는 코드(컴포넌트, 'use client' 파일, NEXT_PUBLIC_/VITE_ 변수)에서는 anon 키만 쓰도록 바꿔줘. (3) service_role이 꼭 필요한 작업은 서버 API 라우트로 옮기고, 그 라우트에 로그인 사용자 확인을 넣어줘.

6. [높음] 로그인 확인 없이 데이터를 바꾸는 서버 API
   위치: app/api/profile/route.ts:3
   요청: 이 서버 API 핸들러는 로그인 확인 없이 데이터를 바꾸고 있어. 핸들러 맨 앞에서 로그인 사용자를 확인하고 없으면 401을 돌려주게 해줘. 수정·삭제하는 데이터가 그 사용자 소유인지도 검사해줘. 외부 서비스 웹훅이면 로그인 대신 서명 검증을 넣어줘. service_role 키를 쓰고 있다면 꼭 필요한지 검토하고, 가능하면 사용자 세션 기반 클라이언트로 바꿔줘.

7. [높음] SQL을 문자열 이어붙이기로 만듦 (SQL 인젝션 위험)
   위치: app/api/orders/route.ts:4
   요청: SQL 문을 문자열 이어붙이기나 템플릿 문자열로 만드는 코드가 있습니다. 모두 파라미터 바인딩 방식(예: db.query('... WHERE id = $1', [id]))이나 ORM 조건 메서드로 바꿔줘. 동작은 그대로 유지해줘.

8. [높음] .env 파일이 저장소(또는 배포 파일)에 포함됨
   위치: .env.local
   요청: .env 파일이 저장소에 포함되어 있습니다. (1) .gitignore에 .env, .env.local, .env.*.local을 추가해줘. (2) git rm --cached로 추적에서 빼줘(파일 자체는 로컬에 남겨). (3) 값 없이 변수 이름만 있는 .env.example을 만들어줘. 키 재발급은 내가 직접 할게.

9. [높음] 브라우저에 공개되는 환경변수에 비밀 값이 들어감
   위치: .env.local:2, app/admin/page.tsx:3
   요청: 공개 접두사(NEXT_PUBLIC_, VITE_ 등)가 붙은 환경변수에 비밀 키가 들어 있습니다. 이 변수를 접두사 없는 서버 전용 변수로 바꾸고, 이 키를 쓰는 외부 API 호출을 서버 API 라우트로 옮겨줘. 브라우저 코드는 그 서버 API만 호출하게 해줘.

10. [높음] Supabase 정책이 모든 사용자에게 허용(using (true))
   위치: supabase/migrations/0001_init.sql:4, supabase/migrations/0001_init.sql:5
   요청: Supabase 정책 중 using (true) 또는 with check (true)인 것이 있습니다. 공개 조회가 의도된 select 정책이 아니라면 auth.uid() = user_id 형태로 본인 데이터만 허용하도록 고쳐줘. 각 정책의 의도가 불분명하면 목록으로 보여주고 나에게 물어봐줘.

11. [높음] Supabase 테이블에 RLS(행 수준 보안)가 켜져 있지 않음
   위치: supabase/migrations/0001_init.sql:2
   요청: Supabase 마이그레이션에서 RLS가 켜지지 않은 테이블이 있습니다. 새 마이그레이션 파일을 만들어 해당 테이블마다 (1) alter table ... enable row level security; 를 추가하고 (2) 로그인 사용자가 자기 행만 조회·수정·삭제할 수 있는 정책(auth.uid() = user_id 형태, 컬럼 이름은 실제 스키마에 맞게)을 만들어줘. 공개 조회가 필요한 테이블이 있으면 나에게 먼저 물어봐줘.

12. [보통] 로그인은 확인하지만 남의 데이터도 바꿀 수 있는 서버 API (검토 필요)
   위치: app/api/posts/[id]/route.ts:6
   요청: 이 서버 API는 로그인 확인은 하지만, 요청으로 받은 id로 데이터를 수정·삭제할 때 그 데이터가 로그인 사용자 것인지 확인하지 않아. 수정·삭제 조건에 소유자 조건(user_id 또는 owner_id = 현재 로그인 사용자 id)을 추가해줘. 관리자 권한이 필요한 동작이면 역할(role) 확인을 넣고, 둘 다 아니면 403을 돌려주게 해줘.

13. [보통] HTML을 그대로 화면에 넣음 (XSS 위험)
   위치: app/admin/page.tsx:6
   요청: dangerouslySetInnerHTML 또는 innerHTML에 값을 넣는 코드가 있습니다. 사용자 입력이 들어갈 수 있는 곳이면 DOMPurify로 정화한 뒤 넣거나 텍스트로 렌더링하도록 바꿔줘.

14. [보통] 디버그 모드가 켜져 있음
   위치: server/app.py:3
   요청: 디버그 모드가 코드에 켜져 있습니다. 환경변수(예: DEBUG)로 제어하고 기본값은 꺼짐이 되도록 바꿔줘.

15. [낮음] 로그인 토큰을 localStorage에 저장
   위치: app/admin/page.tsx:5
   요청: 로그인 토큰을 localStorage에 저장하고 있습니다. 가능한 범위에서 HttpOnly·Secure·SameSite 쿠키 기반 세션으로 바꾸는 방법을 제안하고 적용해줘.

16. [낮음] CORS를 모든 사이트에 열어 둠
   위치: app/api/orders/route.ts:5
   요청: CORS 설정이 모든 출처(*)를 허용합니다. 내 서비스 도메인만 허용하도록 환경변수 ALLOWED_ORIGINS 목록 기반으로 바꿔줘.

```

## 사용한 점검 도구

- vibecheck 자체 규칙 35개 (v0.1.0)
