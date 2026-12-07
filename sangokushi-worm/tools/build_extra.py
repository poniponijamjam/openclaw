"""싱글플레이 전용 추가 장수 명단(data/generals_extra.csv)을 만든다.

기본 명단(data/generals.csv, 68명)의 2배인 136명을 더해 싱글플레이에서 장수가 3배(204명) 나오게 한다.
멀티 서버는 이 파일을 읽지 않는다.

- 능력치: build_stats.py와 같은 자체 등급표 방식(S~E 등급 -> 해시로 구간 안의 숫자). 외부 게임 수치가 아니다.
  등급은 정사·연의에서 알려진 활약을 바탕으로 한 주관적 평가다.
- 세력: 184~190년 무렵 게임 시작 세력에 속한 인물만 그 세력, 나머지는 재야(free).
- 거점: 세력 소속이면 그 군주의 거점 칸, 재야면 출신지(또는 주 활동지) 칸.
- 등장 연도: 게임 진행을 위한 대략값이다(정확한 사료상 출사 연도가 아님).

실행: python3 tools/build_extra.py  (sangokushi-worm 폴더에서)
"""
import csv, hashlib, pathlib

# id | 한글 | 한자 | 세력 | 재야일 때 거점(세력 소속이면 무시) | 등장 연도 | 등급(통솔 무력 지력 정치 매력)
ROWS = """
wangyun|왕윤|王允|han|5|184|CDAAB
dongcheng|동승|董承|han|5|190|CCCCC
caiyong|채옹|蔡邕|han|5|184|EEAAB
yangbiao|양표|楊彪|han|5|184|DEBAB
huangwan|황완|黃琬|han|5|184|CDBBB
zhangwen|장온|張溫|han|5|184|BCCBC
liuyu|유우|劉虞|han|9|184|CDBAA
bocai|파재|波才|yellow|5|184|BBDEC
zhangmancheng|장만성|張曼成|yellow|2|184|BBDED
peiyuanshao|배원소|裴元紹|yellow|5|184|DCEED
zhoucang|주창|周倉|yellow|5|184|CBDEC
guanhai|관해|管亥|yellow|6|184|CBEED
gongdu|공도|龔都|yellow|5|184|DCEED
heyi|하의|何儀|yellow|5|184|DCEED
liaohua|요화|廖化|yellow|2|184|BBCCC
zhangyan|장연|張燕|free|8|184|BBCCB
lijue|이각|李傕|dong|7|184|BBDDD
guosi|곽사|郭汜|dong|7|184|BBEDD
zhangji|장제|張濟|dong|7|184|BBDDC
fanchou|번조|樊稠|dong|7|184|BBDDD
niufu|우보|牛輔|dong|7|184|CCDDD
xurong|서영|徐榮|dong|7|184|ABCCC
huzhen|호진|胡軫|dong|7|184|CCDDD
lisu|이숙|李肅|dong|7|184|CCCDD
dongmin|동민|董旻|dong|7|184|DDDDD
caohong|조홍|曹洪|cao|5|184|BBDDC
caochun|조순|曹純|cao|5|190|BBCCC
caopi|조비|曹丕|cao|5|205|BCBAB
caozhang|조창|曹彰|cao|5|210|BACDC
caozhi|조식|曹植|cao|5|210|DDABB
caozhen|조진|曹真|cao|5|210|ABCCB
caoxiu|조휴|曹休|cao|5|205|BBCCC
lejin|악진|樂進|free|8|190|BADDC
lidian|이전|李典|free|5|190|BBBCB
yujin|우금|于禁|free|6|190|ABCCC
manchong|만총|滿寵|free|5|190|BCBBC
chengyu|정욱|程昱|free|5|190|BCSBC
liuye|유엽|劉曄|free|3|195|CDABC
zhongyao|종요|鍾繇|free|5|192|DDAAB
chenqun|진군|陳群|free|5|195|DEAAB
huaxin|화흠|華歆|free|6|195|DDABC
jiangji|장제|蔣濟|free|3|208|CDABC
zangba|장패|臧霸|free|6|190|BBCCC
haozhao|학소|郝昭|free|8|220|ABBCC
dengai|등애|鄧艾|free|2|230|SABBC
zhonghui|종회|鍾會|free|5|240|ACABC
guohuai|곽회|郭淮|free|8|210|ABBCC
simashi|사마사|司馬師|free|5|230|ABABB
simazhao|사마소|司馬昭|free|5|230|ABABB
zhugedan|제갈탄|諸葛誕|free|6|230|BCBBB
wangshuang|왕쌍|王雙|free|7|225|CADDD
xiahouba|하후패|夏侯霸|free|5|215|BBCCC
jianyong|간옹|簡雍|liu|9|184|DDBBB
mizhu|미축|糜竺|free|6|194|DDBAB
sunqian|손건|孫乾|free|6|194|DDBBB
mifang|미방|糜芳|free|6|194|DDDDD
guanping|관평|關平|free|2|200|BBCCC
masu|마속|馬謖|free|2|215|CCACC
maliang|마량|馬良|free|2|208|DDABA
yiji|이적|伊籍|free|5|208|DEBBB
jiangwan|장완|蔣琬|free|2|215|CDAAB
feiyi|비의|費禕|free|2|215|CDAAB
dongyun|동윤|董允|free|2|220|DDABB
wangping|왕평|王平|free|4|215|BBCDC
zhangyi|장익|張翼|free|4|215|BBCCC
mazhong|마충|馬忠|free|4|220|BBCCC
guanxing|관흥|關興|free|2|220|BBCCC
zhangbao_shu|장포|張苞|free|9|220|BBDDC
huangyueying|황월영|黃月英|free|2|207|DDACB
liushan|유선|劉禪|free|2|223|EEDCB
zhugezhan|제갈첨|諸葛瞻|free|4|245|CCBBB
huangquan|황권|黃權|liuyan|4|200|BCBBC
yanyan|엄안|嚴顏|liuyan|4|190|BBCCB
zhangren|장임|張任|liuyan|4|190|ABBCC
liuzhang|유장|劉璋|liuyan|4|194|DECCB
wuyi|오의|吳懿|liuyan|4|200|BBCCC
handang|한당|韓當|sun|9|184|BBCDC
zhuzhi|주치|朱治|sun|3|184|BCCBC
sunshangxiang|손상향|孫尚香|sun|3|195|CBCDB
zhutai|주태|周泰|free|3|195|BADDC
jiangqin|장흠|蔣欽|free|3|195|BBCCC
lingtong|능통|凌統|free|3|200|BACDC
xusheng|서성|徐盛|free|6|200|BBCCC
dingfeng|정봉|丁奉|free|3|210|BBCCC
zhanghong|장굉|張紘|free|6|195|DDABB
zhangzhao|장소|張昭|free|6|195|DDAAB
zhugejin|제갈근|諸葛瑾|free|6|200|CDABA
buzhi|보즐|步騭|free|6|205|CDBBB
kanze|감택|闞澤|free|3|205|DDABC
zhuhuan|주환|朱桓|free|3|210|ABCCC
panzhang|반장|潘璋|free|5|200|BBDDD
lvfan|여범|呂範|free|5|195|BCBBC
zhuran|주연|朱然|free|3|210|BBCCC
zhugeke|제갈각|諸葛恪|free|3|230|BCABB
daqiao|대교|大喬|free|3|195|EEDCA
xiaoqiao|소교|小喬|free|3|195|EEDCA
shenpei|심배|審配|yuan|8|190|BCBBC
fengji|봉기|逢紀|yuan|8|190|DDBCD
guotu|곽도|郭圖|yuan|8|190|DDBCD
xuyou|허유|許攸|yuan|8|190|DDACD
gaolan|고람|高覽|yuan|8|190|BBDDC
chunyuqiong|순우경|淳于瓊|yuan|8|190|CCDDD
quyi|국의|麴義|yuan|8|190|ABDDD
yuantan|원담|袁譚|yuan|8|195|CCDCC
yuanshang|원상|袁尚|yuan|8|200|CCDCB
gaogan|고간|高幹|yuan|8|195|CCCCC
qiaorui|교유|橋蕤|yuanshu|2|190|CCDDD
zhangxun|장훈|張勳|yuanshu|2|190|CCDDD
yanxiang|염상|閻象|yuanshu|2|190|DEBBC
gongsunyue|공손월|公孫越|gongsun|9|190|CCDDC
gongsunfan|공손범|公孫範|gongsun|9|190|CCDDC
zoudan|추단|鄒丹|gongsun|9|190|CCDDD
tianyu|전예|田豫|free|9|192|BBBBC
caimao|채모|蔡瑁|liubiao|2|190|BCCCD
kuailiang|괴량|蒯良|liubiao|2|190|DEABC
kuaiyue|괴월|蒯越|liubiao|2|190|DDABC
huangzu|황조|黃祖|liubiao|2|190|BCDDD
zhangyun|장윤|張允|liubiao|2|190|CCDDD
liuqi|유기|劉琦|liubiao|2|200|DDCCB
wenpin|문빙|文聘|liubiao|2|192|BBCCC
xingdaorong|형도영|邢道榮|free|2|200|DCEED
hansui|한수|韓遂|ma|7|184|BBBCC
chengyi|성의|成宜|ma|7|190|CCDDD
yanxing|염행|閻行|ma|7|190|BBDDD
pangde|방덕|龐德|ma|7|192|BADDC
madai|마대|馬岱|ma|7|200|BBCCC
caobao|조표|曹豹|tao|6|190|CCDDD
chendeng|진등|陳登|free|6|194|BCABB
chengui|진규|陳珪|free|6|190|DDABC
dailaidongzhu|대래동주|帶來洞主|nanman|1|220|CCDDD
shamoke|사마가|沙摩柯|free|2|210|BADEC
shixie|사섭|士燮|free|1|190|CDBAB
xushu|서서|徐庶|free|5|194|BCABB
caoang|조앙|曹昂|cao|5|190|CCCCB
xiahoushang|하후상|夏侯尚|free|5|205|BBCCC
chenlin|진림|陳琳|free|6|190|DDABC
"""
RANGE = {'S': (90, 99), 'A': (78, 89), 'B': (64, 77), 'C': (48, 63), 'D': (28, 47), 'E': (10, 27)}
STATS = ['leadership', 'war', 'intel', 'politics', 'charm']

