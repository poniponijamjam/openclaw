// 크몽 이미지 초안을 PNG로 렌더링: node render.js
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  for (const [name, w, full] of [['main', 652, false], ['detail', 860, true]]) {
    const p = await b.newPage({ viewport: { width: w, height: full ? 1000 : 488 }, deviceScaleFactor: 2 });
    await p.goto('file://' + path.join(__dirname, name + '.html'));
    await p.waitForLoadState('networkidle');
    await p.evaluate(() => document.fonts.ready);
    await p.screenshot({ path: path.join(__dirname, name + '.png'), fullPage: full });
    await p.close();
  }
  await b.close();
})();
