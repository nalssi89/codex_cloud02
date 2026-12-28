"""verify.py 결과 조각을 모아 화면에 쓰는 web/verification.json을 만든다.  python3 summary.py 저장폴더"""
import glob, json, os, sys
import numpy as np

rows = [r for f in sorted(glob.glob(os.path.join(sys.argv[1], 'part*.json'))) for r in json.load(open(f))]
out = {'cases': len({r[0] for r in rows}), 'cities': len({r[1] for r in rows}), 'n': len(rows), 'h': []}
for z in range(3):
    out['h'].append({})
    for h in (12, 24, 48):
        q = np.array([r[4:] for r in rows if r[2] == z and r[3] == h])
        out['h'][z][str(h)] = {'gap': round(float(np.median(q[:, 1]))), 'gap90': round(float(np.quantile(q[:, 1], .9))),
                               'far': round(float(np.median(q[:, 2]))), 'near300': round(float(q[:, 4].mean()), 3)}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'web', 'verification.json'), 'w'), separators=(',', ':'))
print(out)
