// 수동 확인용: 출진 → 서버에서 강제로 쓰러뜨림 → 사망 알림(스냅샷 부가 칸)으로 재출진 화면이 뜨고, 다시 출진되는지 본다.
// 사용법: node test/e2e-death.js
const { chromium } = require('playwright');
const { matchMaker } = require('colyseus');
const { createServer } = require('../src/index');
(async () => {
  const PORT = 26300 + Math.floor(Math.random() * 100), server = createServer();
  await server.listen(PORT);
  const b = await chromium.launch(), errs = [];
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  p.on('pageerror', e => errs.push(e.message));
  let frames = 0; p.on('websocket', ws => ws.on('framereceived', () => frames++));
  await p.goto(`http://localhost:${PORT}/multi.html`);
  await p.fill('#nick', '시험'); await p.click('#joinForm button');
  await p.waitForSelector('#pick:not([hidden]) .lords button');
  await p.click('.lords button[data-id=caocao]');
  await p.waitForSelector('#pick', { state: 'hidden' });
  await p.waitForTimeout(1000);
  const [r] = await matchMaker.query({ name: 'world' }), room = matchMaker.getLocalRoomById(r.roomId);
  const world = room.world, pl = [...world.players.values()][0];
  world.kill(world.worms.get(pl.wormId), null);
  await p.waitForSelector('#pick:not([hidden])', { timeout: 5000 });
  console.log('재출진 화면:', await p.locator('#pickTitle').innerText(), '/ 로그:', (await p.locator('#log').innerText()).replace(/\n/g, ' | '));
  const caoOff = await p.locator('.lords button[data-id=caocao]').isDisabled();
  console.log('쓰러진 조조 버튼 비활성:', caoOff);
  await p.click('#frees button >> nth=0');
  await p.waitForSelector('#pick', { state: 'hidden', timeout: 5000 });
  await p.waitForTimeout(500);
  console.log('재출진 HUD:', (await p.locator('#top').innerText()).replace(/\n/g, ' | '));
  const f0 = frames; await p.waitForTimeout(3000);
  console.log(`수신 메시지: 초당 ${((frames - f0) / 3).toFixed(1)}개`);
  console.log('errors', errs);
  await b.close(); await server.gracefullyShutdown(false); process.exit(0);
})().catch(e => { console.error(e); process.exit(1); });
