"""과거 앙상블 + ASOS로 2~4번 항목을 채점하고, 운영용 보정값을 저장한다."""
import sys, glob, os, json, datetime as dt
import numpy as np, pandas as pd
from core import *
hc, cache, out = sys.argv[1:4]
o = pd.read_pickle(cache); st = pd.read_csv("stations.csv").stn.values
days = pd.date_range(o.date.min(), o.date.max())
O = {c: o.pivot(index="date", columns="stn", values=c).reindex(index=days, columns=st).values.copy() for c in ("tmax","tmin","gust","rain","snow","rh","rhmin")}
O["gust"][O["gust"] <= 0] = np.nan
def erh(x):   # 실효습도 (r=0.7, 최근 5일)
    w = 0.3 * 0.7 ** np.arange(5); y = np.full_like(x, np.nan)
    y[4:] = sum(w[i] * x[4-i:len(x)-i] for i in range(5)) / w.sum(); return y
O["erh"] = erh(O["rh"]); O["feel"] = feels(O["tmax"], O["rhmin"])
di = {d: i for i, d in enumerate(days)}; doy = days.dayofyear.values; yr = days.year.values
T = []; M = {k: [] for k in ("tmax","tmin","gust","rain","rhmin")}
for f in sorted(glob.glob(hc + "/*.npz")):
    z = np.load(f); d0 = pd.Timestamp(os.path.basename(f)[:8])
    for k in (2, 5):
        t = d0 + pd.Timedelta(days=k)
        if t not in di: continue
        v = members_to_vars({n: z[f"{n}_{k}"] for n in ("tx","tn","td","t15","p0","p1","g0","g1","g2","g3")})
        T.append((di[d0], di[t], k)); [M[c].append(v[c]) for c in M]
T = np.array(T); M = {c: np.stack(x).astype(float) for c, x in M.items()}   # 사례×멤버×지점
ti, k = T[:, 1], T[:, 2]; Y = yr[ti]; mon = days.month.values[ti]; N, E, S = M["tmax"].shape
Yk = np.where(ti < di[pd.Timestamp("2025-09-01")] if pd.Timestamp("2025-09-01") in di else 0, 0, 1)
obs = {c: x[ti] for c, x in O.items()}
X = np.c_[np.ones(N), np.cos(2*np.pi*doy[ti]/365), np.sin(2*np.pi*doy[ti]/365)]
def fit(tr):
    """지점별 보정값: 기온은 계절에 따라 변하는 차이, 바람·습도는 평균과 폭, 비는 지점 비율."""
    c = {}
    for v in ("tmax", "tmin"):
        d = obs[v] - np.nanmean(M[v], 1); b = np.zeros((3, S))
        for s in range(S):
            g = tr & np.isfinite(d[:, s]); A = X[g]; b[:, s] = np.linalg.solve(A.T@A + np.diag([0, 3., 3.]), A.T@d[g, s])
        c[v] = b
    for v in ("gust", "rhmin"):
        ob, m = obs[v][tr], M[v][tr]
        c[v] = np.stack([np.nanmean(m, (0,1)), np.nanstd(m, (0,1)), np.nanmean(ob, 0), np.nanstd(ob, 0)])
    n0 = 60.
    c["rain"] = (np.nansum(obs["rain"][tr], 0) + n0) / (np.nansum(np.nanmean(M["rain"][tr], 1), 0) + n0)
    # 체감온도는 기온·습도를 따로 보정해도 남는 차이를 더운 달(5~9월)에서 한 번 더 맞춘다
    w_ = tr & np.isin(mon, WARM); tx = M["tmax"][w_] + (X[w_] @ c["tmax"])[:, None]; a, b, p, q = c["rhmin"]
    fl = feels(tx, np.clip(p + (M["rhmin"][w_] - a) * q / b, 1, 100)); c["feel"] = np.nanmean(obs["feel"][w_] - fl.mean(1), 0)
    a = np.nanmean(obs["rh"][tr] - obs["rhmin"][tr], 0); c["rhd"] = a
    return c
def apply(c, ix):
    v = {}
    for n in ("tmax", "tmin"): v[n] = M[n][ix] + (X[ix] @ c[n])[:, None]
    for n in ("gust", "rhmin"):
        a, b, p, q = c[n]; v[n] = np.maximum(p + (M[n][ix] - a) * q / b, 1)
    v["rhmin"] = np.minimum(v["rhmin"], 100); v["rain"] = M["rain"][ix] * c["rain"]
    tm = (v["tmax"] + v["tmin"]) / 2
    v["snow"] = v["rain"] * np.clip((2.0 - tm) / 2, 0, 1); v["feel"] = feels(v["tmax"], v["rhmin"]) + c["feel"]
    r = np.minimum(v["rhmin"] + c["rhd"], 100)      # 일평균 습도 근사
    # 시작 전 관측 + 중간 날은 그 앙상블의 목표일 값으로 채운다
    w = 0.3 * .7 ** np.arange(5) / (0.3 * .7 ** np.arange(5)).sum(); e = np.zeros_like(r); have = np.zeros(r.shape)
    for q in range(5):
        for j, i in enumerate(np.flatnonzero(ix)):
            tq = T[i, 1] - q
            val = O["rh"][tq] if tq < T[i, 0] else r[j]
            val = np.where(np.isfinite(val), val, r[j]); e[j] += w[q] * val
    v["erh"] = e; return v
