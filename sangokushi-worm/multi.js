// 삼국 지렁이 멀티 클라이언트.
// 남의 지렁이는 서버 스냅샷 사이를 보간해서 그리고, 내 지렁이는 입력을 보내는 즉시 같은 이동 규칙(motion.js)으로
// 미리 움직여 그린다(클라이언트 예측). 서버가 처리한 입력 번호(ack)가 오면 그 상태에서 아직 처리 안 된 입력을
// 다시 적용해 맞추고(재조정), 남는 오차는 화면에서만 0.1초 남짓에 걸쳐 흡수한다.
{
const FAC = {
  han: { n: '한 조정', c: '#9b6fd0' }, yellow: { n: '황건적', c: '#f0cc2e' }, dong: { n: '동탁군', c: '#c0703e' },
  cao: { n: '조조군', c: '#3f78d8' }, liu: { n: '유비군', c: '#3caf63' }, sun: { n: '손견군', c: '#e2533a' },
  yuan: { n: '원소군', c: '#e0b15a' }, yuanshu: { n: '원술군', c: '#b49a3d' }, gongsun: { n: '공손찬군', c: '#e9e6dc' },
  liubiao: { n: '유표군', c: '#2fb3a6' }, liuyan: { n: '유언군', c: '#8c9ee0' }, ma: { n: '마등군', c: '#d98a45' },
  tao: { n: '도겸군', c: '#a9bd55' }, nanman: { n: '남만', c: '#b5473f' }
};
const REG = { 7: ['涼州', '서량'], 8: ['冀·幷州', '하북'], 9: ['幽州', '유주'], 4: ['益州', '익주'], 5: ['中原', '중원'], 6: ['青·徐州', '청서'], 1: ['南中·交州', '남중'], 2: ['荊州', '형주'], 3: ['揚州', '강동'] };
const R = 3400, CELL = 2000, STATS = ['leadership', 'war', 'intel', 'politics', 'charm'];
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const spec = g => { const v = STATS.map(k => g[k]).sort((a, b) => b - a); return Math.round((v[0] + v[1]) / 2); };
const regCenter = n => { const c = (n - 1) % 3, r = 2 - Math.floor((n - 1) / 3); return { x: (c - 1) * CELL, y: (r - 1) * CELL }; };
const regionOf = (x, y) => { const c = Math.max(0, Math.min(2, Math.floor((x + CELL * 1.5) / CELL))), r = Math.max(0, Math.min(2, Math.floor((y + CELL * 1.5) / CELL))); return (2 - r) * 3 + c + 1; };

const cv = $('cv'), ctx = cv.getContext('2d'), mini = $('mini'), mctx = mini.getContext('2d');
let room = null, roster = new Map(), metas = new Map(), scene = newScene(), info = null, available = { lords: [], frees: [] };
let miniPts = [];   // 미니맵 머리 좌표 [id, x, y, ...]. 0.5초마다 스냅샷 바이너리 칸으로 온다
let W = 0, H = 0, DPR = 1, zoom = 1, mouse = { x: 0, y: 0, down: false }, keys = {}, myName = '', lastRoster = '';

function newScene() { return { me: 0, c: [0, 0], worms: new Map(), foods: new Map(), tokens: [], troops: 0, officers: [] }; }

// ---------- 내 지렁이 예측 ----------
// pending: 보냈지만 서버가 아직 처리했다고 알려오지 않은 입력 {s, a, b, x, y}. x, y는 그 입력까지 적용한 예측 머리 위치.
const pred = { wid: 0, seq: 0, pending: [], st: null, prev: null, at: 0, err: { x: 0, y: 0 }, errAt: 0 };
const predStats = window.__predStats = { snaps: 0, corrections: 0, sum: 0, max: 0, hard: 0, pending: 0 };
const HARD_SNAP = 120, ERR_TAU = 100;          // 120px 넘게 어긋나면(정면 충돌 반동 등) 바로 맞춘다
function myRate() {
  const m = metas.get(scene.me); if (!m) return Motion.turnRate(50);
  const all = [roster.get(m.lord.id) || m.lord, ...scene.officers.map(id => roster.get(id)).filter(Boolean)];
  return Motion.turnRate(all.reduce((a, g) => a + g.intel, 0) / all.length);
}
function replay(st, inputs, rate) {
  for (const p of inputs) { for (let k = 0; k < Motion.FRAMES_PER_TICK; k++) Motion.advance(st, p.a, p.b, rate); p.x = st.x; p.y = st.y; }
  return st;
}
function errNow(now) { const k = Math.exp(-(now - pred.errAt) / ERR_TAU); return { x: pred.err.x * k, y: pred.err.y * k }; }
function predHead(now) {
  const k = Math.max(0, Math.min(1, (now - pred.at) / TICK)), e = errNow(now);
  return { x: pred.prev.x + (pred.st.x - pred.prev.x) * k + e.x, y: pred.prev.y + (pred.st.y - pred.prev.y) * k + e.y };
}
function reconcile(w, ack, now) {
  if (pred.wid !== w.i || !pred.st) {
    pred.wid = w.i; pred.pending = []; pred.st = { x: w.x, y: w.y, a: w.a }; pred.prev = { x: w.x, y: w.y }; pred.at = now; pred.err = { x: 0, y: 0 };
    return;
  }
  pred.pending = pred.pending.filter(p => p.s > ack);
  const st = replay({ x: w.x, y: w.y, a: w.a }, pred.pending, myRate());
  const dx = pred.st.x - st.x, dy = pred.st.y - st.y, d = Math.hypot(dx, dy);
  predStats.snaps++; predStats.pending = pred.pending.length; predStats.serverA = w.a; predStats.predA = st.a;
  if (d > 0.01) { predStats.corrections++; predStats.sum += d; predStats.max = Math.max(predStats.max, d); }
  if (d > HARD_SNAP) { predStats.hard++; pred.err = { x: 0, y: 0 }; pred.prev = { x: st.x, y: st.y }; }
  else {
    // 화면 위치가 튀지 않게 차이를 오차로 옮기고 서서히 줄인다
    const e = errNow(now); pred.err = { x: e.x + dx, y: e.y + dy }; pred.errAt = now;
    pred.prev = { x: pred.prev.x - dx, y: pred.prev.y - dy };
  }
  pred.st = st;
}
// 입력 하나를 보낼 때마다 서버 틱 하나만큼 미리 움직인다
function predictStep(inp, now) {
  if (!pred.st) return;
  inp.b = inp.b && scene.troops > Motion.MIN_BOOST_TROOPS;
  pred.prev = { x: pred.st.x, y: pred.st.y }; pred.at = now;
  replay(pred.st, [inp], myRate());
  pred.pending.push(inp); predStats.predA = pred.st.a;
  if (pred.pending.length > 40) pred.pending.shift();   // 서버 응답이 한참 없을 때 무한정 쌓이지 않게
}

// ---------- 스냅샷 적용: 머리만 받아서 몸통 궤적을 이어 그린다 ----------
const SP = 6, TICK = 50;
function trim(t, L) {
  let acc = 0;
  for (let i = 2; i < t.length; i += 2) {
    const d = Math.hypot(t[i] - t[i - 2], t[i + 1] - t[i - 1]);
    if (acc + d >= L) { const k = (L - acc) / (d || 1); t[i] = t[i - 2] + (t[i] - t[i - 2]) * k; t[i + 1] = t[i - 1] + (t[i + 1] - t[i - 1]) * k; t.length = i + 2; return; }
    acc += d;
  }
}
function headAt(st, now) { const k = Math.max(0, Math.min(1, (now - st.at) / TICK)); return { x: st.prev.x + (st.head.x - st.prev.x) * k, y: st.prev.y + (st.head.y - st.prev.y) * k }; }
function applySnap(s) {
  const now = performance.now(), seen = new Set();
  scene.me = s.me; scene.c = s.c;
  if (!s.me) pred.wid = 0;
  for (const w of s.w) {
    seen.add(w.i);
    let st = scene.worms.get(w.i);
    if (!st) { st = { head: { x: w.x, y: w.y }, prev: { x: w.x, y: w.y }, at: now, trail: [w.x, w.y] }; scene.worms.set(w.i, st); }
    st.prev = headAt(st, now); st.head = { x: w.x, y: w.y }; st.at = now;
    Object.assign(st, { i: w.i, a: w.a, n: w.n, p: w.p, r: w.r, pr: w.pr });
    if (w.body) st.trail = w.body.slice();
    else if (Math.hypot(st.trail[0] - w.x, st.trail[1] - w.y) > 1) st.trail.unshift(w.x, w.y);
    else { st.trail[0] = w.x; st.trail[1] = w.y; }
    trim(st.trail, (w.n - 1) * SP);
    if (w.i === s.me) reconcile(w, s.ack, now);
  }
  for (const id of scene.worms.keys()) if (!seen.has(id)) scene.worms.delete(id);
  for (let k = 0; k < s.fa.length; k += 4) scene.foods.set(s.fa[k], [s.fa[k + 1], s.fa[k + 2], s.fa[k + 3]]);
  for (const id of s.fd) scene.foods.delete(id);
}

function color(meta) {
  if (!meta) return '#888';
  if (FAC[meta.fac]) return FAC[meta.fac].c;
  if (meta.fac.startsWith('remnant')) return '#d9b84a';
  let h = 0; for (const c of meta.fac) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `hsl(${h % 360},55%,72%)`;
}
const label = m => m ? (m.player ? `${m.player}(${m.lord.name_ko})` : m.lord.name_ko) : '?';
const facName = m => m ? (m.facName || (FAC[m.fac] || {}).n || m.lord.name_ko) : '';

function log(t) { const d = document.createElement('div'); d.textContent = t; const L = $('log'); L.appendChild(d); while (L.children.length > 6) L.firstChild.remove(); }

// ---------- 접속 ----------
$('joinForm').addEventListener('submit', async e => {
  e.preventDefault();
  myName = $('nick').value.trim();
  $('joinErr').textContent = '접속 중…';
  try {
    const client = new Colyseus.Client(location.origin.replace(/^http/, 'ws'));
    room = await client.joinOrCreate('world', { name: myName });
    bind(room);
    try { localStorage.setItem('sgw-nick', myName); } catch {}
  } catch (err) { $('joinErr').textContent = '서버에 접속하지 못했습니다. 서버가 켜져 있는지 확인하세요.'; }
});
try { $('nick').value = localStorage.getItem('sgw-nick') || ''; } catch {}

function bind(r) {
  r.onMessage('welcome', m => {
    roster = new Map(m.roster.map(g => [g.id, g]));
    metas = new Map(m.metas.map(x => [x.id, NetCodec.expandMeta(x, roster)]));
    myName = m.name; info = m.info; available = m.available; miniPts = m.mini || [];
    $('join').hidden = true; showPick('출진할 인물을 고르라');
  });
  // 서버는 틱마다 메시지 하나만 보낸다: 스냅샷 + 부가 칸(이벤트 목록). 이벤트를 먼저 순서대로 처리하고 스냅샷을 적용한다.
  r.onMessage('s', bytes => {
    const s = NetCodec.decodeSnap(bytes);
    for (const [type, payload] of s.x) { const h = H[type]; if (h) h(payload); }
    if (s.m) miniPts = s.m;
    applySnap(s);
  });
  const H = {};
  const on = (type, fn) => { H[type] = fn; };
  on('meta', c => metas.set(c.id, NetCodec.expandMeta(c, roster)));
  on('gone', e => metas.delete(e.id));
  on('log', e => log(e.text));
  on('tok', t => { scene.tokens = t; });
  on('me', m => { scene.troops = m.troops; scene.officers = m.officers; });
  on('avail', a => { available = a; if (!$('pick').hidden) renderPick(); });
  on('info', m => {
    info = m;
    if (m.phase === 'ended') showEnd(m); else $('end').hidden = true;
  });
  r.onMessage('picked', res => {
    if (res.ok) { $('pick').hidden = true; $('pickErr').textContent = ''; }
    else $('pickErr').textContent = res.err;
  });
  on('dead', d => {
    const t = d.by ? `${d.by}에게 격파당했다` : '군세가 무너졌다';
    log(t + (d.joined.length ? ` · ${d.joined.join(', ')} 투항` : ''));
    available = d.available;
    setTimeout(() => showPick('재야에서 다시 일어서라', t + '. 남아 있는 재야 장수나 봇 군주로 곧바로 재출진할 수 있습니다.'), 900);
  });
  on('round_start', m => {
    metas = new Map(m.metas.map(x => [x.id, NetCodec.expandMeta(x, roster)])); available = m.available; scene = newScene();
    $('end').hidden = true; log(`제${m.round}판 시작. 184년, 천하가 다시 어지러워졌다.`);
    showPick('새 판이 시작됐다');
  });
  on('round_end', () => {});
  r.onLeave(() => { $('join').hidden = false; $('joinErr').textContent = '서버와 연결이 끊겼습니다. 다시 입장하세요.'; });
}

function showPick(title, msg) {
  $('pickTitle').textContent = title;
  if (msg) $('pickMsg').textContent = msg;
  $('pick').hidden = false; renderPick();
}
function card(g, ok, sub) {
  return `<button data-id="${esc(g.id)}" ${ok ? '' : 'disabled'}><i>${Portrait.svg(g, ok ? (FAC[g.faction] || { c: '#8a7a66' }).c : '#555')}</i><span><b>${esc(g.name_ko)}</b> ${esc(g.name_zh)}</span><small>${sub}</small></button>`;
}
function renderPick() {
  const lords = [...roster.values()].filter(g => g.role === 'lord');
  const liveMeta = id => [...metas.values()].find(m => m.lord.id === id);
  $('lords').innerHTML = lords.map(g => {
    const ok = available.lords.includes(g.id), m = liveMeta(g.id);
    const why = ok ? '봇이 지휘 중 · 이어받기' : m && m.player ? `${esc(m.player)} 지휘 중` : '이번 판에서 쓰러짐';
    return card(g, ok, `거점 ${g.home} ${REG[g.home][1]}<br>${why}`);
  }).join('');
  $('frees').innerHTML = available.frees.map(id => roster.get(id)).filter(Boolean)
    .map(g => card(g, true, `거점 ${g.home} ${REG[g.home][1]}<br>스펙 ${spec(g)} · 단신`)).join('') || '<p>지금 재야에 남은 장수가 없습니다.</p>';
  for (const b of $('pick').querySelectorAll('.lords button:not([disabled])')) b.onclick = () => room && room.send('pick', { id: b.dataset.id });
}
function showEnd(m) {
  const r = m.result || {};
  $('pick').hidden = true; $('end').hidden = false;
  $('endTitle').textContent = r.reason === 'unify' ? '천하통일' : '판 종료';
  $('endMsg').textContent = r.name ? `${r.year}년, ${r.player ? r.player + '이(가) 이끈 ' : ''}${r.name}의 군세가 ${r.regions}개 지역, 전력 ${r.power}로 ${r.reason === 'unify' ? '천하를 통일했다' : '가장 강성했다'}.` : '살아남은 군세가 없다.';
  $('endCount').textContent = `${m.left}초 뒤 새 판이 시작됩니다.`;
}

// ---------- 입력 ----------
const st = $('stage');
st.addEventListener('pointermove', e => { const r = st.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; });
st.addEventListener('pointerdown', e => { if (e.target === cv) { const r = st.getBoundingClientRect(); mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top; if (e.pointerType === 'mouse') mouse.down = true; } });
addEventListener('pointerup', () => mouse.down = false);
$('boost').addEventListener('pointerdown', e => { e.stopPropagation(); mouse.down = true; });
addEventListener('keydown', e => { keys[e.key] = true; if (e.key === ' ' && e.target === document.body) e.preventDefault(); });
addEventListener('keyup', e => keys[e.key] = false);
let lastAng = 0;
setInterval(() => {
  if (!room || !scene.me) return;
  const cur = pred.st ? pred.st.a : lastAng;
  let a = Math.atan2(mouse.y - H / 2, mouse.x - W / 2);
  if (keys.ArrowLeft) a = cur - 0.5; else if (keys.ArrowRight) a = cur + 0.5;
  a = +a.toFixed(3); lastAng = a;
  const b = mouse.down || !!keys[' '], s = ++pred.seq;
  room.send('in', { a, b, s });
  predictStep({ s, a, b }, performance.now());   // 서버로 보낸 값과 똑같은 각도로 예측해야 어긋나지 않는다
}, TICK);

// ---------- 그리기 ----------
function resize() { const r = st.getBoundingClientRect(); DPR = Math.min(2, devicePixelRatio || 1); W = r.width; H = r.height; cv.width = W * DPR; cv.height = H * DPR; }
addEventListener('resize', resize); resize();

function draw() {
  requestAnimationFrame(draw);
  ctx.setTransform(DPR, 0, 0, DPR, 0, 0); ctx.fillStyle = '#15110e'; ctx.fillRect(0, 0, W, H);
  const f = scene, now = performance.now();
  if (!f.worms.size && !f.me) return;
  const me = f.worms.get(f.me);
  const mine = me && pred.st && pred.wid === me.i;
  const headOf = w => (mine && w === me ? predHead(now) : headAt(w, now));
  const c = me ? headOf(me) : { x: f.c[0], y: f.c[1] };
  const target = (me ? Math.max(0.5, 1.05 - me.p / 6000) : 0.8) * Math.min(1, W / 900 + 0.25);
  zoom += (target - zoom) * 0.05;
  ctx.save(); ctx.translate(W / 2, H / 2); ctx.scale(zoom, zoom); ctx.translate(-c.x, -c.y);
  ctx.fillStyle = '#1f1813'; ctx.beginPath(); ctx.arc(0, 0, R, 0, 7); ctx.fill();
  // 지역: 장악한 세력 색으로 은은하게 칠한다
  const owners = info ? info.owners : [];
  for (let n = 1; n <= 9; n++) {
    const o = regCenter(n), m = metas.get(owners[n - 1]);
    if (m) { ctx.fillStyle = color(m); ctx.globalAlpha = 0.07; ctx.fillRect(o.x - CELL / 2, o.y - CELL / 2, CELL, CELL); ctx.globalAlpha = 1; }
  }
  ctx.strokeStyle = 'rgba(216,176,90,.16)'; ctx.lineWidth = 6; ctx.setLineDash([40, 30]);
  for (const v of [-CELL / 2, CELL / 2]) { ctx.beginPath(); ctx.moveTo(v, -R); ctx.lineTo(v, R); ctx.stroke(); ctx.beginPath(); ctx.moveTo(-R, v); ctx.lineTo(R, v); ctx.stroke(); }
  ctx.setLineDash([]); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  for (let n = 1; n <= 9; n++) {
    const o = regCenter(n), m = metas.get(owners[n - 1]);
    ctx.fillStyle = 'rgba(216,176,90,.08)'; ctx.font = '900 150px "Noto Serif KR",serif'; ctx.fillText(REG[n][0], o.x, o.y);
    ctx.fillStyle = 'rgba(216,176,90,.16)'; ctx.font = '900 60px "Noto Serif KR",serif';
    ctx.fillText(m ? `${n} · ${facName(m)}` : `${n}`, o.x, o.y - 150);
  }
  ctx.strokeStyle = '#8a5a2b'; ctx.lineWidth = 26; ctx.setLineDash([30, 12]); ctx.beginPath(); ctx.arc(0, 0, R + 13, 0, 7); ctx.stroke(); ctx.setLineDash([]);
  for (const [x, y, v] of f.foods.values()) { ctx.fillStyle = `hsl(48,70%,${55 + v * 3}%)`; ctx.beginPath(); ctx.arc(x, y, 2.5 + v * 1.2, 0, 7); ctx.fill(); }
  for (const [id, x, y] of f.tokens) {
    const g = roster.get(id); if (!g) continue;
    const im = Portrait.image(g, (FAC[g.faction] || { c: '#8a7a66' }).c);
    ctx.strokeStyle = '#d8b05a'; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(x, y, 18, 0, 7); ctx.stroke();
    if (im) ctx.drawImage(im, x - 17, y - 17, 34, 34);
    ctx.fillStyle = '#f3dca0'; ctx.font = '700 12px "Noto Sans KR",sans-serif'; ctx.fillText(g.name_ko, x, y + 30);
  }
  for (const w of f.worms.values()) {
    const m = metas.get(w.i), col = color(m), r = w.r, hd = headOf(w);
    let t = w.trail;
    if (mine && w === me) {   // 예측한 머리와 서버 궤적 사이를 아직 확인 안 된 입력 위치로 잇는다
      const e = errNow(now), ahead = [];
      for (let k = pred.pending.length - 2; k >= 0; k--) ahead.push(pred.pending[k].x + e.x, pred.pending[k].y + e.y);
      t = [hd.x, hd.y, ...ahead, ...w.trail]; trim(t, (w.n - 1) * SP);
    }
    ctx.globalAlpha = w.pr ? 0.55 : 1;
    // 몸통: 굵은 선 하나로 그리고, 마디 무늬만 점으로 덧그린다
    ctx.strokeStyle = col; ctx.lineWidth = r * 2; ctx.lineCap = ctx.lineJoin = 'round';
    ctx.beginPath(); ctx.moveTo(hd.x, hd.y); for (let i = 2; i < t.length; i += 2) ctx.lineTo(t[i], t[i + 1]); ctx.stroke();
    ctx.fillStyle = 'rgba(0,0,0,.28)';
    for (let i = 2, acc = 0, next = 24; i < t.length; i += 2) {           // 24px마다 마디 무늬
      const d = Math.hypot(t[i] - t[i - 2], t[i + 1] - t[i - 1]);
      while (acc + d >= next) { const k = (next - acc) / (d || 1); ctx.beginPath(); ctx.arc(t[i - 2] + (t[i] - t[i - 2]) * k, t[i - 1] + (t[i + 1] - t[i - 1]) * k, r * 0.55, 0, 7); ctx.fill(); next += 24; }
      acc += d;
    }
    const hx = hd.x, hy = hd.y;
    ctx.fillStyle = col; ctx.beginPath(); ctx.arc(hx, hy, r * 1.35, 0, 7); ctx.fill();
    ctx.strokeStyle = w.i === f.me ? '#ffe7a8' : 'rgba(255,245,220,.8)'; ctx.lineWidth = w.i === f.me ? 3 : 2; ctx.stroke();
    if (m) { const im = Portrait.image(m.lord, col), hs = r * 2.6; if (im) ctx.drawImage(im, hx - hs / 2, hy - hs / 2, hs, hs); }
    ctx.globalAlpha = 1;
    ctx.fillStyle = w.i === f.me ? '#ffe7a8' : '#efe4cf'; ctx.font = '700 13px "Noto Sans KR",sans-serif';
    ctx.fillText(`${label(m)} ${w.p}`, hx, hy - r * 1.35 - 12);
  }
  ctx.restore();
  hud(f, me);
  drawMini(f);
}

let hudT = 0;
function hud(f, me) {
  if (++hudT % 10 || !info) return;
  const meta = me && metas.get(me.i);
  const mm = Math.floor(info.left / 60), ss = String(info.left % 60).padStart(2, '0');
  let html = `<b>${info.year}年</b> · ${mm}:${ss} 남음`;
  if (me && meta) {
    const hd = pred.st && pred.wid === me.i ? predHead(performance.now()) : headAt(me, performance.now()), reg = regionOf(hd.x, hd.y), owned = info.owners.filter(o => o === me.i).length;
    html += `<br>${esc(facName(meta))} · ${reg} ${REG[reg][1]} · 전력 ${me.p} · 장악 ${owned}칸 · 군량 ${f.troops}`;
  } else html += '<br>관전 중';
  if (info.unify.id) {
    const um = metas.get(info.unify.id);
    html += `<br>${esc(label(um))} 통일까지 ${info.unify.need - info.unify.sec}초<span id="unify"><i style="width:${Math.round(info.unify.sec / info.unify.need * 100)}%"></i></span>`;
  }
  $('top').hidden = false; $('top').innerHTML = html;
  $('board').hidden = false;
  $('board').innerHTML = '<b>군웅 순위</b><ol>' + info.board.filter(([id]) => metas.has(id)).map(([id, p, n]) => `<li class="${id === f.me ? 'me' : ''}">${esc(label(metas.get(id)))} ${p}${n ? ` · ${n}칸` : ''}</li>`).join('') + '</ol>';
  const key = (meta ? meta.lord.id : '') + '|' + f.officers.join();
  if (key !== lastRoster) {
    lastRoster = key;
    $('roster').innerHTML = meta ? [meta.lord, ...f.officers.map(id => roster.get(id)).filter(Boolean)].map(g => `<span title="${esc(g.name_ko)}">${Portrait.svg(g, color(meta))}</span>`).join('') : '';
  }
}

function drawMini(f) {
  if (!info) return;
  const S = 300, k = (S / 2 - 6) / R;
  mctx.clearRect(0, 0, S, S);
  mctx.fillStyle = 'rgba(21,17,14,.85)'; mctx.beginPath(); mctx.arc(S / 2, S / 2, S / 2 - 2, 0, 7); mctx.fill();
  mctx.save(); mctx.beginPath(); mctx.arc(S / 2, S / 2, S / 2 - 4, 0, 7); mctx.clip();
  for (let n = 1; n <= 9; n++) {
    const o = regCenter(n), m = metas.get(info.owners[n - 1]);
    if (m) { mctx.fillStyle = color(m); mctx.globalAlpha = 0.3; mctx.fillRect(S / 2 + (o.x - CELL / 2) * k, S / 2 + (o.y - CELL / 2) * k, CELL * k, CELL * k); mctx.globalAlpha = 1; }
  }
  mctx.strokeStyle = 'rgba(216,176,90,.3)'; mctx.lineWidth = 1;
  for (const v of [-CELL / 2, CELL / 2]) { mctx.beginPath(); mctx.moveTo(S / 2 + v * k, 0); mctx.lineTo(S / 2 + v * k, S); mctx.stroke(); mctx.beginPath(); mctx.moveTo(0, S / 2 + v * k); mctx.lineTo(S, S / 2 + v * k); mctx.stroke(); }
  mctx.restore();
  mctx.strokeStyle = '#8a5a2b'; mctx.lineWidth = 4; mctx.beginPath(); mctx.arc(S / 2, S / 2, S / 2 - 2, 0, 7); mctx.stroke();
  for (let j = 0; j < miniPts.length; j += 3) {
    const id = miniPts[j], x = miniPts[j + 1], y = miniPts[j + 2];
    mctx.fillStyle = color(metas.get(id)); mctx.beginPath(); mctx.arc(S / 2 + x * k, S / 2 + y * k, id === f.me ? 8 : 5, 0, 7); mctx.fill();
    if (id === f.me) { mctx.strokeStyle = '#fff'; mctx.lineWidth = 2; mctx.stroke(); }
  }
}
requestAnimationFrame(draw);
}
