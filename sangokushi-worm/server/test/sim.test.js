'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const { World, spec, regionOf, regCenter } = require('../src/sim');
const { loadRoster } = require('../src/data');

const roster = loadRoster();
const seeded = (seed = 1) => () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const make = (cfg) => new World(roster, { rng: seeded(7), cfg });
const placeHead = (w, x, y, ang = 0) => { w.ang = w.tgt = ang; w.segs.forEach((s, i) => { s.x = x - Math.cos(ang) * i * 6; s.y = y - Math.sin(ang) * i * 6; }); };
const wormOf = (world, lordId) => [...world.worms.values()].find(w => w.lord.id === lordId);

test('스펙은 가장 높은 능력치 두 개의 평균', () => {
  assert.equal(spec({ leadership: 90, war: 100, intel: 20, politics: 10, charm: 40 }), 95);
});

test('키패드 9분할: 7은 북서, 3은 남동', () => {
  assert.equal(regionOf(regCenter(7).x, regCenter(7).y), 7);
  assert.equal(regionOf(regCenter(3).x, regCenter(3).y), 3);
  assert.equal(regionOf(0, 0), 5);
});

test('판이 시작되면 모든 군주가 봇으로 거점 칸에 출진한다', () => {
  const world = make();
  const lords = roster.filter(g => g.role === 'lord');
  assert.equal(world.worms.size, lords.length);
  for (const w of world.worms.values()) {
    assert.equal(w.owner, null);
    assert.equal(regionOf(w.segs[0].x, w.segs[0].y), w.lord.home, `${w.lord.id} 거점`);
  }
});

test('플레이어가 봇 군주를 고르면 그 군세를 이어받고, 같은 군주는 두 명이 못 고른다', () => {
  const world = make();
  world.join('a', '갑'); world.join('b', '을');
  const before = wormOf(world, 'caocao');
  const r = world.pick('a', 'caocao');
  assert.equal(r.ok, true);
  assert.equal(r.wormId, before.id);
  assert.equal(before.owner, 'a');
  assert.equal(world.pick('b', 'caocao').ok, false);
  assert.ok(!world.available().lords.includes('caocao'));
});

test('재야 장수를 고르면 그 장수의 거점에서 단신으로 독립한다', () => {
  const world = make();
  world.join('a', '갑');
  const r = world.pick('a', 'zhaoyun');
  assert.equal(r.ok, true);
  const w = world.worms.get(r.wormId);
  assert.equal(w.officers.length, 0);
  assert.equal(regionOf(w.segs[0].x, w.segs[0].y), 8);
  assert.ok(!world.tokens.some(t => t.g.id === 'zhaoyun'));
});

test('머리끼리 부딪히면 전력이 높은 쪽이 이긴다', () => {
  const world = make({ protectSec: 0 });
  const big = wormOf(world, 'yuanshao'), small = wormOf(world, 'taoqian');
  assert.ok(world.power(big) > world.power(small));
  placeHead(big, 0, 0, 0);
  placeHead(small, 8, 0, Math.PI);
  world.buildGrid(); world.collide();
  assert.equal(big.alive, true);
  assert.equal(small.alive, false);
});

test('남의 몸통을 들이받으면 들이받은 쪽이 무너진다 (전력이 높아도)', () => {
  const world = make({ protectSec: 0 });
  const big = wormOf(world, 'yuanshao'), small = wormOf(world, 'taoqian');
  placeHead(small, 0, 0, 0);                         // 작은 지렁이 몸통이 x<0 쪽으로 뻗는다
  placeHead(big, -60, 3, Math.PI / 2);               // 큰 지렁이 머리를 그 몸통 위에
  world.buildGrid(); world.collide();
  assert.equal(big.alive, false);
  assert.equal(small.alive, true);
});

test('장수 투항: 확률 안이면 이긴 군주에게 합류, 아니면 재야 토큰이 된다', () => {
  const world = make({ protectSec: 0 });
  const winner = wormOf(world, 'caocao'), loser = wormOf(world, 'yuanshao');
  const names = loser.officers.map(g => g.id);
  assert.ok(names.length > 0);
  world.rng = () => 0;                                   // 항상 투항
  const before = winner.officers.length;
  world.kill(loser, winner);
  assert.equal(winner.officers.length, before + names.length);

  const world2 = make({ protectSec: 0 });
  const w2 = wormOf(world2, 'caocao'), l2 = wormOf(world2, 'yuanshao');
  world2.rng = () => 0.999;                              // 항상 실패
  const tokensBefore = world2.tokens.length;
  world2.kill(l2, w2);
  assert.equal(world2.tokens.length, tokensBefore + names.length);
});