def clim(v, i, s, skip):
    """같은 지점, 앞뒤 15일, 1996~2025년, 채점 연도 제외."""
    dd = np.abs((doy - doy[i] + 182) % 365 - 182)
    g = (dd <= 15) & (yr >= 1996) & (yr <= 2025) & (np.abs(yr - skip) >= 1)
    return O[v][g] if s is None else O[v][g, s]
def auc(x, y):
    g = np.isfinite(x); x, y = x[g], y[g]; r = pd.Series(x).rank().values; n1 = y.sum(); n0 = len(y) - n1
    return (r[y].sum() - n1*(n1+1)/2) / (n1*n0) if n1 and n0 else np.nan
folds = np.unique(Yk); P0 = {}; PC = {}; EV = {}; IDX = {v: np.full((N, S), np.nan) for v in ("tmax","tmin","gust","rain")}; EX = {v: np.zeros((N, S), bool) for v in IDX}
for i_ in IMPACTS: P0[i_] = np.full((N, S), np.nan); PC[i_] = P0[i_].copy(); EV[i_] = P0[i_].copy()
for f in folds:
    ix = Yk == f; V = apply(fit(~ix), ix)
    for j, i in enumerate(np.flatnonzero(ix)):
        C = {v: clim(v, ti[i], None, Y[i]) for v in ("tmax","tmin","gust","rain","snow","erh","feel")}
        for v in IDX:
            for s in range(S):
                c = C[v][:, s]; IDX[v][i, s] = efi(V[v][j, :, s], c)
                th = np.nanquantile(c, .05 if v == "tmin" else .95)
                EX[v][i, s] = obs[v][i, s] < th if v == "tmin" else obs[v][i, s] > th
        for q, (_, _, fn, months, _, _) in IMPACTS.items():
            if mon[i] not in months: continue
            P0[q][i] = fn({a: b[j] for a, b in V.items()}).mean(0); PC[q][i] = fn(C).mean(0)
            need = {a: b[i] for a, b in obs.items()}; e = fn(need).astype(float)
            e[~np.isfinite(need["gust"])] = np.nan if q in ("wind", "work") else e[~np.isfinite(need["gust"])]
            EV[q][i] = e
res = {"n_init": int(len(np.unique(T[:, 0]))), "period": [str(days[ti.min()].date()), str(days[ti.max()].date())], "auc": {}, "impacts": {}, "folds": "2025-09-01 앞뒤 두 기간 교차검증"}
for v in IDX:
    for L in (2, 5):
        g = k == L; x = IDX[v][g].ravel() * (-1 if v == "tmin" else 1); y = EX[v][g].ravel() & np.isfinite(obs[v][g].ravel())
        res["auc"][f"{v}_{L}"] = {"auc": round(float(auc(x, y)), 3), "events": int(y.sum())}
rng = np.random.default_rng(1); W = {}; bins = np.array([0, .05, .15, .3, .5, .7, .9, 1.0001]); num = den = 0.
for q in IMPACTS:
    g = np.isfinite(EV[q]) & np.isfinite(P0[q]); y, a, c = EV[q], P0[q], PC[q]; pr = np.full((N, S), np.nan)
    def w(tr): d = (a - c)[tr]; return float(np.clip((d * (y - c)[tr]).sum() / max((d*d).sum(), 1e-9), 0, 1))
    for f in folds:
        b = (Yk == f)[:, None] & g; pr[b] = c[b] + w((Yk != f)[:, None] & g) * (a - c)[b]
    W[q] = w(g); r = {"events": int(y[g].sum()), "n": int(g.sum()), "weight": round(W[q], 3)}
    if r["events"] >= 30:
        s1 = np.where(g, (pr - y)**2, 0).sum(1); s0 = np.where(g, (c - y)**2, 0).sum(1)
        ini, inv = np.unique(T[:, 0], return_inverse=True); B1 = np.bincount(inv, s1); B0 = np.bincount(inv, s0)
        r["bss"] = round(float(1 - B1.sum()/B0.sum()), 3)
        z = rng.integers(0, len(ini), (3000, len(ini))); r["ci"] = [round(float(x), 3) for x in np.percentile(1 - B1[z].sum(1)/np.maximum(B0[z].sum(1), 1e-9), [2.5, 97.5])]
        rel = []
        for l, h in zip(bins[:-1], bins[1:]):
            m = g & (pr >= l) & (pr < h)
            if m.sum(): pf, of = float(pr[m].mean()), float(y[m].mean()); rel.append([round(pf, 3), round(of, 3), int(m.sum())]); num += m.sum()*abs(pf-of); den += m.sum()
        r["reliability"] = rel
    res["impacts"][q] = r
res["reliability_error"] = round(num/den, 4) if den else None
ok = [r for r in res["impacts"].values() if "bss" in r]
res["score"] = {"2": round(float(np.clip((np.mean([a["auc"] for a in res["auc"].values()]) - .5)/.4, 0, 1)), 3),
  "3": round(np.mean([r["ci"][0] > 0 for r in ok]), 3), "4": round(float(np.clip((.10 - res["reliability_error"])/.07, 0, 1)), 3)}
json.dump(res, open(f"{out}/verification.json", "w"), ensure_ascii=False, indent=1)
c = fit(np.ones(N, bool)); np.savez_compressed(f"{out}/calibration.npz", **c, w=np.array([W[q] for q in IMPACTS]))
np.savez_compressed("/tmp/w/v.npz", **{"P_"+q: P0[q] for q in IMPACTS}, **{"E_"+q: EV[q] for q in IMPACTS})
for a, b in res["auc"].items(): print(a, b)
for a, b in res["impacts"].items(): print(a, {x: y for x, y in b.items()})
print(res["reliability_error"], res["score"], N)
