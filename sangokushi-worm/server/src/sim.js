'use strict';
// 서버 권위형 월드 시뮬레이션. 네트워크와 무관한 순수 로직이라 테스트에서 그대로 돌릴 수 있다.
// 시간 단위: dt 1 = 1/60초 한 프레임.

const R = 3400, SP = 6, CELL = 2000, MAX_SEG = 240, FOOD_N = 900, FPS = 60;
const STATS = ['leadership', 'war', 'intel', 'politics', 'charm'];
const REG = { 7: '서량', 8: '하북', 9: '유주', 4: '익주', 5: '중원', 6: '청서', 1: '남중', 2: '형주', 3: '강동' };

const DEFAULTS = {
  roundSec: 720,        // 한 판 12분
  yearSec: 10,          // 게임 속 1년 = 10초
  intermissionSec: 15,  // 판이 끝난 뒤 결과 화면
  unifyRegions: 5,      // 9칸 중 이만큼 장악하면
  unifyHoldSec: 45,     // 이 시간 동안 유지하면 천하통일
  minWorms: 12,         // 살아 있는 지렁이가 이보다 적으면 황건 잔당 봇 투입
  protectSec: 3,        // 출진 직후 보호 시간
  regionDecayPerSec: 0.01,
  regionMinScore: 3000,  // 전력 300 군세가 한 칸에 10초 남짓 머물러야 넘는 값
};

const spec = g => { const v = STATS.map(k => g[k]).sort((a, b) => b - a); return Math.round((v[0] + v[1]) / 2); };
const regCenter = n => { const c = (n - 1) % 3, r = 2 - Math.floor((n - 1) / 3); return { x: (c - 1) * CELL, y: (r - 1) * CELL }; };
const regionOf = (x, y) => {
  const c = Math.max(0, Math.min(2, Math.floor((x + CELL * 1.5) / CELL)));
  const r = Math.max(0, Math.min(2, Math.floor((y + CELL * 1.5) / CELL)));
  return (2 - r) * 3 + c + 1;
};
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

class World {
  constructor(roster, opts = {}) {
    this.roster = roster;
    this.byId = new Map(roster.map(g => [g.id, g]));
    this.rng = opts.rng || Math.random;
    this.cfg = { ...DEFAULTS, ...(opts.cfg || {}) };
    this.round = 0;
    this.reset();
  }

  rnd(a, b) { return a + this.rng() * (b - a); }

  reset() {
    this.round++;
    this.worms = new Map();
    this.foods = [];
    this.tokens = [];
    this.events = [];          // {type, ...} — 방(room)이 꺼내서 클라이언트에 보낸다
    this.frame = 0;
    this.time = 0;             // 초 (frame / 60, 부동소수 누적 오차를 피하려고 프레임으로 센다)
    this.year = 184;
    this.phase = 'running';
    this.result = null;
    this.endAt = 0;
    this.nextId = 1;
    this.remnant = 0;
    this.eliminated = new Set();
    this.regionScore = Array.from({ length: 10 }, () => new Map());
    this.owners = new Array(10).fill(0);
    this.unify = { id: 0, sec: 0 };
    this.players = new Map();  // sessionId -> {name, wormId, lastDeath:{x,y}}
    for (const l of this.roster.filter(g => g.role === 'lord')) this.spawnWorm(l, l.faction, null);
    for (const g of this.roster.filter(g => g.faction === 'free' && g.debut_year <= 184)) this.addToken(g);
    this.pending = this.roster.filter(g => g.debut_year > 184);
    while (this.foods.length < FOOD_N) this.addRandomFood();
    this.emit({ type: 'round_start', round: this.round });
  }

  emit(e) { this.events.push(e); }
  drainEvents() { const e = this.events; this.events = []; return e; }

  // ---------- 생성 ----------
  randPos(m) { const a = this.rng() * Math.PI * 2, d = Math.sqrt(this.rng()) * (R - m); return { x: Math.cos(a) * d, y: Math.sin(a) * d }; }
  regPos(n, spread = 650) {
    const o = regCenter(n);
    let x = o.x + this.rnd(-spread, spread), y = o.y + this.rnd(-spread, spread);
    const d = Math.hypot(x, y), m = R - 700;
    if (d > m) { x *= m / d; y *= m / d; }
    return { x, y };
  }
  addRandomFood() { const p = this.randPos(40); this.foods.push({ x: p.x, y: p.y, v: this.rnd(1, 3) }); }
  addToken(g, x, y) { const p = x == null ? this.regPos(g.home, 800) : { x, y }; this.tokens.push({ g, x: p.x, y: p.y }); }

