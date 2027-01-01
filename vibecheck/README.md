# vibecheck: 바이브코딩 웹앱 출시 전 보안 점검

AI 코딩 도구(Lovable, Bolt, v0, Cursor, Claude Code 등)로 만든 웹앱을 출시하기 전에, 자주 터지는 보안 실수를 자동으로 찾아 한국어 성적표로 보여 주는 도구입니다. 결과마다 AI 코딩 도구에 그대로 붙여넣을 수 있는 수정 요청 문장을 함께 줍니다.

## 실행

Python 3.10 이상이면 추가 설치 없이 돌아갑니다.

```bash
cd vibecheck
python3 -m vibecheck <점검할 폴더> -o report.html        # HTML 성적표
python3 -m vibecheck <점검할 폴더> -o report.md          # Markdown
python3 -m vibecheck <점검할 폴더> -o report.json        # 기계용
python3 -m vibecheck <점검할 폴더> --deps                # npm audit까지 (네트워크 필요)
python3 -m vibecheck <점검할 폴더> --fail-on high        # CI용: 높음 이상이면 종료 코드 1
python3 -m vibecheck <점검할 폴더> --url https://예시.com  # 배포된 사이트도 밖에서 점검
python3 -m vibecheck --url https://예시.com              # 코드 없이 사이트만 점검
```

gitleaks(MIT 라이선스)가 설치되어 있으면 자동으로 함께 돌려 결과를 합칩니다. 경로를 직접 지정하려면 `VIBECHECK_GITLEAKS=/경로/gitleaks`를 쓰세요. 없으면 건너뛰고 리포트에 "사용하지 않음"으로 남깁니다.

`--url` 점검은 사이트 주인이 동의한 경우에만 쓰세요. 공격 시도 없이 누구나 받을 수 있는 공개 응답만 읽습니다(메인 페이지, 같은 출처 JS 최대 15개, /.env·/.git/config 등 고정 경로 몇 개).

특정 줄을 점검에서 빼려면 그 줄에 `vibecheck:ignore` 주석을 붙이세요.

## 점검 항목 (자체 규칙 35개)

| 분류 | 내용 |
|---|---|
| 비밀 키 노출 | OpenAI, Anthropic, AWS, Stripe, GitHub, Slack, Google API 키, 개인 키, Supabase service_role 키(JWT 내용을 풀어 role로 판별), 비밀번호 직접 기입 |
| 환경변수 | NEXT_PUBLIC_ / VITE_ 등 브라우저 공개 변수에 비밀 키, .env 파일 커밋(내용을 읽어 공개 값만 있으면 낮음으로 구분), .gitignore 누락 |
| Supabase | RLS 꺼진 테이블, `using (true)` 정책(쓰기는 높음, 조회 전용은 낮음, `to service_role`은 제외), 브라우저 코드의 service_role 사용 |
| Firebase | `allow read, write: if true` 규칙, Realtime DB `.read/.write: true` |
| 서버 API | 데이터를 바꾸는 API(Next.js route, pages/api, Supabase Edge Function)에 로그인 확인이 없음. service_role로 쓰면 높음, 인증 미들웨어가 있으면 낮음. 로그인은 확인하지만 요청으로 받은 id로 소유자 조건 없이 수정·삭제하면 "검토 필요"(관리자 DB 연결·service_role일 때만) |
| 배포 사이트(--url) | HTTPS 미사용, 보안 헤더 누락, /.env·/.git 공개(내용 형식까지 확인해 SPA 대체 페이지는 제외), 소스맵 공개, 브라우저로 내려가는 JS 번들 속 비밀 키 |
| 코드 | SQL 문자열 이어붙이기, JWT 서명 검증 끔, eval, dangerouslySetInnerHTML/innerHTML, CORS `*`, 디버그 모드, localStorage 토큰, http:// 호출 |
| 의존성(선택) | npm audit 결과 |

