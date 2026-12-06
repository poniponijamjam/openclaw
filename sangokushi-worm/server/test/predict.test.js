'use strict';
// 클라이언트 예측이 서버 판정과 같은 결과를 내는지 본다.
// 클라이언트처럼: 입력을 보내면서 미리 움직이고, 양자화된 스냅샷(ack 포함)을 받으면 남은 입력을 다시 적용한다.
const test = require('node:test');
const assert = require('node:assert/strict');
const { World } = require('../src/sim');
const { ClientView } = require('../src/view');
const { decodeSnap } = require('../../netcodec');
const Motion = require('../../motion');
const { loadRoster } = require('../src/data');
const roster = loadRoster();
const seeded = s => () => (s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32;

function setup() {
  const world = new World(roster, { rng: seeded(7) });
  world.join('p', '시험');
  assert.equal(world.pick('p', 'caocao').ok, true);
  return { world, view: new ClientView(world, 'p') };
}
const tick = world => { world.consumeInputs(); for (let i = 0; i < 3; i++) world.step(1); };

test('지연이 있어도 재조정한 예측 머리가 서버 머리와 1px 안에서 일치한다', () => {
  const { world, view } = setup();
  const LAG = 3;                     // 입력이 서버에 3틱 늦게 도착하고, 스냅샷도 3틱 늦게 도착한다(왕복 약 300ms)
  const inflight = [], snaps = [], pending = [];
  let seq = 0, worst = 0, checked = 0;
  for (let t = 0; t < 200; t++) {
    const w = world.worms.get(world.players.get('p').wormId);
    if (!w || !w.alive) break;
    const inp = { s: ++seq, a: Math.sin(t / 9) * 2.5, b: t % 50 < 10 };
    inflight.push({ at: t + LAG, inp }); pending.push({ ...inp });
    while (inflight.length && inflight[0].at <= t) { const { inp: i } = inflight.shift(); world.input('p', i.a, i.b, i.s); }
    tick(world);
    snaps.push({ at: t + LAG, bytes: view.build().bytes, ack: world.players.get('p').ack, head: { x: w.segs[0].x, y: w.segs[0].y } });
    while (snaps.length && snaps[0].at <= t) {
      const sn = snaps.shift(), s = decodeSnap(sn.bytes), me = s.w.find(x => x.i === s.me);
      assert.equal(s.ack, sn.ack);
      if (!s.ack) continue;          // 첫 입력이 서버에 닿기 전 틱은 입력 없이 진행되므로 비교에서 뺀다(실제로는 화면 오차 흡수로 처리)
      // 이 스냅샷이 서버에서 만들어진 시점 이후 서버가 처리할 입력 = ack 이후 것들. 실제 서버 머리(지금)와 비교.
      const rest = pending.filter(p => p.s > s.ack && p.s <= world.players.get('p').ack);
      const rate = Motion.turnRate(world.avg(w, 'intel'));
      const st = { x: me.x, y: me.y, a: me.a };
      for (const p of rest) for (let k = 0; k < 3; k++) Motion.advance(st, p.a, p.b && w.troops > Motion.MIN_BOOST_TROOPS, rate);
      const err = Math.hypot(st.x - w.segs[0].x, st.y - w.segs[0].y);
      worst = Math.max(worst, err); checked++;
    }
  }
  assert.ok(checked > 100, `비교 횟수 ${checked}`);
  if (process.env.SHOW) console.log("worst", worst.toFixed(4), "checked", checked);
  assert.ok(worst < 1, `최대 오차 ${worst.toFixed(3)}px`);
});

test('입력이 밀려 쌓이면 서버가 오래된 것부터 버려 지연이 쌓이지 않는다', () => {
  const { world } = setup();
  for (let s = 1; s <= 10; s++) world.input('p', 0.5, false, s);
  const p = world.players.get('p');
  assert.equal(p.inputs.length, 6, '받는 단계에서 6개로 자른다');
  world.consumeInputs();
  assert.equal(p.ack, 9, '넘치면 최근 2개만 남기고 그중 앞의 것을 처리한다');
  world.consumeInputs(); assert.equal(p.ack, 10);
  world.consumeInputs(); assert.equal(p.ack, 10, '줄이 비면 ack와 마지막 입력을 유지한다');
});
