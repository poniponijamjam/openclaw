// 수동 측정: 지렁이 N마리(기본 100)를 유지하면서 클라이언트별 수신량 내역과 서버 CPU를 잰다.
// 사용법: node test/bench-crowd.js [지렁이 수] [클라이언트 수]
// 봇 채우기 규칙(5초에 한 마리)은 그대로 두고, 측정용으로 매 틱 부족한 만큼 황건 잔당을 직접 투입한다.
const { World } = require('../src/sim');
const { ClientView } = require('../src/view');
const { loadRoster } = require('../src/data');
const { compactMeta } = require('../../netcodec');

const N = Number(process.argv[2] || 100), CLIENTS = Number(process.argv[3] || 40), SEC = 60, TICKS = SEC * 20;
let seed = 7; const rng = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const world = new World(loadRoster(), { rng });
const alive = () => [...world.worms.values()].filter(w => w.alive).length;
const fill = () => { while (alive() < N) world.spawnRemnant(); };

// 클라이언트 0: 조조로 출진한 플레이어(마우스를 천천히 돌린다). 나머지: 지도 곳곳을 보는 관전자.
world.join('p0', '측정'); world.pick('p0', 'caocao');
const views = [new ClientView(world, 'p0')];
for (let k = 1; k < CLIENTS; k++) {
  world.join(`s${k}`, `관전${k}`);
  const a = rng() * Math.PI * 2, d = Math.sqrt(rng()) * 3000;
  world.players.get(`s${k}`).lastDeath = { x: Math.cos(a) * d, y: Math.sin(a) * d };
  views.push(new ClientView(world, `s${k}`));
}
fill();

const B = { total: 0, header: 0, heads: 0, bodies: 0, foods: 0, mini: 0, tail: 0 };
let inView = 0, bodyMsgs = 0, simMs = 0, buildMs = 0, aliveSum = 0, maxTick = 0, allBytes = 0, deaths = 0, seq = 0;
const byType = {}, cntType = {}, tickMs = [];
const perClient = new Array(CLIENTS).fill(0);
let ak = '';
for (let t = 0; t < TICKS; t++) {
  const p0 = world.players.get('p0'), me = world.worms.get(p0.wormId);
  if (!me || !me.alive) { deaths++; const lord = world.available().lords[0]; if (lord) world.pick('p0', lord); }
  world.input('p0', Math.sin(t / 40) * 3, t % 100 < 15, ++seq);
  fill();
  const t0 = process.hrtime.bigint();
  world.consumeInputs(); for (let i = 0; i < 3; i++) world.step(1);
  const t1 = process.hrtime.bigint();
  // WorldRoom.tick과 같은 방식으로 공용 이벤트·판 정보·미니맵을 만든다
  const shared = [];
  for (const e of world.drainEvents()) {
    if (e.type === 'dead' || e.type === 'round_start') continue;
    if (e.type === 'meta') shared.push(['meta', compactMeta(e.worm, world.byId)]);
    else { const { type, ...rest } = e; shared.push([type, rest]); }
  }
  const every = t % 10 === 0;
  if (every) shared.push(['info', world.roundInfo()]);
  const av = world.available(), k = JSON.stringify(av); if (k !== ak) { ak = k; shared.push(['avail', av]); }
  const mini = every ? world.miniMap() : undefined;
  for (let c = 0; c < CLIENTS; c++) {
    const { bytes, snap } = views[c].build(shared, mini);
    perClient[c] += bytes.length; allBytes += bytes.length;
    if (c === 0) {
      B.total += bytes.length; B.header += 1 + 4 + 4 + 2 + 4 + 2;
      for (const w of snap.w) { B.heads += 17; if (w.body) { B.bodies += 2 + w.body.length * 2; bodyMsgs++; } }
      B.foods += 4 + snap.fa.length / 4 * 9 + snap.fd.length * 4;
      B.mini += 1 + (snap.m ? 2 + snap.m.length / 3 * 4 : 0);
      B.tail += 4 + (snap.x.length ? Buffer.byteLength(JSON.stringify(snap.x)) : 0);
      inView += snap.w.length;
      for (const [ty, pl] of snap.x) { byType[ty] = (byType[ty] || 0) + Buffer.byteLength(JSON.stringify([ty, pl])) + 1; cntType[ty] = (cntType[ty] || 0) + 1; }
    }
  }
  const t2 = process.hrtime.bigint();
  const sm = Number(t1 - t0) / 1e6, bm = Number(t2 - t1) / 1e6;
  simMs += sm; buildMs += bm; tickMs.push(sm + bm); maxTick = Math.max(maxTick, sm + bm); aliveSum += alive();
}
const kb = v => (v / SEC / 1024).toFixed(2);
console.log(`지렁이 유지 목표 ${N}, 실제 평균 ${(aliveSum / TICKS).toFixed(1)}마리, 클라이언트 ${CLIENTS}명, 시뮬 ${SEC}초(${TICKS}틱), 플레이어 사망 ${deaths}회`);
console.log(`플레이어 1명 수신 ${kb(B.total)} KB/s, 시야 안 지렁이 평균 ${(inView / TICKS).toFixed(1)}마리`);
console.log(`  내역: 헤더 ${kb(B.header)} / 머리 ${kb(B.heads)} / 몸통 재동기화 ${kb(B.bodies)} (${(bodyMsgs / SEC).toFixed(1)}회/s) / 군량 ${kb(B.foods)} / 미니맵 ${kb(B.mini)} / 부가 JSON ${kb(B.tail)}`);
const sorted = perClient.map(v => v / SEC / 1024).sort((a, b) => a - b);
console.log(`클라이언트별 수신: 최소 ${sorted[0].toFixed(2)}, 중앙 ${sorted[CLIENTS >> 1].toFixed(2)}, 최대 ${sorted[CLIENTS - 1].toFixed(2)} KB/s, 서버 송신 합계 ${(allBytes / SEC / 1024).toFixed(1)} KB/s`);
console.log(`서버 CPU: 시뮬 ${(simMs / TICKS).toFixed(2)} ms/틱, 스냅샷 생성 ${(buildMs / TICKS).toFixed(2)} ms/틱(${CLIENTS}명), 최악 틱 ${maxTick.toFixed(1)} ms (예산 50ms)`);
console.log('  부가 JSON 종류별: ' + Object.entries(byType).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${kb(v)}KB/s(${(cntType[k] / SEC).toFixed(1)}개/s, 개당 ${(v / cntType[k]).toFixed(0)}B)`).join(', '));
tickMs.sort((a, b) => a - b);
console.log(`틱 처리시간 분포: 중앙 ${tickMs[TICKS >> 1].toFixed(1)}, 99% ${tickMs[Math.floor(TICKS * 0.99)].toFixed(1)}, 99.9% ${tickMs[Math.floor(TICKS * 0.999)].toFixed(1)}, 최대 ${tickMs[TICKS - 1].toFixed(1)} ms, 50ms 초과 ${tickMs.filter(v => v > 50).length}틱`);
// 미니맵 JSON(이전 방식) 대비
const m = world.miniMap(), old = []; for (let j = 0; j < m.length; j += 3) old.push([m[j], Math.round(m[j + 1]), Math.round(m[j + 2])]);
console.log(`미니맵 한 번: JSON ${JSON.stringify(old).length + 8}B → 바이너리 ${3 + m.length / 3 * 4}B (${m.length / 3}마리)`);
