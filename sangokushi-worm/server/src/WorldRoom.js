'use strict';
// 한 방 = 한 판의 천하. 서버가 20Hz로 시뮬레이션하고, 클라이언트마다 시야 안의 정보만 보낸다.
const { Room } = require('colyseus');
const { World } = require('./sim');
const { loadRoster } = require('./data');
const { ClientView } = require('./view');
const { compactMeta } = require('../../netcodec');

const TICK_MS = 50;          // 20Hz
const SUBSTEPS = 3;          // 틱마다 1/60초 단계를 3번 → 빠른 지렁이도 몸통을 뚫고 지나가지 않게

class WorldRoom extends Room {
  onCreate(options = {}) {
    this.maxClients = 40;
    this.roster = loadRoster();
    this.world = new World(this.roster, { cfg: options.cfg });
    this.tickNo = 0;
    this.views = new Map();      // sessionId -> ClientView
    this.onMessage('pick', (client, msg) => {
      const r = this.world.pick(client.sessionId, String(msg && msg.id || ''));
      client.send('picked', r);
    });
    this.onMessage('in', (client, msg) => {
      if (!msg) return;
      this.world.input(client.sessionId, Number(msg.a), !!msg.b, Number(msg.s) || 0);
    });
    this.setSimulationInterval(() => this.tick(), TICK_MS);
  }

  onJoin(client, options = {}) {
    const name = String(options.name || '').replace(/[<>&"']/g, '').trim().slice(0, 12) || `무명${Math.floor(Math.random() * 900 + 100)}`;
    this.world.join(client.sessionId, name);
    this.views.set(client.sessionId, new ClientView(this.world, client.sessionId));
    client.send('welcome', {
      sid: client.sessionId, name, roster: this.roster,
      metas: this.metas(), mini: this.world.miniMap(),
      available: this.world.available(), info: this.world.roundInfo(),
    });
  }

  metas() { return [...this.world.worms.values()].map(w => compactMeta(this.world.meta(w), this.world.byId)); }

  onLeave(client) { this.world.leave(client.sessionId); this.views.delete(client.sessionId); }

  tick() {
    this.world.consumeInputs();
    for (let i = 0; i < SUBSTEPS; i++) this.world.step(1);
    this.tickNo++;
    // 이번 틱의 이벤트를 모아 각 클라이언트의 스냅샷 부가 칸에 싣는다. 따로 보내던 로그·판 정보·사망 알림이
    // 모두 같은 메시지로 가므로 클라이언트가 받는 메시지는 틱당 하나(초당 20개)다.
    const shared = [], personal = new Map();
    for (const e of this.world.drainEvents()) {
      if (e.type === 'dead') {
        if (!personal.has(e.sid)) personal.set(e.sid, []);
        personal.get(e.sid).push(['dead', { by: e.by, joined: e.joined, available: this.world.available() }]);
      } else if (e.type === 'round_start') {
        shared.push(['round_start', { round: e.round, metas: this.metas(), available: this.world.available() }]);
      } else if (e.type === 'meta') shared.push(['meta', compactMeta(e.worm, this.world.byId)]);
      else { const { type, ...rest } = e; shared.push([type, rest]); }   // 종류는 배열 첫 칸에 있으므로 내용에서 뺀다
    }
    const every = this.tickNo % 10 === 0;
    if (every) shared.push(['info', this.world.roundInfo()]);
    const mini = every ? this.world.miniMap() : undefined;   // 미니맵은 JSON이 아니라 바이너리 칸으로
    // 고를 수 있는 인물 목록은 잘 바뀌지 않으므로 바뀐 틱에만 싣는다
    const avail = this.world.available(), ak = JSON.stringify(avail);
    if (ak !== this.availKey) { this.availKey = ak; shared.push(['avail', avail]); }
    for (const c of this.clients) {
      const v = this.views.get(c.sessionId); if (!v) continue;
      const mine = personal.get(c.sessionId);
      c.sendBytes('s', v.build(mine ? shared.concat(mine) : shared, mini).bytes);
    }
  }
}

module.exports = { WorldRoom };
