// 절차적 SVG 초상 아이콘. 64x64, 외부 이미지 없음.
// 기본 유형은 능력치로 정하고(무장/책사/문관/군주/황건), 유명 인물은 연의의 묘사를 반영해 따로 지정한다.
(function () {
  const OVR = {
    guanyu:   { skin: '#a8452f', beard: 'long', head: 'green_hat' },   // 붉은 얼굴, 긴 수염
    zhangfei: { skin: '#8a6a4f', beard: 'bristle', brow: 'fierce' },   // 범 수염
    liubei:   { ears: true },                                          // 큰 귀
    xiahoudun:{ patch: true },                                         // 애꾸눈
    lvbu:     { head: 'pheasant', beard: 'none' },                     // 꿩 깃털 관
    zhugeliang:{ head: 'scarf', fan: true, beard: 'thin' },            // 윤건, 깃털부채
    huangzhong:{ beard: 'white_long', brow: 'white' },                 // 노장
    dongzhuo: { fat: true, beard: 'full' },
    zhangjiao:{ beard: 'long' },
    sunce: { beard: 'none' }, zhouyu: { beard: 'none' }, lusun: { beard: 'none' },
    machao: { beard: 'none', head: 'helm_silver' }, jiangwei: { beard: 'none' },
    zhaoyun: { beard: 'none', head: 'helm_silver' }, sunquan: { beard: 'full', eyes: 'green' },
    caocao: { beard: 'thin' }, simayi: { beard: 'thin' }, guojia: { beard: 'none' },
    dianwei: { beard: 'bristle', brow: 'fierce' }, xuchu: { fat: true, beard: 'none', brow: 'fierce' },
    taishici: { beard: 'short' }, ganning: { head: 'bandana' },
    menghuo: { head: 'nanman', skin: '#b98a5e', beard: 'full', brow: 'fierce' },  // 남만왕
    zhurong: { head: 'nanman', skin: '#c4936a', beard: 'none', female: true },    // 축융부인
    mengyou: { head: 'nanman', skin: '#b98a5e', beard: 'short' },
    wutugu:  { head: 'nanman', skin: '#8c6446', beard: 'bristle', brow: 'fierce', fat: true },  // 오과국왕
    // 싱글플레이 추가 명단의 여성 인물
    sunshangxiang: { beard: 'none', female: true }, daqiao: { beard: 'none', female: true },
    xiaoqiao: { beard: 'none', female: true }, huangyueying: { beard: 'none', female: true },
    zhoucang: { skin: '#8a6a4f', beard: 'full' }, pangde: { beard: 'full', brow: 'fierce' }
  };
  const SKIN = ['#e8c39e', '#deb48c', '#d3a47c', '#e2bb93'];
  const hash = s => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return h >>> 0; };
  const shade = (hex, f) => {
    const n = parseInt(hex.slice(1), 16), r = n >> 16, g = (n >> 8) & 255, b = n & 255;
    const m = v => Math.max(0, Math.min(255, Math.round(f < 0 ? v * (1 + f) : v + (255 - v) * f)));
    return '#' + ((1 << 24) + (m(r) << 16) + (m(g) << 8) + m(b)).toString(16).slice(1);
  };
  function kind(g) {
    if (g.faction === 'yellow') return 'rebel';
    if (g.role === 'lord') return 'lord';
    if (g.war >= 85 && g.war >= g.intel) return 'warrior';
    if (g.intel >= 85) return 'strategist';
    return 'official';
  }

  function svg(g, fac) {
    const h = hash(g.id), o = OVR[g.id] || {}, k = kind(g);
    const skin = o.skin || SKIN[h % SKIN.length];
    const fw = o.fat ? 15 : 12 + (h >> 3) % 2;           // 얼굴 너비
    const hair = '#1d1714', dark = shade(fac, -0.45), lite = shade(fac, 0.35);
    const beard = o.beard || (k === 'warrior' ? ['short', 'full', 'bristle'][h % 3] : k === 'official' ? 'thin' : ['thin', 'long', 'short'][h % 3]);
    const head = o.head || { warrior: 'helm', lord: 'crown', strategist: 'scholar', official: 'scholar', rebel: 'turban' }[k];
    const bc = beard.startsWith('white') ? '#e9e4da' : hair;
    let s = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">`;
    s += `<defs><clipPath id="c${h}"><circle cx="32" cy="32" r="30"/></clipPath></defs>`;
    s += `<circle cx="32" cy="32" r="31" fill="${dark}"/><circle cx="32" cy="32" r="29" fill="${fac}"/>`;
    s += `<g clip-path="url(#c${h})">`;
    // 몸: 무장은 갑옷 비늘, 나머지는 겹친 깃의 포
    if (k === 'warrior') {
      s += `<path d="M6 64 Q8 46 32 44 Q56 46 58 64Z" fill="#4a4038"/>`;
      for (let y = 50; y < 64; y += 5) s += `<path d="M10 ${y} H54" stroke="${shade('#4a4038', 0.3)}" stroke-width="1.4"/>`;
      s += `<path d="M14 50 Q32 56 50 50" stroke="${fac}" stroke-width="3" fill="none"/>`;
    } else {
      s += `<path d="M6 64 Q8 46 32 44 Q56 46 58 64Z" fill="${k === 'lord' ? '#6b2a1f' : dark}"/>`;
      s += `<path d="M24 45 L32 58 L40 45" stroke="#efe4cf" stroke-width="2.4" fill="none"/>`;
    }
    s += `<rect x="28" y="38" width="8" height="8" fill="${shade(skin, -0.12)}"/>`;
    if (o.ears) s += `<ellipse cx="${32 - fw - 1}" cy="31" rx="3.4" ry="6" fill="${skin}"/><ellipse cx="${32 + fw + 1}" cy="31" rx="3.4" ry="6" fill="${skin}"/>`;
    if (o.female) s += `<path d="M${32 - fw - 3} 24 Q${32 - fw - 6} 50 ${32 - fw + 1} 58 L${32 + fw - 1} 58 Q${32 + fw + 6} 50 ${32 + fw + 3} 24 Q32 8 ${32 - fw - 3} 24Z" fill="${hair}"/>`;
    s += `<ellipse cx="32" cy="30" rx="${fw}" ry="${o.fat ? 14 : 13}" fill="${skin}"/>`;
    // 눈썹과 눈
    const by = 25, brow = o.brow === 'white' ? '#e9e4da' : hair, tilt = o.brow === 'fierce' || k === 'warrior' ? 3 : 1;
    s += `<path d="M${25 - 1} ${by - tilt} L29 ${by + 1} M35 ${by + 1} L${40 + 1} ${by - tilt}" stroke="${brow}" stroke-width="${o.brow === 'fierce' ? 2.6 : 1.8}" stroke-linecap="round"/>`;
    const ec = o.eyes === 'green' ? '#2d6b45' : '#1d1714';
    s += o.patch ? `<path d="M22 22 L42 33" stroke="#1d1714" stroke-width="1.5"/><ellipse cx="26.5" cy="28.5" rx="3.6" ry="3" fill="#1d1714"/>`
                 : `<ellipse cx="27" cy="29" rx="1.7" ry="${k === 'strategist' ? 1 : 1.5}" fill="${ec}"/>`;
    s += `<ellipse cx="37" cy="29" rx="1.7" ry="${k === 'strategist' ? 1 : 1.5}" fill="${ec}"/>`;
    if (o.female) s += `<path d="M30 36 Q32 38 34 36 Q32 37 30 36Z" fill="#b8322a" stroke="#b8322a" stroke-width="1.2"/>`; else
    s += `<path d="M30 36 Q32 37 34 36" stroke="${shade(skin, -0.4)}" stroke-width="1.3" fill="none"/>`;
    // 수염
    if (beard === 'long' || beard === 'white_long') s += `<path d="M24 34 Q32 40 40 34 Q40 50 32 60 Q24 50 24 34Z" fill="${bc}"/><path d="M27 33 Q32 31 37 33" stroke="${bc}" stroke-width="2" fill="none"/>`;
    else if (beard === 'full') s += `<path d="M${32 - fw} 30 Q${32 - fw} 46 32 47 Q${32 + fw} 46 ${32 + fw} 30 Q36 40 32 39 Q28 40 ${32 - fw} 30Z" fill="${bc}"/>`;
    else if (beard === 'bristle') { s += `<path d="M${32 - fw} 31 Q32 50 ${32 + fw} 31 Q36 41 32 40 Q28 41 ${32 - fw} 31Z" fill="${bc}"/>`; for (let i = -3; i <= 3; i++) s += `<path d="M${32 + i * 3} 42 L${32 + i * 4.5} 49" stroke="${bc}" stroke-width="1.6"/>`; }
    else if (beard === 'short') s += `<path d="M27 37 Q32 44 37 37 Q32 40 27 37Z" fill="${bc}"/><path d="M28 34 Q32 32.5 36 34" stroke="${bc}" stroke-width="1.6" fill="none"/>`;
    else if (beard === 'thin') s += `<path d="M28 34 Q32 32.5 36 34" stroke="${bc}" stroke-width="1.4" fill="none"/><path d="M32 39 L32 47" stroke="${bc}" stroke-width="2" stroke-linecap="round"/>`;
    // 머리 장식
    const top = 30 - (o.fat ? 14 : 13);
    if (head === 'helm' || head === 'helm_silver') {
      const m = head === 'helm_silver' ? '#c9ccd1' : '#6d6258';
      s += `<path d="M${32 - fw - 3} 27 Q${32 - fw - 2} ${top - 4} 32 ${top - 5} Q${32 + fw + 2} ${top - 4} ${32 + fw + 3} 27 L${32 + fw} 24 Q32 ${top + 4} ${32 - fw} 24Z" fill="${m}"/>`;
      s += `<path d="M32 ${top - 5} L32 ${top - 13}" stroke="${m}" stroke-width="2"/><path d="M32 ${top - 13} Q${38 + h % 5} ${top - 18} ${44} ${top - 9}" stroke="${shade(fac, 0.1)}" stroke-width="4" fill="none" stroke-linecap="round"/>`;
    } else if (head === 'crown') {
      s += `<path d="M${32 - fw + 1} 22 Q32 ${top - 2} ${32 + fw - 1} 22 Z" fill="${hair}"/>`;
      s += `<rect x="20" y="${top - 6}" width="24" height="4" rx="1" fill="#1d1714"/><rect x="28" y="${top - 3}" width="8" height="6" fill="#d8b05a"/>`;
      for (let i = 0; i < 5; i++) s += `<path d="M${21 + i * 5.5} ${top - 2} V${top + 5}" stroke="#d8b05a" stroke-width="1.2"/><circle cx="${21 + i * 5.5}" cy="${top + 6}" r="1.2" fill="#c8362b"/>`;
    } else if (head === 'scholar') {
      s += `<path d="M${32 - fw + 1} 22 Q32 ${top - 2} ${32 + fw - 1} 22 Z" fill="${hair}"/>`;
      s += `<path d="M27 ${top + 1} L28 ${top - 8} H36 L37 ${top + 1}Z" fill="#1d1714"/><path d="M24 ${top - 3} H40" stroke="#1d1714" stroke-width="1.6"/>`;
    } else if (head === 'scarf') {
      s += `<path d="M${32 - fw - 1} 24 Q32 ${top - 9} ${32 + fw + 1} 24 Q32 ${top + 2} ${32 - fw - 1} 24Z" fill="#3b5470"/><path d="M${32 + fw} 22 Q${32 + fw + 8} 26 ${32 + fw + 6} 38" stroke="#3b5470" stroke-width="3" fill="none"/>`;
    } else if (head === 'green_hat') {
      s += `<path d="M${32 - fw - 1} 24 Q32 ${top - 9} ${32 + fw + 1} 24 Q32 ${top + 2} ${32 - fw - 1} 24Z" fill="#2f7d4a"/><circle cx="32" cy="${top - 2}" r="2.2" fill="#d8b05a"/>`;
    } else if (head === 'turban' || head === 'bandana') {
      const tc = head === 'turban' ? '#f0cc2e' : '#c8362b';
      s += `<path d="M${32 - fw - 1} 25 Q32 ${top - 6} ${32 + fw + 1} 25 L${32 + fw} 21 Q32 ${top} ${32 - fw} 21Z" fill="${tc}"/><path d="M${32 - fw} 22 L${32 - fw - 7} 30 M${32 - fw} 23 L${32 - fw - 5} 33" stroke="${tc}" stroke-width="2.4" stroke-linecap="round"/>`;
    } else if (head === 'pheasant') {
      s += `<path d="M${32 - fw - 2} 26 Q32 ${top - 6} ${32 + fw + 2} 26 L${32 + fw} 23 Q32 ${top + 2} ${32 - fw} 23Z" fill="#d8b05a"/>`;
      s += `<path d="M28 ${top - 2} Q14 ${top - 18} 4 ${top - 6}" stroke="#7a2a20" stroke-width="2.6" fill="none"/><path d="M36 ${top - 2} Q50 ${top - 18} 60 ${top - 6}" stroke="#7a2a20" stroke-width="2.6" fill="none"/><circle cx="32" cy="${top - 2}" r="3" fill="#c8362b"/>`;
    }
    else if (head === 'nanman') {
      s += `<path d="M${32 - fw - 1} 24 Q32 ${top - 4} ${32 + fw + 1} 24 L${32 + fw} 20 Q32 ${top + 1} ${32 - fw} 20Z" fill="#c8362b"/>`;
      for (let i = -2; i <= 2; i++) s += `<path d="M${32 + i * 5} ${top + 1} L${32 + i * 8} ${top - 12}" stroke="${i % 2 ? '#d8b05a' : '#2f7d4a'}" stroke-width="3" stroke-linecap="round"/>`;
      s += `<circle cx="${32 - fw - 1}" cy="33" r="2" fill="#d8b05a"/><circle cx="${32 + fw + 1}" cy="33" r="2" fill="#d8b05a"/>`;
    }
    if (o.fan) s += `<g transform="rotate(-20 12 50)"><path d="M12 62 L4 44 Q12 36 20 44Z" fill="#efe4cf" stroke="#b9ac94" stroke-width="1"/><path d="M12 62 V44 M12 62 L8 45 M12 62 L16 45" stroke="#b9ac94" stroke-width=".8"/></g>`;
    s += `</g></svg>`;
    return s;
  }

  const cache = new Map();
  function image(g, fac) {
    const key = g.id + '|' + g.role + '|' + fac;
    let im = cache.get(key);
    if (!im) { im = new Image(); im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg(g, fac)); cache.set(key, im); }
    return im.complete && im.naturalWidth ? im : null;
  }
  window.Portrait = { svg, image, kind };
})();