  spawnWorm(lord, fac, owner, facName) {
    let p;
    for (let k = 0; k < 20; k++) {
      p = this.regPos(lord.home);
      if ([...this.worms.values()].every(o => Math.hypot(o.segs[0].x - p.x, o.segs[0].y - p.y) > 450)) break;
    }
    const a = this.rng() * Math.PI * 2;
    const w = {
      id: this.nextId++, lord, fac, facName: facName || null, owner,
      officers: this.roster.filter(g => g.faction === fac && g.role === 'officer' && g.debut_year <= this.year && fac !== 'free'),
      troops: 40, segs: [], ang: a, tgt: a, boost: false, alive: true,
      protectUntil: this.time + this.cfg.protectSec, ai: { t: 0, goal: null },
    };
    // 출진할 때 이미 다른 세력에 들어간 장수는 빼고 시작
    const taken = new Set([...this.worms.values()].flatMap(o => o.officers.map(g => g.id)));
    w.officers = w.officers.filter(g => !taken.has(g.id));
    const n = this.segCount(w);
    for (let i = 0; i < n; i++) w.segs.push({ x: p.x - Math.cos(a) * i * SP, y: p.y - Math.sin(a) * i * SP });
    this.worms.set(w.id, w);
    this.emit({ type: 'meta', worm: this.meta(w) });
    return w;
  }

  spawnRemnant() {
    const k = ++this.remnant, home = 1 + Math.floor(this.rng() * 9);
    const lord = { id: `remnant${k}`, name_ko: `황건 잔당 ${k}`, name_zh: '黃巾', faction: 'yellow', role: 'lord', home,
      leadership: 55, war: 60, intel: 30, politics: 25, charm: 40, debut_year: 184 };
    return this.spawnWorm(lord, `remnant${k}`, null, '황건 잔당');
  }

  meta(w) {
    const p = w.owner && this.players.get(w.owner);
    return { id: w.id, lord: w.lord, fac: w.fac, facName: w.facName, player: p ? p.name : null };
  }

  // ---------- 계산 ----------
  power(w) { return spec(w.lord) + w.officers.reduce((a, g) => a + spec(g), 0) + w.troops / 5; }
  avg(w, k) { const all = [w.lord, ...w.officers]; return all.reduce((a, g) => a + g[k], 0) / all.length; }
  segCount(w) { return Math.min(MAX_SEG, Math.floor(10 + this.power(w) / 6)); }
  rad(w) { return 7 + Math.min(18, this.power(w) / 240); }
  surrenderChance(w) { return clamp(0.15 + (this.avg(w, 'charm') - 50) / 100, 0.1, 0.8); }

  // ---------- 플레이어 ----------
  join(sid, name) { this.players.set(sid, { name: String(name || '무명').slice(0, 12), wormId: 0, lastDeath: null }); }

  leave(sid) {
    const p = this.players.get(sid);
    if (p && p.wormId) { const w = this.worms.get(p.wormId); if (w) { w.owner = null; this.emit({ type: 'meta', worm: this.meta(w) }); } }
    this.players.delete(sid);
  }

  available() {
    return {
      lords: [...this.worms.values()].filter(w => w.alive && !w.owner && this.byId.get(w.lord.id)?.role === 'lord').map(w => w.lord.id),
      frees: [...new Set(this.tokens.map(t => t.g.id))],
    };
  }

