"""정확도 점검: 같은 출발점을 ECMWF와 GFS 바람으로 각각 거슬러 가서 얼마나 어긋나는지 잰다. → verification.json"""
import datetime as D, json, os, sys
import numpy as np
import fields as F, path as P
from places import CITIES, HEIGHTS, bundle

CASES = [D.datetime(2026, m, d, h) for m in range(1, 13) for d, h in ((8, 0), (22, 12))]
PICK = ['서울', '부산', '제주']


def one(T, cache):
    base = T.replace(hour=T.hour // 12 * 12)
    w = {}
    for m in ('ec', 'gfs'):
        t, f, sp = F.series(m, base, T - D.timedelta(hours=48), T, cache, full=False, workers=12)
        w[m] = P.Wind(t[0], f, sp)
    out = []
    for c in PICK:
        for z, (_, p0) in enumerate(HEIGHTS):
            x = bundle(*CITIES[c])
            e, _ = P.follow(w['ec'], 48, x, np.full(len(x), float(p0)), -48, every=6)
            g, _ = P.follow(w['gfs'], 48, x, np.full(len(x), float(p0)), -48, every=6)
            for n in (2, 4, 8):
                mid = lambda a: a.mean(0) / np.linalg.norm(a.mean(0))
                em, gm = mid(e[n]), mid(g[n])
                r = np.quantile(P.km(e[n], em), .9)
                near = lambda a, b: float((P.km(a[:, None], b[None]).min(1) < 300).mean())
                out.append([T.isoformat(), c, z, n * 6, float(P.km(e[n, 12], g[n, 12])), float(P.km(em, gm)),
                            float(P.km(x[12], em)), float(r), near(g[n], e[n])])
    return out


if __name__ == '__main__':
    cache, part, of = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    rows = []
    for T in CASES[part::of]:
        rows += one(T, cache); print(T, flush=True)
    json.dump(rows, open(os.path.join(cache, f'part{part}.json'), 'w'))
