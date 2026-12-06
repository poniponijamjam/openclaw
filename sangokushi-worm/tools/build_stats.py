"""자체 등급표로 data/generals.csv의 능력치를 생성한다.

능력치는 외부 게임(코에이 등) 수치를 옮긴 것이 아니라, 아래 GRADES 표의 등급을
이 프로젝트가 직접 매기고 정해진 공식으로 숫자로 바꾼 것이다.
등급은 정사·연의에서 널리 알려진 활약을 바탕으로 한 주관적 평가다.

실행: python3 tools/build_stats.py  (sangokushi-worm 폴더에서)
"""
import csv, hashlib, pathlib

# 등급 순서: 통솔 무력 지력 정치 매력
GRADES = {
 'hejin':'CDDCB','huangfusong':'SBBCB','zhujun':'ABBCC','luzhi':'ACAAA',
 'zhangjiao':'AESCS','zhangbao':'BCADB','zhangliang':'BBCDC',
 'dongzhuo':'AABED','huaxiong':'AADED','liru':'CEABD',
 'caocao':'SBSSS','xiahoudun':'AACBA','xiahouyuan':'AACCB','caoren':'AABCB',
 'liubei':'BBBBS','guanyu':'SSBCS','zhangfei':'ASDEC',
 'sunjian':'SABBA','chengpu':'AABCB','huanggai':'AABCB','sunce':'SSBBS','sunquan':'BCAAS',
 'yuanshao':'ABBBS','yanliang':'ASDEC','wenchou':'ASEEC','tianfeng':'BESAB','jushou':'ADSAB',
 'yuanshu':'CCCDB','jiling':'BADDC','gongsunzan':'AACCB','liubiao':'CDBAA','liuyan':'CDBAB',
 'mateng':'AACCA','machao':'ASCEB','taoqian':'CDCBB',
 'lvbu':'SSEED','gaoshun':'AACDC','chengong':'BCSBC','zhaoyun':'ASBCA','dianwei':'CSDEC',
 'xuchu':'CSDEC','zhangliao':'SABCB','xuhuang':'AABCB','zhanghe':'AABCC','guojia':'BESAA',
 'xunyu':'CESSS','xunyou':'BDSAB','jiaxu':'ADSBC','taishici':'ASCCB','zhouyu':'SBSAS',
 'lusu':'ACSSA','lvmeng':'AAABB','ganning':'ASCDC','huangzhong':'ASCCB','weiyan':'AACDD',
 'zhangxiu':'BACDC','zhanglu':'CDBAA','kongrong':'DEABA','simayi':'SCSSA','lusun':'SCSAA',
 'zhugeliang':'SDSSS','pangtong':'BDSBC','fazheng':'BDSBD','jiangwei':'AAABB',
 'menghuo':'BADDB',
 'zhurong':'BACDA','mengyou':'CBDDC','wutugu':'BSEEC',
}
RANGE = {'S':(90,99),'A':(78,89),'B':(64,77),'C':(48,63),'D':(28,47),'E':(10,27)}
STATS = ['leadership','war','intel','politics','charm']

def value(gid, stat, grade):
    lo, hi = RANGE[grade]
    h = int(hashlib.sha256(f'{gid}:{stat}'.encode()).hexdigest(), 16)
    return lo + h % (hi - lo + 1)

path = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'generals.csv'
rows = list(csv.DictReader(path.open(encoding='utf-8')))
missing = [r['id'] for r in rows if r['id'] not in GRADES]
assert not missing, f'등급 없음: {missing}'
for r in rows:
    for stat, grade in zip(STATS, GRADES[r['id']]):
        r[stat] = value(r['id'], stat, grade)
    r['stat_source'] = 'original_v1'
with path.open('w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator='\n')
    w.writeheader(); w.writerows(rows)
print(f'{len(rows)}명 생성 -> {path}')