점수는 100점에서 심각도별로 감점합니다(치명 25, 높음 12, 보통 5, 낮음 1). 같은 규칙은 최대 2번까지만 감점합니다. 판정은 치명이 있으면 "출시 보류", 높음이 있으면 "수정 후 출시", 그 외는 "출시 가능"입니다.

## 정확도 검증 (2026-12-09)

- 단위 테스트 40개(배포 사이트 점검은 로컬 테스트 서버로 검증): `PYTHONPATH=.:tests python3 -m unittest discover -s tests`
- 공개 템플릿 3곳(vercel/nextjs-subscription-payments, supabase-community/nextjs-openai-doc-search, mckaywrigley/chatbot-ui): 높음·치명 0건, 모두 A등급
- GitHub에 공개된 Lovable+Supabase 앱 6곳: 1차 실행에서 나온 오탐을 원인별로 고쳐 회귀 테스트로 고정했습니다. 오탐 원인은 Supabase 로컬 기본 키, publishable/anon 키, `env()` 참조, shadcn chart.tsx, 화면 문구 속 "Delete", 테스트·문서 파일, 반복문으로 켜는 RLS, `to service_role` 정책, 관리용 스크립트였습니다.
- 수정 후 남은 높음·치명 항목을 하나씩 확인했습니다. 실제 위험으로 판단한 항목은 마이그레이션에 노출된 Slack 웹훅, 브라우저 공개 변수의 Gemini 키, 로그인 사용자 누구나 쓰기 가능한 정책입니다. 오탐으로 남은 것은 1건(스캐너 테스트용 가짜 Stripe 키 문자열)입니다.
- 2026-12-24 재검증(공개 앱 13개, 템플릿 3개): 수정 전 높음 42건 중 24건이 오탐이었습니다(지운 정책을 계속 보고, 자체 인증 헬퍼 미인식). 고친 뒤 남은 높음 7건 중 6건은 실제 위험으로 판단했습니다. 자세한 내용: `docs/accuracy-2026-12-24.md`
- 표본이 아직 적어(누적 앱 19곳, 템플릿 3곳) 정확도를 일반화할 수준은 아닙니다. 고객 점검 때마다 사람(또는 Claude)이 결과를 검토한 뒤 전달하는 것을 전제로 합니다.

## 한계

자동 규칙 점검이며 침투 테스트, 보안 인증, 법률 검토가 아닙니다. 서버 API 인증 누락은 파일 단위 휴리스틱으로만 찾습니다(로그인 확인 코드가 파일 안에 있는지). 소유권 확인 누락은 12/27 초안으로, 요청에서 받은 식별자(id, slug, uuid, xxxId 등)로 소유자 조건 없이 수정·삭제하는 단순한 경우만 찾습니다(사용자 세션 기반 Supabase 클라이언트는 RLS에 맡긴다고 보고 제외). 12/30에 후보 라우트 32개를 직접 읽어 정답표를 만든 결과 실제 문제 3건 중 고치기 전 2건, 고친 뒤 3건을 찾았습니다(후보를 같은 패턴으로 골랐기 때문에 전체 미탐률로 볼 수는 없습니다). 배포 사이트 점검은 Vite·Next.js 실제 production 빌드를 로컬 서버로 띄워 검증했지만(2027-01-01), 인터넷에 배포된 실제 사이트에서는 아직 검증하지 않았습니다.

## 구조

```
vibecheck/
  vibecheck/rules.py     규칙과 한국어 설명·수정 요청 문장
  vibecheck/scanner.py   파일 수집, 규칙 적용, Supabase·Firebase·.env 분석, 점수
  vibecheck/external.py  gitleaks, npm audit 연동
  vibecheck/report.py    HTML / Markdown / JSON 리포트
  tests/                 단위 테스트, 가짜 앱 생성기(가짜 키는 실행 시 조립)
  scripts/make_samples.py  docs/samples/ 샘플 리포트 생성
  docs/business/         가격안, 판매 페이지 초안, 이용 조건 초안, 운영 절차
```
