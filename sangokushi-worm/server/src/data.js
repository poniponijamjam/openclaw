'use strict';
// data/generals.csv(싱글플레이와 같은 파일)를 읽어 장수 목록으로 만든다.
const fs = require('fs');
const path = require('path');

const CSV = path.join(__dirname, '..', '..', 'data', 'generals.csv');
const NUM = ['leadership', 'war', 'intel', 'politics', 'charm', 'debut_year', 'home'];

function loadRoster(file = CSV) {
  const lines = fs.readFileSync(file, 'utf8').trim().split(/\r?\n/);
  const head = lines[0].split(',');
  return lines.slice(1).map(l => {
    const v = l.split(','), o = {};
    head.forEach((k, i) => { o[k] = v[i]; });
    for (const k of NUM) o[k] = Number(o[k]);
    return o;
  });
}

module.exports = { loadRoster, CSV };
