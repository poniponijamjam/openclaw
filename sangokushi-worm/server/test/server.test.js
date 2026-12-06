'use strict';
// 실제 서버를 이 프로세스 안에서 띄우고, SDK 클라이언트 두 개로 접속해 본다.
const test = require('node:test');
const assert = require('node:assert/strict');
const { Client } = require('@colyseus/sdk');
const { createServer } = require('../src/index');
const { decodeSnap } = require('../../netcodec');

const PORT = 25670 + Math.floor(Math.random() * 200);
const wait = (room, type, pred = () => true, ms = 4000) => new Promise((res, rej) => {
  const t = setTimeout(() => rej(new Error(`'${type}' 메시지를 받지 못함`)), ms);
  const off = room.onMessage(type, m => { if (pred(m)) { clearTimeout(t); off(); res(m); } });
});

test('두 플레이어가 접속해 출진하고, 스냅샷과 판 정보를 받는다', async () => {
  const server = createServer();
  await server.listen(PORT);
  try {
    const url = `ws://localhost:${PORT}`;
    const a = await new Client(url).joinOrCreate('world', { name: '갑' });
    const wa = await wait(a, 'welcome');
    assert.equal(wa.name, '갑');
    assert.ok(wa.roster.length >= 68);
    assert.ok(wa.available.lords.includes('caocao'));

    const b = await new Client(url).joinOrCreate('world', { name: '<을>' });
    const wb = await wait(b, 'welcome');
    assert.equal(wb.name, '을', '닉네임의 꺾쇠는 제거된다');
    assert.equal(a.roomId, b.roomId, '같은 방에 들어간다');

    a.send('pick', { id: 'caocao' });
    assert.equal((await wait(a, 'picked')).ok, true);
    b.send('pick', { id: 'caocao' });
    const pb = await wait(b, 'picked');
    assert.equal(pb.ok, false, '같은 군주는 고를 수 없다');
    b.send('pick', { id: 'zhaoyun' });
    assert.equal((await wait(b, 'picked')).ok, true);

    a.send('in', { a: 1.2, b: true });
    const snap = decodeSnap(await wait(a, 's', b => decodeSnap(b).me > 0));
    assert.ok(snap.w.some(w => w.i === snap.me));
    // 판 정보는 따로 오지 않고 스냅샷 부가 칸에 실려 온다
    const withInfo = decodeSnap(await wait(b, 's', m => decodeSnap(m).x.some(([t]) => t === 'info')));
    const info = withInfo.x.find(([t]) => t === 'info')[1];
    assert.equal(info.phase, 'running');
    assert.equal(info.owners.length, 9);

    // 1초 동안 받은 메시지 종류를 센다: 스냅샷 's'만 틱 수만큼 와야 한다
    const counts = {};
    for (const type of ['s', 'tok', 'me', 'info', 'log', 'meta', 'gone', 'dead', 'round_start', 'round_end']) a.onMessage(type, () => { counts[type] = (counts[type] || 0) + 1; });
    await new Promise(r => setTimeout(r, 1000));
    assert.deepEqual(Object.keys(counts), ['s'], `받은 종류: ${JSON.stringify(counts)}`);
    assert.ok(counts.s >= 17 && counts.s <= 22, `초당 ${counts.s}개`);

    await a.leave(); await b.leave();
  } finally {
    await server.gracefullyShutdown(false);
  }
});