test('투항 확률은 매력에 비례하고 10%~80% 사이', () => {
  const world = make();
  for (const w of world.worms.values()) {
    const c = world.surrenderChance(w);
    assert.ok(c >= 0.1 && c <= 0.8);
  }
  const liubei = wormOf(world, 'liubei'), dong = wormOf(world, 'dongzhuo');
  assert.ok(world.surrenderChance(liubei) > world.surrenderChance(dong));
});

test('쓰러진 플레이어는 재야 장수로 재출진할 수 있고, 쓰러진 군주는 그 판에 다시 못 고른다', () => {
  const world = make({ protectSec: 0 });
  world.join('a', '갑');
  world.pick('a', 'liubei');
  const w = wormOf(world, 'liubei');
  world.kill(w, null);
  const ev = world.drainEvents().find(e => e.type === 'dead');
  assert.equal(ev.sid, 'a');
  assert.equal(world.pick('a', 'liubei').ok, false);
  const free = world.available().frees[0];
  assert.equal(world.pick('a', free).ok, true);
});

test('지역을 오래 장악하면 그 칸의 주인이 된다', () => {
  const world = make({ regionMinScore: 50 });
  const cao = wormOf(world, 'caocao');
  for (const w of world.worms.values()) if (w !== cao) world.kill(w, null);
  for (let i = 0; i < 60 * 30; i++) { placeHead(cao, regCenter(5).x, regCenter(5).y, 0); world.updateRegions(1); }
  assert.equal(world.owners[5], cao.id);
});

test('지역 과반을 정해진 시간 동안 유지하면 천하통일로 판이 끝난다', () => {
  const world = make({ unifyRegions: 1, unifyHoldSec: 1, regionMinScore: 1 });
  const cao = wormOf(world, 'caocao');
  for (const w of world.worms.values()) if (w !== cao) world.kill(w, null);
  for (let i = 0; i < 60 * 5 && world.phase === 'running'; i++) { placeHead(cao, 0, 0, 0); world.updateRegions(1); }
  assert.equal(world.phase, 'ended');
  assert.equal(world.result.reason, 'unify');
  assert.equal(world.result.name, '조조');
});

test('시간이 다 되면 판이 끝나고, 쉬는 시간이 지나면 새 판이 시작된다', () => {
  const world = make({ roundSec: 2, intermissionSec: 1 });
  world.join('a', '갑');
  for (let i = 0; i < 60 * 2.2; i++) world.step(1);
  assert.equal(world.phase, 'ended');
  for (let i = 0; i < 60 * 1.2; i++) world.step(1);
  assert.equal(world.phase, 'running');
  assert.equal(world.round, 2);
  assert.ok(world.players.has('a'), '플레이어는 다음 판에도 남는다');
});

test('살아 있는 지렁이가 적으면 황건 잔당 봇을 채운다', () => {
  const world = make({ minWorms: 20 });
  for (let i = 0; i < 60 * 6; i++) world.step(1);
  assert.ok([...world.worms.values()].some(w => w.lord.id.startsWith('remnant')));
});

test('스냅샷은 시야 안의 지렁이만 담는다', () => {
  const world = make();
  world.join('a', '갑');
  world.pick('a', 'menghuo');
  const snap = world.snapshotFor('a');
  assert.ok(snap.me > 0);
  assert.ok(snap.w.some(w => w.i === snap.me));
  assert.ok(snap.w.length < world.worms.size, '먼 지역의 지렁이는 빠진다');
});

test('1분 동안 돌려도 오류 없이 진행된다', () => {
  const world = make();
  world.join('a', '갑'); world.pick('a', 'sunjian');
  for (let i = 0; i < 60 * 60; i++) { world.input('a', i / 100, i % 300 < 60); world.step(1); }
  assert.equal(world.year, 190);
});
