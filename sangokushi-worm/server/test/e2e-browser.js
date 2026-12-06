// 수동 확인용: 서버를 이 프로세스에서 띄우고 브라우저 두 개로 접속해 스크린샷을 찍는다.
// 사용법: node test/e2e-browser.js <스크린샷 폴더>
const { chromium } = require('playwright');
const { createServer } = require('../src/index');
const out = process.argv[2] || '.';
(async () => {
  const PORT = 26100, server = createServer(); await server.listen(PORT);
  const b = await chromium.launch(); const errs = [];
  const page = async (nick, pick) => { console.log('open', nick);
    const p = await b.newPage({ viewport: { width: 1280, height: 800 } });
    p.on('pageerror', e => errs.push(`${nick}: ${e.message}`));
    let bytes = 0, frames = 0;
    p.on('websocket', ws => ws.on('framereceived', f => { bytes += (f.payload.length || 0); frames++; }));
    await p.goto(`http://localhost:${PORT}/multi.html`);
    await p.fill('#nick', nick); await p.click('#joinForm button');
    await p.waitForSelector('#pick:not([hidden]) .lords button');
    await p.click(`.lords button[data-id=${pick}]`);
    await p.waitForSelector('#pick', { state: 'hidden', timeout: 10000 }).catch(async e => { console.log('pick err:', await p.locator('#pickErr').innerText(), errs); throw e; });
    return { p, stat: () => ({ bytes, frames }) };
  };
  const A = await page('관전자갑', 'caocao'), B = await page('을', 'zhaoyun');
  await A.p.mouse.move(900, 300); await B.p.mouse.move(400, 600);
  const s0 = A.stat(); await A.p.waitForTimeout(6000); const s1 = A.stat();
  console.log('A HUD:', (await A.p.locator('#top').innerText()).replace(/\n/g, ' | '));
  console.log('B HUD:', (await B.p.locator('#top').innerText()).replace(/\n/g, ' | '));
  console.log('board:', (await A.p.locator('#board').innerText()).replace(/\n/g, ' / '));
  console.log(`A 수신: ${((s1.bytes - s0.bytes) / 6 / 1024).toFixed(1)} KB/s, ${((s1.frames - s0.frames) / 6).toFixed(0)} msg/s`);
  await A.p.screenshot({ path: `${out}/multiA.png` }); await B.p.screenshot({ path: `${out}/multiB.png` });
  console.log('errors', errs);
  await b.close(); await server.gracefullyShutdown(false);
})();
