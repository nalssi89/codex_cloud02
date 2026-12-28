"""한 번만 돌리는 준비 작업: 지명 격자(regions.npz)와 화면용 지형·해안선(web/map.json).
python3 geo.py countries-50m.json 지면고도.npy   (Natural Earth 50m, GFS 0.25도 지면고도 721x1440)"""
import base64, json, sys
import numpy as np

COUNTRY = {'Mongolia': '몽골', 'Kazakhstan': '카자흐스탄', 'North Korea': '북한', 'South Korea': '우리나라', 'Taiwan': '타이완', 'Vietnam': '베트남',
           'Philippines': '필리핀', 'India': '인도', 'Laos': '라오스', 'Thailand': '태국', 'Myanmar': '미얀마', 'Cambodia': '캄보디아', 'Nepal': '네팔'}
GROUP = {'중앙아시아': 'Uzbekistan Turkmenistan Kyrgyzstan Tajikistan', '남아시아': 'Pakistan Bangladesh Bhutan Afghanistan|Sri Lanka',
         '동남아시아': 'Malaysia Indonesia Brunei Singapore Timor-Leste', '서아시아': 'Iran Iraq Turkey Syria Georgia Armenia Azerbaijan|Saudi Arabia',
         '북아메리카': 'Canada|United States of America', '그린란드': 'Greenland'}
for ko, names in GROUP.items():
    for part in names.split('|'):
        for n in ([part] if ' of ' in part or part in ('Saudi Arabia', 'Sri Lanka') else part.split()):
            COUNTRY[n] = ko


def land(name, la, lo):
    if name == 'Russia':
        if lo > 180 or lo < 60: return '러시아 극동' if lo > 180 else '러시아 서부'
        if lo < 85: return '시베리아 서부'
        if lo < 110: return '시베리아 중부'
        if la < 49 or (lo > 141 and la < 55): return '연해주·사할린'
        return '시베리아 동부' if lo < 140 else '러시아 극동'
    if name == 'China':
        if lo >= 119 and la >= 39.5: return '중국 동북부'
        if lo >= 97 and la >= (41.8 if lo >= 113 else 40.5): return '중국 내몽골'
        if lo < 97 and la >= 35.5: return '중국 신장'
        if lo < 100: return '티베트고원'
        if lo < 110 and la >= 33: return '중국 북서부'
        if la >= 34: return '중국 북부'
        if lo < 106: return '중국 남서부'
        return '중국 중부' if la >= 27 else '중국 남부'
    if name == 'Japan': return '홋카이도' if la > 41.4 else '일본'
    return COUNTRY.get(name, '유럽' if la > 35 and (lo < 45 or lo > 340) else '먼 육지')


def sea(la, lo):
    if la > 66: return '북극해'
    if 117 <= lo < 126.8 and 34 <= la < 41.5: return '서해'
    if 126 <= lo < 129.6 and 33.2 <= la < 35.6 and la < 33.2 + (lo - 126) * .75 + 1.4: return '남해'
    if 117 <= lo < 131 and 25 <= la < 34: return '동중국해'
    if 127 <= lo < 142.2 and 34 <= la < 52: return '동해' if not (lo > 135.5 and la < 35.6) else '일본 남쪽 바다'
    if 104 <= lo < 121 and 0 <= la < 25: return '남중국해'
    if 135 <= lo < 164 and 50 <= la or 142 <= lo < 155 and 44 <= la < 50: return '오호츠크해' if lo < 157 else '베링해'
    if 157 <= lo < 205 and la >= 52: return '베링해'
    if 121 <= lo < 142 and 10 <= la < 35: return '일본 남쪽 바다' if la > 25 else '필리핀 동쪽 바다'
    if 142 <= lo < 250 and la > 0: return '북태평양'
    if 46 <= lo < 55 and 36 <= la < 48: return '카스피해'
    if 40 <= lo < 104 and la < 26: return '인도양'
    return '먼 바다'


def polygons(topo):
    s, t = topo['transform']['scale'], topo['transform']['translate']
    arcs = [np.cumsum(np.array(a, float), 0) * s + t for a in topo['arcs']]
    ring = lambda ids: np.concatenate([(arcs[i] if i >= 0 else arcs[~i][::-1])[(1 if n else 0):] for n, i in enumerate(ids)])
    for g in topo['objects']['countries']['geometries']:
        if g.get('type') not in ('Polygon', 'MultiPolygon'): continue
        for poly in ([g['arcs']] if g['type'] == 'Polygon' else g['arcs']):
            yield g['properties']['name'], [ring(r) for r in poly]


def inside(r, lo, la):
    x, y = r[:, 0], r[:, 1]; x2, y2 = np.roll(x, -1), np.roll(y, -1)
    c = np.zeros(lo.shape, bool)
    for a, b, a2, b2 in zip(x, y, x2, y2):
        if b != b2:
            c ^= ((b > la) != (b2 > la)) & (lo < (a2 - a) * (la - b) / (b2 - b) + a)
    return c


if __name__ == '__main__':
    polys = list(polygons(json.load(open(sys.argv[1]))))
    lat, lon = 90 - np.arange(201) / 2, np.arange(720) / 2
    LO, LA = np.meshgrid(np.where(lon >= 180, lon - 360, lon), lat)
    who = np.full(LO.shape, '', dtype='U40')
    for name, rings in polys:
        r = rings[0]; b = (LO >= r[:, 0].min()) & (LO <= r[:, 0].max()) & (LA >= r[:, 1].min()) & (LA <= r[:, 1].max())
        if not b.any(): continue
        m = inside(r, LO[b], LA[b])
        for hole in rings[1:]: m &= ~inside(hole, LO[b], LA[b])
        v = who[b]; v[m] = name; who[b] = v
    names, grid = [], np.zeros(LO.shape, 'u1')
    for j in range(201):
        for i in range(720):
            la, lo = lat[j], lon[i]
            n = land(who[j, i], la, lo) if who[j, i] else sea(la, lo)
            if n not in names: names.append(n)
            grid[j, i] = names.index(n)
    np.savez_compressed('regions.npz', grid=grid, names=np.array(names), land=who != '')
    # 화면용: 동경 20~200도, 남위 5~북위 85도
    z = np.load(sys.argv[2]); z = z[20:381, 80:801]
    q = np.sqrt(np.clip(z, 0, 6000) / 6000) * 255
    lines = []
    for name, rings in polys:
        for r in rings:
            r = r.copy(); r[:, 0] += 360 * (r[:, 0].mean() < -30)      # 고리째 옮겨 날짜변경선에서 찢어지지 않게
            if r[:, 0].max() < 18 or r[:, 0].min() > 202 or r[:, 1].max() < -6: continue
            if np.ptp(r[:, 0]) < .25 and np.ptp(r[:, 1]) < .25 and name != 'South Korea': continue
            k = np.round(r * 20).astype(int); k = k[np.r_[True, np.abs(np.diff(k, axis=0)).sum(1) > 1]]
            if len(k) > 2: lines.append(np.diff(k, axis=0, prepend=[[0, 0]]).ravel().tolist())
    json.dump({'lon0': 20, 'lat0': 85, 'nx': z.shape[1], 'ny': z.shape[0], 'h': base64.b64encode(np.round(q).astype('u1').tobytes()).decode(), 'land': lines},
              open('web/map.json', 'w'), separators=(',', ':'))
