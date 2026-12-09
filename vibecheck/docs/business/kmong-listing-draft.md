# 크몽 상품 등록 초안 (게시 전 사장님 승인 필요)

## 제목
AI로 만든 웹앱, 출시 전에 보안 실수 점검해 드립니다 (Lovable, Cursor, Supabase)

## 한 줄 소개
API 키 노출, Supabase RLS 누락, 열려 있는 DB 규칙을 찾아 한국어 성적표와 AI 수정 요청 문장으로 드립니다.

## 이런 분께
- Lovable, Bolt, v0, Cursor, Claude Code로 만든 서비스를 곧 공개하려는 분
- Supabase나 Firebase를 쓰는데 보안 설정을 직접 확인해 본 적 없는 분
- 개발자가 아니라서 무엇을 고쳐야 할지 모르는 분

## 받으시는 것
1. 100점 만점 점수와 판정(출시 가능 / 수정 후 출시 / 출시 보류)
2. 문제마다 쉬운 설명, 고치는 방법, 위치(파일과 줄)
3. Cursor나 Claude Code에 그대로 붙여넣는 수정 요청 문장
4. (표준 이상) 수정 후 재점검

샘플 리포트: docs/samples/sample-vulnerable-app.html (가짜 앱으로 만든 예시)

## 자주 찾는 문제 예시
- 브라우저에 공개되는 환경변수(NEXT_PUBLIC_, VITE_)에 OpenAI·Gemini 키를 넣은 경우
- Supabase 테이블에 RLS를 켜지 않았거나, 누구나 쓰기 가능한 정책
- service_role 키를 프론트엔드 코드에서 사용
- .env 파일을 GitHub에 올린 경우

## 하지 않는 것
침투 테스트, 보안 인증, 법률 검토는 하지 않습니다. 자세한 범위는 상품 설명의 "점검 범위"를 확인해 주세요.

## 준비물
- GitHub 저장소 읽기 권한 또는 코드 압축 파일
- 비밀 키가 담긴 .env 원본은 보내지 마세요

(가격은 pricing.md 결정 후 기입)
