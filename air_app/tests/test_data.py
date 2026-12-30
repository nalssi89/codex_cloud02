"""만들어진 web/data가 앞뒤가 맞는지, 요약값을 원자료 없이 다시 계산해 확인한다."""
import base64, glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import path as P
from build import where
from places import CITIES, bundle

W = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'web', 'data')
I = json.load(open(W + '/index.json')); n = 0
for i, (c, la, lo) in enumerate(I['cities']):
    d = json.load(open(f'{W}/c{i}.json')); assert d['base'] == I['base'] and d['city'] == c
    x0 = bundle(*CITIES[c])
    for j in (j for h in d['j'] for j in h):
        a = np.frombuffer(base64.b64decode(j['d']), '<i2').reshape(5, 17, 25).astype(float)
        X = P.unit(a[0] / 100, a[1] / 50); p, t, q = a[2] / 10, a[3] / 10, a[4] / 100
        assert P.km(X[0], x0).max() < 2                                      # 끝점은 도시
        v = P.km(X[1:], X[:-1]) / 3; assert v.max() < 450, v.max()          # 시속 450km를 넘는 도약 없음
        assert 299 < p.min() and p.max() < 1050 and -75 < t.min() and t.max() < 50 and 0 <= q.min() and q.max() < 30
        assert sum(k for _, k in j['from2']) == sum(k for _, k in j['gfs2']) == sum(k for _, k in j['from1']) == 25
        assert abs(P.km(X[1:, j['m']], X[:-1, j['m']]).sum() - j['km']) < 25  # 이동 거리 재계산
        assert np.mean(where(X[16])[0] == j['from2'][0][0]) * 25 >= j['from2'][0][1] - 3
        n += 1
print('경로 묶음', n, '개 통과')