  // 군주(봇이 조종 중) 또는 재야 장수(토큰)를 골라 출진한다. 재야 재출진도 이 함수를 쓴다.
  pick(sid, genId) {
    const p = this.players.get(sid);
    if (!p) return { ok: false, err: '접속 정보가 없습니다' };
    if (this.phase !== 'running') return { ok: false, err: '판이 끝나 다음 판을 기다리는 중입니다' };
    const cur = p.wormId && this.worms.get(p.wormId);
    if (cur && cur.alive) return { ok: false, err: '이미 출진 중입니다' };
    const held = [...this.worms.values()].find(w => w.alive && w.lord.id === genId && this.byId.get(genId)?.role === 'lord');
    if (held) {
      if (held.owner) return { ok: false, err: '다른 플레이어가 조종 중인 군주입니다' };
      held.owner = sid; held.protectUntil = this.time + this.cfg.protectSec; p.wormId = held.id;
      this.emit({ type: 'meta', worm: this.meta(held) });
      this.emit({ type: 'log', text: `${p.name}이(가) ${held.lord.name_ko}의 군세를 이끈다.` });
      return { ok: true, wormId: held.id };
    }
    const ti = this.tokens.findIndex(t => t.g.id === genId);
    if (ti >= 0) {
      const g = this.tokens[ti].g;
      this.tokens.splice(ti, 1);
      const w = this.spawnWorm({ ...g, role: 'lord' }, `indep_${g.id}_${this.nextId}`, sid, `${g.name_ko}군`);
      p.wormId = w.id;
      this.emit({ type: 'meta', worm: this.meta(w) });
      this.emit({ type: 'log', text: `${p.name}이(가) ${g.name_ko}(으)로 ${REG[g.home]}에서 거병하다.` });
      return { ok: true, wormId: w.id };
    }
    if (this.eliminated.has(genId)) return { ok: false, err: '이번 판에서 이미 쓰러진 군주입니다' };
    return { ok: false, err: '지금 고를 수 없는 인물입니다' };
  }

  input(sid, angle, boost) {
    const p = this.players.get(sid); if (!p) return;
    const w = this.worms.get(p.wormId); if (!w || !w.alive || w.owner !== sid) return;
    if (Number.isFinite(angle)) w.tgt = angle;
    w.boost = !!boost;
  }

  // ---------- 진행 ----------
  step(dt = 1) {
    const s = dt / FPS;
    this.frame += dt;
    this.time = this.frame / FPS;
    if (this.phase === 'ended') { if (this.time >= this.endAt) { const ps = this.players; this.reset(); for (const [sid, p] of ps) this.players.set(sid, { ...p, wormId: 0, lastDeath: null }); } return; }

    const ny = 184 + Math.floor(this.time / this.cfg.yearSec);
    if (ny !== this.year) { this.year = ny; this.releaseDebuts(); }
    while (this.foods.length < FOOD_N) this.addRandomFood();
    if (this.frame % (FPS * 5) === 0) {
      const alive = [...this.worms.values()].filter(w => w.alive).length;
      if (alive < this.cfg.minWorms) this.spawnRemnant();
    }

    this.buildGrid();
    for (const w of this.worms.values()) if (w.alive) this.moveWorm(w, dt);
    this.collide();
    this.updateRegions(dt);
    if (this.time >= this.cfg.roundSec) this.endRound('time');
  }

  releaseDebuts() {
    for (const g of this.pending.filter(g => g.debut_year <= this.year)) {
      const host = [...this.worms.values()].find(w => w.alive && w.fac === g.faction);
      if (host) { host.officers.push(g); this.emit({ type: 'log', text: `${g.name_ko}이(가) ${host.lord.name_ko} 휘하에 합류.` }); }
      else { this.addToken(g); this.emit({ type: 'log', text: `${this.year}년, ${REG[g.home]}에 ${g.name_ko}(${g.name_zh})이(가) 나타났다.` }); }
    }
    this.pending = this.pending.filter(g => g.debut_year > this.year);
  }