def value(gid, stat, grade):
    lo, hi = RANGE[grade]
    h = int(hashlib.sha256(f'{gid}:{stat}'.encode()).hexdigest(), 16)
    return lo + h % (hi - lo + 1)

root = pathlib.Path(__file__).resolve().parent.parent / 'data'
base = list(csv.DictReader((root / 'generals.csv').open(encoding='utf-8')))
lord_home = {r['faction']: r['home'] for r in base if r['role'] == 'lord'}
base_ids = {r['id'] for r in base}
fields = list(base[0].keys())

rows, seen = [], set()
for line in ROWS.strip().splitlines():
    gid, ko, zh, fac, home, debut, grades = line.split('|')
    assert gid not in base_ids and gid not in seen, f'중복 id: {gid}'
    assert fac == 'free' or fac in lord_home, f'없는 세력: {fac}'
    assert len(grades) == 5 and all(g in RANGE for g in grades), gid
    seen.add(gid)
    r = {'id': gid, 'name_ko': ko, 'name_zh': zh, 'faction': fac, 'role': 'officer',
         'home': lord_home[fac] if fac != 'free' else home, 'debut_year': debut, 'stat_source': 'original_v1'}
    for stat, g in zip(STATS, grades):
        r[stat] = value(gid, stat, g)
    rows.append(r)

assert len(rows) == 2 * len(base), f'{len(rows)}명: 기본 {len(base)}명의 2배({2 * len(base)}명)여야 3배가 된다'
with (root / 'generals_extra.csv').open('w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
    w.writeheader(); w.writerows(rows)
print(f'{len(rows)}명 생성 -> {root / "generals_extra.csv"} (기본 {len(base)} + 추가 {len(rows)} = {len(base) + len(rows)}명)')
