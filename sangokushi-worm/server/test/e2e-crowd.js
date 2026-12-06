// 수동 측정: 실제 서버 + 브라우저. 방의 지렁이를 N마리(기본 100)로 유지하고, 브라우저가 실제로 받은 WebSocket 바이트·메시지 수,
// 화면 FPS, 서버 틱 처리시간을 잰다. 사용법: node test/e2e-crowd.js [지렁이 수] [측정 초]
const { chromium } = require('playwright');
const { matchMaker } = require('colyseus');
const { createServer } = require('../src/index');
const N = Number(process.argv[2] || 100), SEC = Number(process.argv[3] || 15);
(async () => {
  const PORT = 26400 + Math.floor(Math.random() * 100), server = createServer();
  await server.listen(PORT);
  const b = await chromium.launch(), errs = [];
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  p.on('pageerror', e => errs.push(e.message));
  let bytes = 0, frames = 0;
  p.on('websocket', ws => ws.on('framereceived', f => { bytes += typeof f.payload === 'string' ? Buffer.byteLength(f.payload) : f.payload.length; frames++; }));
  await p.goto(`http://localhost:${PORT}/multi.html`);
  await p.fill('#nick', '측정'); await p.click('#joinForm button');
  await p.waitForSelector('#pick:not([hidden]) .lords button');
  const [r] = await matchMaker.query({ name: 'world' }), room = matchMaker.getLocalRoomById(r.roomId), world = room.world;
  // 틱마다 부족한 지렁이를 채우고, 틱 처리시간(시뮬 + 전원 스냅샷 전송)을 기록한다
  const orig = room.tick.bind(room), tickMs = [];
  const alive = () => [...world.worms.values()].filter(w => w.alive).length;
  room.tick = () => { while (alive() < N) world.spawnRemnant(); const t0 = performance.now(); orig(); tickMs.push(performance.now() - t0); };
  await p.click('.lords button[data-id=caocao]');
  await p.waitForSelector('#pick', { state: 'hidden' });
  await p.waitForTimeout(3000);
  const repick = setInterval(() => p.evaluate(() => { const b = document.querySelector('#pick:not([hidden]) .lords button:not([disabled])'); if (b) b.click(); }).catch(() => {}), 500);
  await p.evaluate(() => { window.__fps = 0; (function f() { window.__fps++; requestAnimationFrame(f); })(); });
  const b0 = bytes, f0 = frames, k0 = tickMs.length, fps0 = await p.evaluate(() => __fps);
  // 마우스를 원을 그리며 움직인다
  for (let s = 0; s < SEC * 4; s++) { const a = s / 6; await p.mouse.move(640 + Math.cos(a) * 300, 400 + Math.sin(a) * 250); await p.waitForTimeout(250); }
  const fps = (await p.evaluate(() => __fps) - fps0) / SEC;
  clearInterval(repick);
  const ticks = tickMs.slice(k0).sort((a, b) => a - b);
  console.log(`지렁이 ${N}마리 유지(실제 ${alive()}), 측정 ${SEC}초, 브라우저 1개`);
  console.log(`브라우저 실제 수신: ${((bytes - b0) / SEC / 1024).toFixed(2)} KB/s, ${((frames - f0) / SEC).toFixed(1)} 메시지/s (WebSocket 프레임 내용 기준, TCP/IP 헤더 제외)`);
  console.log(`화면: ${fps.toFixed(1)} FPS (헤드리스 Chromium)`);
  console.log(`서버 틱(시뮬+전송): 중앙 ${ticks[ticks.length >> 1].toFixed(1)}, 99% ${ticks[Math.floor(ticks.length * 0.99)].toFixed(1)}, 최대 ${ticks[ticks.length - 1].toFixed(1)} ms, ${ticks.length}틱`);
  console.log('HUD:', (await p.locator('#top').innerText()).replace(/\n/g, ' | '));
  await p.screenshot({ path: process.argv[4] || '/dev/null' }).catch(() => {});
  console.log('errors', errs);
  await b.close(); await server.gracefullyShutdown(false); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