  moveWorm(w, dt) {
    if (!w.owner) this.steerAI(w);
    const turn = (0.05 + this.avg(w, 'intel') / 2500) * dt;
    let d = w.tgt - w.ang; d = Math.atan2(Math.sin(d), Math.cos(d));
    w.ang += clamp(d, -turn, turn);
    const can = w.boost && w.troops > 5, sp = (can ? 5.4 : 2.7) * dt;
    if (can) w.troops -= (0.35 - this.avg(w, 'politics') / 600) * dt;
    w.troops += (this.avg(w, 'politics') / 9000 + this.ownedCount(w.id) * 0.02) * dt;
    const h = w.segs[0];
    h.x += Math.cos(w.ang) * sp; h.y += Math.sin(w.ang) * sp;
    for (let i = 1; i < w.segs.length; i++) {
      const a = w.segs[i - 1], b = w.segs[i], dx = b.x - a.x, dy = b.y - a.y, l = Math.hypot(dx, dy) || 1;
      if (l > SP) { b.x = a.x + dx / l * SP; b.y = a.y + dy / l * SP; }
    }
    const n = this.segCount(w);
    while (w.segs.length < n) { const t = w.segs[w.segs.length - 1]; w.segs.push({ x: t.x, y: t.y }); }
    if (w.segs.length > n) w.segs.length = Math.max(n, 10);
    const r = this.rad(w);
    for (let i = this.foods.length - 1; i >= 0; i--) {
      const f = this.foods[i];
      if (Math.abs(f.x - h.x) < r + 8 && Math.abs(f.y - h.y) < r + 8 && Math.hypot(f.x - h.x, f.y - h.y) < r + 8) { w.troops += f.v; this.foods.splice(i, 1); }
    }
    const reach = r + 18 + this.avg(w, 'charm') * 0.5;
    for (let i = this.tokens.length - 1; i >= 0; i--) {
      const t = this.tokens[i];
      const bonus = this.owners[regionOf(t.x, t.y)] === w.id ? 40 : 0;   // 장악한 지역에서는 등용 범위가 넓다
      if (Math.hypot(t.x - h.x, t.y - h.y) < reach + bonus) {
        w.officers.push(t.g); this.tokens.splice(i, 1);
        this.emit({ type: 'log', text: `${w.lord.name_ko}, ${t.g.name_ko}을(를) 등용!`, near: { x: h.x, y: h.y } });
      }
    }
  }

  steerAI(w) {
    const h = w.segs[0], r = this.rad(w), P = this.power(w);
    if (--w.ai.t <= 0) {
      w.ai.t = 12; let best = null, bd = 1e9;
      for (const t of this.tokens) { const d = Math.hypot(t.x - h.x, t.y - h.y); if (d < 900 && d < bd) { bd = d; best = t; } }
      if (!best) for (const o of this.worms.values()) {
        if (!o.alive || o === w) continue;
        const oh = o.segs[0], d = Math.hypot(oh.x - h.x, oh.y - h.y);
        if (d < 500 && P > this.power(o) && d < bd) { bd = d; best = { x: oh.x + Math.cos(o.ang) * 60, y: oh.y + Math.sin(o.ang) * 60, hunt: true }; }
      }
      if (!best) { let n = 0; for (const f of this.foods) { if (++n > 400) break; const d = Math.hypot(f.x - h.x, f.y - h.y) - f.v * 20; if (d < bd) { bd = d; best = f; } } }
      w.ai.goal = best; w.boost = !!(best && best.hunt && w.troops > 30);
    }
    if (w.ai.goal) w.tgt = Math.atan2(w.ai.goal.y - h.y, w.ai.goal.x - h.x);
    for (const da of [0, -0.5, 0.5]) for (const dist of [40, 90, 150]) {
      const a = w.ang + da, x = h.x + Math.cos(a) * dist, y = h.y + Math.sin(a) * dist;
      if (Math.hypot(x, y) > R - 30 || this.hitBody(x, y, r, w)) { w.tgt = w.ang + (da >= 0 ? -1.4 : 1.4); w.boost = false; return; }
    }
  }

