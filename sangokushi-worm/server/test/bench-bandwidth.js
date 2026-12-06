// 전송량 비교: 이전 방식(시야 안 몸통 전체 + 군량 전체를 매 틱 msgpack) vs 현재 방식(머리만 + 변경분 + 바이너리)
// 사용법: node test/bench-bandwidth.js
const { pack } = require('msgpackr');
const { World } = require('../src/sim');
const { loadRoster } = require('../src/data');
const { ClientView, VIEW } = require('../src/view');

function oldSnap(world, sid) {
  const p = world.players.get(sid), me = p && world.worms.get(p.wormId);
  const c = me ? me.segs[0] : { x: 0, y: 0 };
  const inView = (x, y, m = 0) => Math.abs(x - c.x) < VIEW.w + m && Math.abs(y - c.y) < VIEW.h + m;
  const w = [];
  for (const o of world.worms.values()) {
    if (!o.alive || !o.segs.some((s, i) => i % 8 === 0 && inView(s.x, s.y, 60))) continue;
    const b = []; for (let i = 0; i < o.segs.length; i += 3) b.push(Math.round(o.segs[i].x), Math.round(o.segs[i].y));
    w.push({ i: o.id, a: +o.ang.toFixed(2), p: Math.round(world.power(o)), r: +world.rad(o).toFixed(1), b, pr: 0, o: o.officers.length });
  }
  const f = []; for (const x of world.foods) if (inView(x.x, x.y)) f.push(Math.round(x.x), Math.round(x.y), Math.round(x.v * 10) / 10);
  return { t: +world.time.toFixed(2), me: me ? me.id : 0, c: [Math.round(c.x), Math.round(c.y)], w, f, k: [], troops: 0, officers: [] };
}

const BASE = { ...VIEW };
for (const [label, lord, minWorms, full] of [['한산한 시야 (맹획, 남중)', 'menghuo', 12, false], ['중원 시야 (하진, 봇 30마리)', 'hejin', 30, false], ['최악: 지도 전체가 시야 (봇 30마리)', 'hejin', 30, true]]) {
  Object.assign(VIEW, full ? { w: 7000, h: 7000 } : BASE);
  const world = new World(loadRoster(), { cfg: { minWorms } });
  world.join('a', 'bench'); world.pick('a', lord);
  for (let i = 0; i < 60 * 40; i++) world.step(1);            // 40초 진행해서 지렁이를 키운다
  const view = new ClientView(world, 'a');
  let oldB = 0, newB = 0, worms = 0, ticks = 0;
  for (let t = 0; t < 20 * 30; t++) {                          // 30초 = 600틱 측정
    for (let k = 0; k < 3; k++) world.step(1);
    if (!world.worms.get(world.players.get('a').wormId)) world.pick('a', world.available().frees[0] || world.available().lords[0]);
    oldB += pack(oldSnap(world, 'a')).length;
    const { bytes, extras, snap } = view.build();
    newB += bytes.length + extras.reduce((a, [, p]) => a + pack(p).length, 0);
    worms += snap.w.length; ticks++;
  }
  const kb = b => (b / ticks * 20 / 1024).toFixed(1);
  console.log(`${label}: 시야 안 지렁이 평균 ${(worms / ticks).toFixed(1)}마리 | 이전 ${kb(oldB)} KB/s → 현재 ${kb(newB)} KB/s (${(100 - newB / oldB * 100).toFixed(0)}% 감소)`);
}
