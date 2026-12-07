#!/usr/bin/env bash
# 삼국 지렁이 멀티 서버를 이 컴퓨터에서 켠다. 같은 와이파이의 사람은 출력되는 "같은 네트워크" 주소로 들어오면 된다.
# 사용법: ./play.sh            (포트를 바꾸려면 PORT=3000 ./play.sh)
set -e
cd "$(dirname "$0")/server"

if ! command -v node >/dev/null 2>&1; then
  echo "Node.js가 없습니다. https://nodejs.org 에서 22 이상(LTS)을 설치한 뒤 다시 실행하세요."; exit 1
fi
major=$(node -p 'process.versions.node.split(".")[0]')
if [ "$major" -lt 22 ]; then
  echo "Node.js $(node -v) 입니다. 22 이상이 필요합니다. https://nodejs.org 에서 업데이트하세요."; exit 1
fi
if [ ! -d node_modules ] || [ package-lock.json -nt node_modules ]; then
  echo "처음 한 번 필요한 패키지를 설치합니다…"; npm ci --no-audit --no-fund
fi

url="http://localhost:${PORT:-2567}/multi.html"
if command -v open >/dev/null 2>&1; then (sleep 2; open "$url") &          # macOS
elif command -v xdg-open >/dev/null 2>&1; then (sleep 2; xdg-open "$url" >/dev/null 2>&1) & fi
exec npm start --silent
