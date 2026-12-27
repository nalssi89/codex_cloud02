"""검증용 과거 앙상블: 6일 간격 시작일, 2·5일 앞, 20개 멤버."""
import sys, os, datetime as dt
import numpy as np, pandas as pd
from ens import index, stem, fetch
from concurrent.futures import ThreadPoolExecutor
st = pd.read_csv(os.path.join(os.path.dirname(__file__), "stations.csv"))
la, lo = st.lat.values, st.lon.values
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
N = 20
def fields(k):
    b = 24 * k
    return [("tx", ("mx2t3",), b+6), ("tn", ("mn2t3",), b-3), ("td", ("2d",), b+6), ("t15", ("2t",), b+6),
            ("p0", ("tp",), b-9), ("p1", ("tp",), b+15)] + [(f"g{i}", ("10fg", "10fg3"), b+s) for i, s in enumerate((-3, 3, 6, 9))]
days = [dt.date(2024, 11, 20) + dt.timedelta(6*i) for i in range(114)]
part, of = int(sys.argv[2]), int(sys.argv[3])
for d in days[part::of]:
    s = d.strftime("%Y%m%d"); f = f"{out}/{s}.npz"
    if os.path.exists(f): continue
    F = {k: fields(k) for k in (2, 5)}
    steps = sorted({x[2] for v in F.values() for x in v})
    with ThreadPoolExecutor(8) as ex: ix = dict(zip(steps, ex.map(lambda q: index(s, 0, q), steps)))
    jobs = []
    for k, v in F.items():
        for n, ps, q in v:
            for m in range(1, N+1):
                for p in ps:
                    if (p, m) in ix[q]: jobs.append(((k, n, m), stem(s, 0, q)+".grib2", ix[q][(p, m)])); break
    try: r = fetch(jobs, la, lo, 20, 2)
    except Exception as e: print(s, "실패", repr(e)[:100], flush=True); continue
    a = {}
    for k, v in F.items():
        for n, _, _ in v:
            a[f"{n}_{k}"] = np.array([r.get((k, n, m), np.full(len(st), np.nan, "f4")) for m in range(1, N+1)])
    np.savez_compressed(f, **a); print(s, len(jobs), flush=True)
