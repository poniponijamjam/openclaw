'use strict';
// 실행: npm start  → http://localhost:2567/multi.html
const path = require('path');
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

if (require.main === module) {
  const port = Number(process.env.PORT || 2567);
  createServer().listen(port).then(() => console.log(`삼국 지렁이 서버: http://localhost:${port}/multi.html`));
}

module.exports = { createServer };
