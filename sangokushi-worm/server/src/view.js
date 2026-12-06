'use strict';
// 클라이언트 한 명의 시야 상태. 이미 보낸 것을 기억해서 바뀐 것만 보낸다.
//  - 지렁이: 매 틱 머리 위치만. 몸통 전체는 처음 보일 때와 RESYNC 틱마다(지렁이별로 엇갈려서) 한 번.
//  - 군량: 시야에 새로 들어온 것만 추가, 먹혔거나 시야에서 벗어난 것은 id로 삭제.
//  - 재야 장수 토큰, 내 장수 목록·군량: 바뀌었을 때만 부가 칸에 넣는다.
//  - 방 전체 이벤트(로그·사망·판 정보 등)도 같은 스냅샷의 부가 칸에 실어서, 틱마다 메시지는 하나만 나간다.
const { encodeSnap } = require('../../netcodec');

const RESYNC = 40;                 // 20Hz 기준 2초
const VIEW = { w: 1500, h: 1100 };

class ClientView {
  constructor(world, sid) {
    this.world = world;
    this.sid = sid;
    this.reset();
  }

  reset() {
    this.round = this.world.round;
    this.tick = 0;
    this.known = new Set();        // 몸통을 보낸 적이 있는 지렁이
    this.foods = new Set();        // 클라이언트가 들고 있는 군량 id
    this.tokKey = null;
    this.meKey = null;
  }

  // shared: 이번 틱에 이 클라이언트에게 갈 이벤트 [[type, payload], ...] (방이 모아서 넘겨준다)
  // 반환: { snap: 스냅샷 객체, bytes: 바이너리(부가 칸 포함), extras: 부가 칸에 실린 것 전부 }
  // mini: 이번 틱에 실을 미니맵 좌표 [id, x, y, ...] (없으면 생략)
  build(shared = [], mini) {
    const world = this.world;
    if (this.round !== world.round) this.reset();
    this.tick++;
    const p = world.players.get(this.sid);
    const me = p && world.worms.get(p.wormId);
    const c = me ? me.segs[0] : (p && p.lastDeath) || { x: 0, y: 0 };
    const inView = (x, y, m = 0) => Math.abs(x - c.x) < VIEW.w + m && Math.abs(y - c.y) < VIEW.h + m;

    const worms = [], seen = new Set();
    for (const w of world.worms.values()) {
      if (!w.alive || !w.segs.some((s, i) => i % 8 === 0 && inView(s.x, s.y, 60))) continue;
      seen.add(w.id);
      const h = w.segs[0];
      const o = { i: w.id, x: h.x, y: h.y, a: w.ang, n: w.segs.length, p: world.power(w), r: world.rad(w), pr: world.protectedNow(w) };
      if (!this.known.has(w.id) || (this.tick + w.id) % RESYNC === 0) {
        o.body = [];
        for (let i = 0; i < w.segs.length; i += 3) o.body.push(w.segs[i].x, w.segs[i].y);
        this.known.add(w.id);
      }
      worms.push(o);
    }
    for (const id of this.known) if (!seen.has(id)) this.known.delete(id);

    const fa = [], fd = [], visible = new Set();
    for (const f of world.foods) {
      if (!inView(f.x, f.y)) continue;
      visible.add(f.id);
      if (!this.foods.has(f.id)) { fa.push(f.id, f.x, f.y, f.v); this.foods.add(f.id); }
    }
    for (const id of this.foods) if (!visible.has(id)) { fd.push(id); this.foods.delete(id); }

    const snap = { t: world.time, ack: p ? p.ack : 0, me: me ? me.id : 0, c: [c.x, c.y], w: worms, fa, fd };
    const extras = shared.slice();
    const tokens = world.tokens.filter(t => inView(t.x, t.y, 40)).map(t => [t.g.id, Math.round(t.x), Math.round(t.y)]);
    const tk = JSON.stringify(tokens);
    if (tk !== this.tokKey) { this.tokKey = tk; extras.push(['tok', tokens]); }
    const officers = me ? me.officers.map(g => g.id) : [];
    const mk = officers.join();
    if (mk !== this.meKey || this.tick % 10 === 0) { this.meKey = mk; extras.push(['me', { troops: me ? Math.round(me.troops) : 0, officers }]); }
    snap.x = extras;
    if (mini) snap.m = mini;
    return { snap, bytes: encodeSnap(snap), extras };
  }
}

module.exports = { ClientView, VIEW, RESYNC };
