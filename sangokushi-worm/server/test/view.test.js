'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { World } = require('../src/sim');
const { loadRoster } = require('../src/data');
const { ClientView, RESYNC } = require('../src/view');
const { encodeSnap, decodeSnap } = require('../../netcodec');

const roster = loadRoster();
const seeded = (seed = 1) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const setup = () => {
  const world = new World(roster, { rng: seeded(3) });
  world.join('a', '갑'); world.pick('a', 'menghuo');
  return { world, view: new ClientView(world, 'a') };
};

test('인코딩 후 디코딩하면 같은 값이 나온다 (좌표는 0.25px, 각도는 0.0001rad 단위)', () => {
  const s = { t: 12.5, me: 7, c: [100, -200], fa: [5, 10, -20, 2.5, 70000, 3000, 3000, 1], fd: [3, 4],
    w: [{ i: 7, x: 123.26, y: -45.5, a: 1.2345, n: 88, p: 410, r: 8.75, pr: true, body: [1, 2, -3, -4] },
        { i: 9, x: -3000, y: 2999.75, a: -3.1, n: 240, p: 3000, r: 25, pr: false }] };
  const d = decodeSnap(encodeSnap(s));
  assert.equal(d.t, 12.5); assert.equal(d.me, 7); assert.deepEqual(d.c, [100, -200]);
  assert.equal(d.w[0].x, 123.25); assert.equal(d.w[0].y, -45.5); assert.ok(Math.abs(d.w[0].a - 1.2345) < 1e-4);
  assert.equal(d.w[0].pr, true); assert.deepEqual(d.w[0].body, [1, 2, -3, -4]);
  assert.equal(d.w[1].body, undefined); assert.equal(d.w[1].n, 240); assert.equal(d.w[1].r, 25);
  assert.deepEqual(d.fa, [5, 10, -20, 2.5, 70000, 3000, 3000, 1]); assert.deepEqual(d.fd, [3, 4]);
});

test('디코더는 더 큰 버퍼의 일부(subarray)도 읽는다', () => {
  const b = encodeSnap({ t: 1, me: 1, c: [0, 0], w: [], fa: [], fd: [] });
  const big = new Uint8Array(b.length + 5); big.set(b, 5);
  assert.equal(decodeSnap(big.subarray(5)).me, 1);
});

test('몸통은 처음 보일 때만 보내고, 다음 틱부터는 머리만 보낸다', () => {
  const { world, view } = setup();
  const first = view.build().snap;
  assert.ok(first.w.length > 0 && first.w.every(w => w.body));
  world.step(1);
  const second = view.build().snap;
  const withBody = second.w.filter(w => w.body);
  assert.ok(withBody.length <= Math.ceil(second.w.length / RESYNC) + 1, '재동기화 대상만 몸통을 보낸다');
});

test('모든 지렁이는 2초 안에 한 번씩 몸통 전체를 다시 보낸다', () => {
  const { world, view } = setup();
  view.build();
  const got = new Set();
  for (let k = 0; k < RESYNC; k++) { world.step(1); for (const w of view.build().snap.w) if (w.body) got.add(w.i); }
  const visible = view.build().snap.w.map(w => w.i);
  for (const id of visible) assert.ok(got.has(id), `지렁이 ${id}`);
});

test('군량은 새로 보인 것만 추가하고, 사라진 것은 삭제로 알린다', () => {
  const { world, view } = setup();
  const a = view.build().snap;
  assert.ok(a.fa.length > 0);
  const b = view.build().snap;
  assert.equal(b.fa.length, 0, '변화가 없으면 다시 보내지 않는다');
  const gone = world.foods.find(f => view.foods.has(f.id));
  world.foods = world.foods.filter(f => f !== gone);
  const c = view.build().snap;
  assert.deepEqual(c.fd, [gone.id]);
});

test('토큰과 내 정보는 바뀔 때만 스냅샷 부가 칸에 싣는다', () => {
  const { view } = setup();
  const types1 = view.build().extras.map(e => e[0]);
  assert.ok(types1.includes('tok') && types1.includes('me'));
  const types2 = view.build().extras.map(e => e[0]);
  assert.ok(!types2.includes('tok'));
});

