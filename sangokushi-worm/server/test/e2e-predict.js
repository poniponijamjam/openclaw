// 수동 확인용: 왕복 지연을 흉내 내고 방향을 바꿨을 때 내 지렁이가 화면에서 반응하기까지 걸리는 시간을 잰다.
// 사용법: node test/e2e-predict.js <왕복 ms> [스크린샷 폴더]
const { chromium } = require('playwright');
const { createServer } = require('../src/index');
const RTT = Number(process.argv[2] || 150), out = process.argv[3];
(async () => {
  const PORT = 26200 + Math.floor(Math.random() * 100), server = createServer();
  await server.listen(PORT);
  if (RTT) server.simulateLatency(RTT);
  const b = await chromium.launch(), errs = [];
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
  p.on('pageerror', e => errs.push(e.message));
  await p.goto(`http://localhost:${PORT}/multi.html`);
  await p.fill('#nick', '시험'); await p.click('#joinForm button');
  await p.waitForSelector('#pick:not([hidden]) .lords button', { timeout: 15000 });
  await p.click('.lords button[data-id=caocao]');
  await p.waitForSelector('#pick', { state: 'hidden', timeout: 15000 });
  await p.mouse.move(1100, 400); await p.waitForTimeout(2500);
  const res = [];
  for (let k = 0; k < 6; k++) {
    // 왼쪽/오른쪽으로 번갈아 크게 방향을 튼다. 예측 각도와 서버 각도가 0.05rad 넘게 움직이는 첫 프레임까지의 시간을 잰다.
    const x = k % 2 ? 1100 : 180, y = k % 2 ? 400 : 420;
    const t0 = await p.evaluate(() => ({ p: __predStats.predA, s: __predStats.serverA }));
    await p.mouse.move(x, y);
    const r = await p.evaluate(t0 => new Promise(res => {
      const start = performance.now(), d = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
      let pt = null, st = null;
      (function loop() {
        const now = performance.now() - start;
        if (pt == null && d(__predStats.predA, t0.p) > 0.05) pt = now;
        if (st == null && d(__predStats.serverA, t0.s) > 0.05) st = now;
        if ((pt != null && st != null) || now > 3000) res({ pred: pt, server: st }); else requestAnimationFrame(loop);
      })();
    }), t0);
    res.push(r); await p.waitForTimeout(1200);
  }
  const avg = k => (res.reduce((a, r) => a + (r[k] ?? NaN), 0) / res.length).toFixed(0);
  const s = await p.evaluate(() => __predStats);
  console.log(`왕복 ${RTT}ms: 예측 화면 반응 평균 ${avg('pred')}ms, 서버 확정 반응 평균 ${avg('server')}ms`);
  console.log('개별', JSON.stringify(res.map(r => [Math.round(r.pred), Math.round(r.server)])));
  console.log(`재조정 ${s.snaps}회, 보정 ${s.corrections}회, 평균 보정 ${(s.sum / Math.max(1, s.corrections)).toFixed(2)}px, 최대 ${s.max.toFixed(1)}px, 즉시맞춤 ${s.hard}회, 대기 입력 ${s.pending}개`);
  if (out) await p.screenshot({ path: `${out}/predict-${RTT}.png` });
  console.log('errors', errs);
  await b.close(); await server.gracefullyShutdown(false);
  process.exit(0);
})();
