"""최신 예보로 도시별 공기 경로를 계산해 web/data/*.json을 만든다.  python3 build.py 저장폴더 [출력폴더]"""
import base64, datetime as D, json, os, sys, time
import numpy as np
import fields as F, path as P
from places import CITIES, HEIGHTS, bundle

BACK, AHEAD = 48, 60
Z = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'regions.npz'))


def where(x):
    la, lo = P.latlon(x)
    j = np.clip(np.round((90 - la) * 2).astype(int), 0, 200); i = np.round(lo * 2).astype(int) % 720
    return Z['names'][Z['grid'][j, i]], Z['land'][j, i]


def share(names):
    n, c = np.unique(names, return_counts=True)
    return [[str(n[k]), int(c[k])] for k in np.lexsort((n, -c))]


def height(p):
    return 44.33 * (1 - (p / 1013.25) ** .1903)       # 표준대기 기준 km


def pack(a):
    return base64.b64encode(np.round(a).astype('<i2').tobytes()).decode()


def journey(X, Pr, G, T, Q):
    """한 도시·높이·도착 시각의 25개 경로(17개 시각)를 요약한다."""
    names, dry = zip(*(where(x) for x in X))
    s2 = share(names[16])
    # 대표 경로: 가장 많은 공기가 온 지역의 경로 가운데 다른 경로들과 가장 가까운 것
    apart = P.km(X[:, :, None], X[:, None]).mean((0, 2))
    apart[names[16] != s2[0][0]] = np.inf
    m = int(apart.argmin())
    la, lo = P.latlon(X); ga, go = P.latlon(G)
    gmid = [G[n].mean(0) / np.linalg.norm(G[n].mean(0)) for n in (8, 16)]
    emid = [X[n].mean(0) / np.linalg.norm(X[n].mean(0)) for n in (8, 16)]
    return {'m': m, 'd': pack(np.stack([la * 100, lo * 50, Pr * 10, T * 10, Q * 100])),
            'g': pack(np.stack([ga[:, 12] * 100, go[:, 12] * 50])),
            'from1': share(names[8]), 'from2': s2, 'gfs2': share(where(G[16])[0]),
            'gap': [round(float(P.km(a, b))) for a, b in zip(emid, gmid)],
            'km': round(float(P.km(X[1:, m], X[:-1, m]).sum())),
            'sea': [int(not dry[n][m]) for n in range(len(X))],
            'z': [round(float(v), 2) for v in height(Pr[:, m])]}


def main(cache, out, now=None):
    t = time.time()
    now = now or D.datetime.now(D.timezone.utc).replace(tzinfo=None)
    first = now.replace(hour=now.hour // 6 * 6, minute=0, second=0, microsecond=0)
    base = F.latest_cycle(now, first + D.timedelta(hours=AHEAD))
    start, end = first - D.timedelta(hours=BACK), first + D.timedelta(hours=AHEAD)
    ec = P.Wind(*F.series('ec', base, start, end, cache))
    gfs = P.Wind(*F.series('gfs', base, start, end, cache))
    print('자료', base, round(time.time() - t), '초', flush=True)
    os.makedirs(out, exist_ok=True)
    arrive = [first + D.timedelta(hours=6 * k) for k in range(AHEAD // 6 + 1)]
    new = {f'c{i}.json': {'city': c, 'base': base.isoformat() + 'Z', 'j': [[] for _ in HEIGHTS]} for i, c in enumerate(CITIES)}
    x0 = np.concatenate([bundle(*v) for v in CITIES.values() for _ in HEIGHTS])
    p0 = np.tile(np.repeat([float(p) for _, p in HEIGHTS], 25), len(CITIES))
    for k in range(len(arrive)):                      # 도착 시각마다 모든 도시와 높이를 한꺼번에
        h = BACK + 6 * k
        X, Pr = P.follow(ec, h, x0, p0, -BACK)
        G, _ = P.follow(gfs, h, x0, p0, -BACK)
        V = np.stack([ec.at(h - 3 * n, X[n], Pr[n]) for n in range(len(X))])
        for n in range(len(CITIES) * len(HEIGHTS)):
            s = slice(25 * n, 25 * n + 25)
            new[f'c{n // len(HEIGHTS)}.json']['j'][n % len(HEIGHTS)].append(
                journey(X[:, s], Pr[:, s], G[:, s], V[:, 3, s], V[:, 4, s]))
    new['index.json'] = {'base': base.isoformat() + 'Z', 'made': now.replace(microsecond=0).isoformat() + 'Z', 'arrive': [a.isoformat() + 'Z' for a in arrive],
                         'cities': [[c, *v] for c, v in CITIES.items()],
                         'heights': [[n, p, round(float(height(p)), 1)] for n, p in HEIGHTS]}
    for name, d in new.items():                       # 전부 계산된 뒤에만 바꾸고, 목록은 맨 마지막에 바꾼다
        s = json.dumps(d, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        with open(os.path.join(out, name + '.tmp'), 'w') as f: f.write(s)
    for name in new: os.replace(os.path.join(out, name + '.tmp'), os.path.join(out, name))
    print('완료', round(time.time() - t), '초')


if __name__ == '__main__':
    here = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(sys.argv[1], exist_ok=True)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, 'web', 'data'))
