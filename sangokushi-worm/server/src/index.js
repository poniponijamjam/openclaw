'use strict';
// 실행: npm start  → http://localhost:2567/multi.html
// 같은 네트워크(와이파이·공유기)의 다른 기기는 시작할 때 출력되는 http://<이 컴퓨터 IP>:2567/multi.html 로 접속한다.
const path = require('path');
const os = require('os');
const express = require('express');
const { Server, WebSocketTransport } = require('colyseus');
const { WorldRoom } = require('./WorldRoom');

const ROOT = path.join(__dirname, '..', '..');            // sangokushi-worm/
const SDK = path.join(__dirname, '..', 'node_modules', '@colyseus', 'sdk', 'dist');

function createServer() {
  const server = new Server({
    transport: new WebSocketTransport(),
    greet: false,
    express: app => {
      app.use('/vendor', express.static(SDK));
      app.use(express.static(ROOT, { index: 'multi.html' }));
    },
  });
  server.define('world', WorldRoom);
  return server;
}

// 이 컴퓨터의 사설망 IPv4 주소들 (같은 네트워크의 다른 기기가 접속할 주소)
function lanAddresses() {
  const out = [];
  for (const [name, list] of Object.entries(os.networkInterfaces())) {
    for (const a of list || []) if ((a.family === 'IPv4' || a.family === 4) && !a.internal) out.push({ name, address: a.address });
  }
  return out;
}

if (require.main === module) {
  const port = Number(process.env.PORT || 2567);
  const host = process.env.HOST || '0.0.0.0';     // 0.0.0.0 = 모든 네트워크 카드에서 접속을 받는다. 이 컴퓨터만 쓰려면 HOST=127.0.0.1
  createServer().listen(port, host).then(() => {
    console.log('삼국 지렁이 서버가 켜졌습니다.');
    console.log(`  이 컴퓨터:        http://localhost:${port}/multi.html`);
    if (host === '0.0.0.0') {
      const lan = lanAddresses();
      for (const a of lan) console.log(`  같은 네트워크(${a.name}): http://${a.address}:${port}/multi.html`);
      if (!lan.length) console.log('  네트워크 주소를 찾지 못했습니다. 와이파이·유선 연결을 확인하세요.');
      console.log('  다른 기기에서 안 열리면 이 컴퓨터 방화벽에서 Node.js(포트 ' + port + ') 접속을 허용하세요.');
    }
  });
}

module.exports = { createServer, lanAddresses };
