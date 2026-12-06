// 스냅샷 바이너리 인코더/디코더. 서버(Node)와 브라우저가 같은 파일을 쓴다.
//
// 레이아웃 (리틀 엔디언)
//   헤더   u8 버전, f32 서버시간, u32 마지막으로 처리한 내 입력 번호, u16 내 지렁이 id, i16 시야중심 x, i16 y, u16 지렁이 수
//   지렁이 u16 id, u8 플래그(1=몸통 전체 포함, 2=출진 보호), i16 머리x*4, i16 머리y*4,
//          i16 각도*10000, u16 마디 수, u16 전력, u8 반지름*8
//          [플래그1이면] u16 점 수, 점마다 i16 x, i16 y (3마디 간격)
//   군량   u16 추가 수, (u32 id, i16 x, i16 y, u8 양*10)…, u16 삭제 수, (u32 id)…
//   미니맵 u8 포함 여부, [포함이면] u16 수, (u16 id, i8 x/32, i8 y/32)…  — 0.5초마다만 싣는다
//   부가   u32 바이트 수, UTF-8 JSON [[종류, 내용], ...] (토큰·내 정보·판 정보·로그·사망 등. 없으면 0)
//          틱마다 메시지 하나로 묶어 보내기 위한 칸이다. 순서대로 처리한다.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.NetCodec = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  const VERSION = 4;
  const MINI_Q = 32;              // 미니맵 좌표 단위(px). 지도 ±3400px → i8 ±106
  const enc = typeof TextEncoder !== 'undefined' ? new TextEncoder() : null;
  const dec = typeof TextDecoder !== 'undefined' ? new TextDecoder() : null;
  const FULL = 1, PROTECT = 2;

  function size(s, tail) {
    let n = 1 + 4 + 4 + 2 + 2 + 2 + 2;
    for (const w of s.w) n += 2 + 1 + 2 + 2 + 2 + 2 + 2 + 1 + (w.body ? 2 + w.body.length * 2 : 0);
    n += 2 + s.fa.length / 4 * 9 + 2 + s.fd.length * 4 + 4 + tail.length;
    n += 1 + (s.m ? 2 + s.m.length / 3 * 4 : 0);
    return n;
  }
  const i16 = v => Math.max(-32768, Math.min(32767, Math.round(v)));
  const u16 = v => Math.max(0, Math.min(65535, Math.round(v)));
  const u8 = v => Math.max(0, Math.min(255, Math.round(v)));
  const i8 = v => Math.max(-128, Math.min(127, Math.round(v)));

  // s = { t, ack, me, c:[x,y], w:[{i, x, y, a, n, p, r, pr, body?:[x,y,...]}], fa:[id,x,y,v,...], fd:[id,...], m?:[id,x,y,...] 미니맵, x?:[[type, payload], ...] }
  function encodeSnap(s) {
    const tail = s.x && s.x.length ? enc.encode(JSON.stringify(s.x)) : new Uint8Array(0);
    const buf = new ArrayBuffer(size(s, tail)), d = new DataView(buf);
    let o = 0;
    d.setUint8(o, VERSION); o += 1;
    d.setFloat32(o, s.t, true); o += 4;
    d.setUint32(o, (s.ack || 0) >>> 0, true); o += 4;
    d.setUint16(o, u16(s.me), true); o += 2;
    d.setInt16(o, i16(s.c[0]), true); o += 2;
    d.setInt16(o, i16(s.c[1]), true); o += 2;
    d.setUint16(o, s.w.length, true); o += 2;
    for (const w of s.w) {
      d.setUint16(o, w.i, true); o += 2;
      d.setUint8(o, (w.body ? FULL : 0) | (w.pr ? PROTECT : 0)); o += 1;
      d.setInt16(o, i16(w.x * 4), true); o += 2;
      d.setInt16(o, i16(w.y * 4), true); o += 2;
      d.setInt16(o, i16(Math.atan2(Math.sin(w.a), Math.cos(w.a)) * 10000), true); o += 2;
      d.setUint16(o, u16(w.n), true); o += 2;
      d.setUint16(o, u16(w.p), true); o += 2;
      d.setUint8(o, u8(w.r * 8)); o += 1;
      if (w.body) {
        d.setUint16(o, w.body.length / 2, true); o += 2;
        for (const v of w.body) { d.setInt16(o, i16(v), true); o += 2; }
      }
    }
    d.setUint16(o, s.fa.length / 4, true); o += 2;
    for (let k = 0; k < s.fa.length; k += 4) {
      d.setUint32(o, s.fa[k], true); o += 4;
      d.setInt16(o, i16(s.fa[k + 1]), true); o += 2;
      d.setInt16(o, i16(s.fa[k + 2]), true); o += 2;
      d.setUint8(o, u8(s.fa[k + 3] * 10)); o += 1;
    }
    d.setUint16(o, s.fd.length, true); o += 2;
    for (const id of s.fd) { d.setUint32(o, id, true); o += 4; }
    d.setUint8(o, s.m ? 1 : 0); o += 1;
    if (s.m) {
      d.setUint16(o, s.m.length / 3, true); o += 2;
      for (let k = 0; k < s.m.length; k += 3) {
        d.setUint16(o, s.m[k], true); d.setInt8(o + 2, i8(s.m[k + 1] / MINI_Q)); d.setInt8(o + 3, i8(s.m[k + 2] / MINI_Q)); o += 4;
      }
    }
    d.setUint32(o, tail.length, true); o += 4;
    new Uint8Array(buf, o, tail.length).set(tail);
    return new Uint8Array(buf);
  }

  function decodeSnap(u8a) {
    const d = new DataView(u8a.buffer, u8a.byteOffset, u8a.byteLength);
    let o = 0;
    const ver = d.getUint8(o); o += 1;
    if (ver !== VERSION) throw new Error(`스냅샷 버전 불일치: ${ver}`);
    const s = { t: d.getFloat32(o, true), w: [], fa: [], fd: [] }; o += 4;
    s.ack = d.getUint32(o, true); o += 4;
    s.me = d.getUint16(o, true); o += 2;
    s.c = [d.getInt16(o, true), d.getInt16(o + 2, true)]; o += 4;
    const nw = d.getUint16(o, true); o += 2;
    for (let k = 0; k < nw; k++) {
      const w = { i: d.getUint16(o, true) }; o += 2;
      const fl = d.getUint8(o); o += 1;
      w.pr = !!(fl & PROTECT);
      w.x = d.getInt16(o, true) / 4; o += 2;
      w.y = d.getInt16(o, true) / 4; o += 2;
      w.a = d.getInt16(o, true) / 10000; o += 2;
      w.n = d.getUint16(o, true); o += 2;
      w.p = d.getUint16(o, true); o += 2;
      w.r = d.getUint8(o) / 8; o += 1;
      if (fl & FULL) {
        const np = d.getUint16(o, true); o += 2;
        w.body = new Array(np * 2);
        for (let j = 0; j < np * 2; j++) { w.body[j] = d.getInt16(o, true); o += 2; }
      }
      s.w.push(w);
    }
    const na = d.getUint16(o, true); o += 2;
    for (let k = 0; k < na; k++) {
      s.fa.push(d.getUint32(o, true), d.getInt16(o + 4, true), d.getInt16(o + 6, true), d.getUint8(o + 8) / 10); o += 9;
    }
    const nd = d.getUint16(o, true); o += 2;
    for (let k = 0; k < nd; k++) { s.fd.push(d.getUint32(o, true)); o += 4; }
    if (d.getUint8(o++)) {
      const nm = d.getUint16(o, true); o += 2;
      s.m = [];
      for (let k = 0; k < nm; k++) { s.m.push(d.getUint16(o, true), d.getInt8(o + 2) * MINI_Q, d.getInt8(o + 3) * MINI_Q); o += 4; }
    }
    const nt = d.getUint32(o, true); o += 4;
    s.x = nt ? JSON.parse(dec.decode(u8a.subarray(o, o + nt))) : [];
    return s;
  }

  return { encodeSnap, decodeSnap, VERSION, MINI_Q };
});