  buildGrid() {
    this.grid = new Map();
    for (const w of this.worms.values()) {
      if (!w.alive) continue;
      const r = this.rad(w);
      w.segs.forEach((s, i) => { const k = this.gk(s.x, s.y); let c = this.grid.get(k); if (!c) this.grid.set(k, c = []); c.push({ s, i, w, r }); });
    }
  }
  gk(x, y) { return ((Math.floor(x / 64)) + 1000) * 4000 + (Math.floor(y / 64) + 1000); }
  hitBody(x, y, r, me) {
    const cx = Math.floor(x / 64), cy = Math.floor(y / 64);
    for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const c = this.grid.get((cx + i + 1000) * 4000 + (cy + j + 1000)); if (!c) continue;
      for (const e of c) if (e.w !== me && e.w.alive && Math.hypot(e.s.x - x, e.s.y - y) < r + e.r * 0.85) return e;
    }
    return null;
  }

  protectedNow(w) { return this.time < w.protectUntil; }

  collide() {
    const dead = [], bounced = new Set();
    for (const w of this.worms.values()) {
      if (!w.alive) continue;
      const h = w.segs[0], r = this.rad(w);
      if (Math.hypot(h.x, h.y) > R) { dead.push([w, null]); continue; }
      const e = this.hitBody(h.x, h.y, r, w);
      if (!e || this.protectedNow(w) || this.protectedNow(e.w)) continue;
      if (e.i <= 1) {                       // 머리끼리: 전력이 조금이라도 높은 쪽이 승리
        const a = this.power(w), b = this.power(e.w);
        if (a > b) dead.push([e.w, w]); else if (b > a) dead.push([w, e.w]);
        else if (!bounced.has(w.id) && !bounced.has(e.w.id)) { bounced.add(w.id); bounced.add(e.w.id); w.ang += Math.PI; e.w.ang += Math.PI; }
      } else dead.push([w, e.w]);           // 남의 몸통을 들이받으면 들이받은 쪽이 무너진다
    }
    for (const [w, by] of dead) this.kill(w, by);
  }

  kill(w, by) {
    if (!w.alive) return;
    w.alive = false;
    w.segs.forEach((s, i) => { if (i % 2 === 0) this.foods.push({ x: s.x + this.rnd(-6, 6), y: s.y + this.rnd(-6, 6), v: 2 + w.troops / w.segs.length * 2 }); });
    // 장수 투항: 쓰러뜨린 군주의 매력에 비례한 확률로 그 자리에서 투항, 실패하면 재야로 흩어진다
    const losers = [...w.officers];
    const lordIsOfficer = this.byId.get(w.lord.id)?.role === 'officer';
    if (lordIsOfficer) losers.push(this.byId.get(w.lord.id));
    const chance = by && by.alive ? this.surrenderChance(by) : 0;
    const joined = [];
    for (const g of losers) {
      if (chance && this.rng() < chance) { by.officers.push(g); joined.push(g.name_ko); }
      else { const s = w.segs[Math.floor(this.rng() * w.segs.length)]; this.addToken(g, s.x, s.y); }
    }
    w.officers = [];
    if (this.byId.get(w.lord.id)?.role === 'lord') this.eliminated.add(w.lord.id);
    const h = w.segs[0];
    this.emit({ type: 'log', text: by ? `${by.lord.name_ko}이(가) ${w.lord.name_ko}을(를) 격파!` : `${w.lord.name_ko}의 군세가 무너졌다.` });
    if (joined.length) this.emit({ type: 'log', text: `${joined.join(', ')}이(가) ${by.lord.name_ko}에게 투항했다.` });
    if (w.owner) {
      const p = this.players.get(w.owner);
      if (p) { p.lastDeath = { x: h.x, y: h.y }; p.wormId = 0; }
      this.emit({ type: 'dead', sid: w.owner, by: by ? by.lord.name_ko : null, joined });
    }
    this.worms.delete(w.id);
    for (const m of this.regionScore) m.delete(w.id);
    this.emit({ type: 'gone', id: w.id });
  }

  // 몸통이 걸친 지역마다 전력만큼 영향력이 쌓이고, 매초 1%씩 줄어든다. 가장 높은 쪽이 그 지역을 장악한다.
  updateRegions(dt) {
    const s = dt / FPS, keep = 1 - this.cfg.regionDecayPerSec * s;
    for (const m of this.regionScore) for (const [k, v] of m) m.set(k, v * keep);
    for (const w of this.worms.values()) {
      if (!w.alive) continue;
      const P = this.power(w), samples = [];
      for (let i = 0; i < w.segs.length; i += 10) samples.push(regionOf(w.segs[i].x, w.segs[i].y));
      for (const n of samples) { const m = this.regionScore[n]; m.set(w.id, (m.get(w.id) || 0) + P * s / samples.length); }
    }
    for (let n = 1; n <= 9; n++) {
      let best = 0, bv = this.cfg.regionMinScore;
      for (const [k, v] of this.regionScore[n]) if (v > bv) { bv = v; best = k; }
      if (best !== this.owners[n]) {
        this.owners[n] = best;
        const w = this.worms.get(best);
        if (w) this.emit({ type: 'log', text: `${w.lord.name_ko}이(가) ${REG[n]}을(를) 장악했다.` });
      }
    }
    const counts = new Map();
    for (let n = 1; n <= 9; n++) if (this.owners[n]) counts.set(this.owners[n], (counts.get(this.owners[n]) || 0) + 1);
    let top = 0, tc = 0; for (const [k, c] of counts) if (c > tc) { tc = c; top = k; }
    if (tc >= this.cfg.unifyRegions) {
      if (this.unify.id !== top) this.unify = { id: top, sec: 0 };
      this.unify.sec += s;
      if (this.unify.sec >= this.cfg.unifyHoldSec) this.endRound('unify', this.worms.get(top));
    } else this.unify = { id: 0, sec: 0 };
  }
  ownedCount(id) { let c = 0; for (let n = 1; n <= 9; n++) if (this.owners[n] === id) c++; return c; }

  endRound(reason, winner) {
    if (this.phase !== 'running') return;
    const alive = [...this.worms.values()].filter(w => w.alive);
    if (!winner) winner = alive.sort((a, b) => (this.ownedCount(b.id) - this.ownedCount(a.id)) || (this.power(b) - this.power(a)))[0];
    this.phase = 'ended';
    this.endAt = this.time + this.cfg.intermissionSec;
    this.result = winner ? {
      reason, year: this.year, wormId: winner.id, name: winner.lord.name_ko,
      player: winner.owner ? this.players.get(winner.owner)?.name || null : null,
      regions: this.ownedCount(winner.id), power: Math.round(this.power(winner)),
    } : { reason, year: this.year };
    this.emit({ type: 'round_end', result: this.result });
  }

  // ---------- 전송용 ----------
  snapshotFor(sid, view = { w: 1500, h: 1100 }) {
    const p = this.players.get(sid);
    const me = p && this.worms.get(p.wormId);
    const c = me ? me.segs[0] : (p && p.lastDeath) || { x: 0, y: 0 };
    const inView = (x, y, m = 0) => Math.abs(x - c.x) < view.w + m && Math.abs(y - c.y) < view.h + m;
    const worms = [];
    for (const w of this.worms.values()) {
      if (!w.alive || !w.segs.some((s, i) => i % 8 === 0 && inView(s.x, s.y, 60))) continue;
      const b = [];
      for (let i = 0; i < w.segs.length; i += 3) b.push(Math.round(w.segs[i].x), Math.round(w.segs[i].y));
      worms.push({ i: w.id, a: +w.ang.toFixed(2), p: Math.round(this.power(w)), r: +this.rad(w).toFixed(1), b, pr: this.protectedNow(w) ? 1 : 0, o: w.officers.length });
    }
    const foods = [];
    for (const f of this.foods) if (inView(f.x, f.y)) foods.push(Math.round(f.x), Math.round(f.y), Math.round(f.v * 10) / 10);
    const tokens = this.tokens.filter(t => inView(t.x, t.y, 40)).map(t => [t.g.id, Math.round(t.x), Math.round(t.y)]);
    return { t: +this.time.toFixed(2), me: me ? me.id : 0, c: [Math.round(c.x), Math.round(c.y)], w: worms, f: foods, k: tokens,
      troops: me ? Math.round(me.troops) : 0, officers: me ? me.officers.map(g => g.id) : [] };
  }

  roundInfo() {
    const alive = [...this.worms.values()].filter(w => w.alive);
    return {
      phase: this.phase, round: this.round, year: this.year,
      left: Math.max(0, Math.round((this.phase === 'running' ? this.cfg.roundSec : this.endAt) - this.time)),
      owners: this.owners.slice(1), unify: { id: this.unify.id, sec: Math.round(this.unify.sec), need: this.cfg.unifyHoldSec },
      board: alive.sort((a, b) => this.power(b) - this.power(a)).slice(0, 10).map(w => [w.id, Math.round(this.power(w)), this.ownedCount(w.id)]),
      mini: alive.map(w => [w.id, Math.round(w.segs[0].x), Math.round(w.segs[0].y)]),
      result: this.result,
    };
  }
}

module.exports = { World, spec, regionOf, regCenter, REG, R, CELL, MAX_SEG, DEFAULTS };
