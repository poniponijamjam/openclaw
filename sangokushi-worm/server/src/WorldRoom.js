'use strict';
// 한 방 = 한 판의 천하. 서버가 20Hz로 시뮬레이션하고, 클라이언트마다 시야 안의 정보만 보낸다.
const { Room } = require('colyseus');
const { World } = require('./sim');
const { loadRoster } = require('./data');
const { ClientView } = require('./view');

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
      metas: [...this.world.worms.values()].map(w => this.world.meta(w)),
      available: this.world.available(), info: this.world.roundInfo(),
    });
  }

  onLeave(client) { this.world.leave(client.sessionId); this.views.delete(client.sessionId); }

  tick() {
    this.world.consumeInputs();
    for (let i = 0; i < SUBSTEPS; i++) this.world.step(1);
    this.tickNo++;
    for (const e of this.world.drainEvents()) {
      if (e.type === 'dead') {
        const c = this.clients.find(c => c.sessionId === e.sid);
        if (c) c.send('dead', { by: e.by, joined: e.joined, available: this.world.available() });
      } else if (e.type === 'round_start') {
        this.broadcast('round_start', { round: e.round, metas: [...this.world.worms.values()].map(w => this.world.meta(w)), available: this.world.available() });
      } else this.broadcast(e.type, e);
    }
    for (const c of this.clients) {
      const v = this.views.get(c.sessionId); if (!v) continue;
      const { bytes, extras } = v.build();
      for (const [type, payload] of extras) c.send(type, payload);
      c.sendBytes('s', bytes);
    }
    if (this.tickNo % 10 === 0) this.broadcast('info', { ...this.world.roundInfo(), available: this.world.available() });
  }
}

module.exports = { WorldRoom };