test('바이너리 스냅샷은 몸통 동기화가 없는 틱에 1KB 미만', () => {
  const { world, view } = setup();
  view.build();
  const sizes = [];
  for (let k = 0; k < 200; k++) { for (let j = 0; j < 3; j++) world.step(1); sizes.push(view.build().bytes.length); }
  const avg = sizes.reduce((a, b) => a + b, 0) / sizes.length;
  assert.ok(avg < 1024, `평균 ${avg.toFixed(0)}바이트`);
});

test('부가 칸(이벤트 목록)이 한글 포함 그대로 왕복하고, 없으면 4바이트만 쓴다', () => {
  const { encodeSnap, decodeSnap } = require('../../netcodec');
  const base = { t: 1, ack: 3, me: 0, c: [0, 0], w: [], fa: [], fd: [] };
  const x = [['log', { text: '조조이(가) 원소을(를) 격파!' }], ['info', { phase: 'running', owners: [1, 0, 2] }]];
  assert.deepEqual(decodeSnap(encodeSnap({ ...base, x })).x, x);
  assert.equal(encodeSnap({ ...base, x: [] }).length, encodeSnap(base).length);
  assert.deepEqual(decodeSnap(encodeSnap(base)).x, []);
});

test('미니맵 좌표는 바이너리 칸으로 오가고 오차는 단위의 절반(16px) 이하', () => {
  const { encodeSnap, decodeSnap, MINI_Q } = require('../../netcodec');
  const base = { t: 1, ack: 0, me: 0, c: [0, 0], w: [], fa: [], fd: [] };
  const m = [1, 3399.7, -3400, 7, -15.9, 16.1, 65535, 0, 0];
  const got = decodeSnap(encodeSnap({ ...base, m })).m;
  assert.equal(got.length, m.length);
  for (let k = 0; k < m.length; k += 3) {
    assert.equal(got[k], m[k]);
    assert.ok(Math.abs(got[k + 1] - m[k + 1]) <= MINI_Q / 2 && Math.abs(got[k + 2] - m[k + 2]) <= MINI_Q / 2);
  }
  assert.equal(decodeSnap(encodeSnap(base)).m, undefined, '없으면 생략');
  assert.equal(encodeSnap({ ...base, m }).length - encodeSnap(base).length, 2 + 3 * 4, '지렁이당 4바이트');
});

test('판 정보 JSON에는 더 이상 미니맵 좌표가 없고, 미니맵은 0.5초마다 바이너리 칸에 실린다', () => {
  const { world, view } = setup();
  assert.equal(world.roundInfo().mini, undefined);
  const mini = world.miniMap();
  assert.equal(mini.length, [...world.worms.values()].filter(w => w.alive).length * 3);
  const { decodeSnap } = require('../../netcodec');
  assert.equal(decodeSnap(view.build([], mini).bytes).m.length, mini.length);
});

test('세력 정보는 번호만 보내고, 클라이언트가 명단으로 복원하면 원래 정보와 같다', () => {
  const { compactMeta, expandMeta } = require('../../netcodec');
  const { world } = setup();
  world.join('q', '독립');
  const tok = world.tokens[0];
  assert.ok(tok, '재야 장수 토큰이 있어야 시험할 수 있다');
  assert.equal(world.pick('q', tok.g.id).ok, true);           // 재야 장수 독립(역할이 군주로 바뀜)
  world.spawnRemnant();                                         // 황건 잔당
  const kinds = new Set();
  for (const w of world.worms.values()) {
    const full = world.meta(w), c = compactMeta(full, world.byId), back = expandMeta(JSON.parse(JSON.stringify(c)), world.byId);
    kinds.add(c.r != null ? 'remnant' : c.f ? 'indep' : 'lord');
    assert.equal(back.id, full.id);
    assert.equal(back.fac, full.fac);
    assert.equal(back.facName, full.facName);
    assert.equal(back.player, full.player);
    for (const k of ['id', 'name_ko', 'name_zh', 'faction', 'role', 'intel']) assert.equal(back.lord[k], full.lord[k], `${full.lord.id}.${k}`);
    assert.ok(!c.lord, '명단에 있는 장수는 객체를 통째로 보내지 않는다');
    assert.ok(JSON.stringify(c).length < 70, `${JSON.stringify(c)}`);
  }
  assert.deepEqual([...kinds].sort(), ['indep', 'lord', 'remnant']);
});
