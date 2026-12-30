"""가뭄 확률과 다음 달 기온 예보를 과거에 그대로 적용해 채점하고 verification.json에 남긴다."""
import json, sys, warnings
from multiprocessing import Pool
from pathlib import Path

import numpy as np, pandas as pd

import drought as D, temp as T

HERE = Path(__file__).parent
YEARS = range(1991, 2027)
rng = np.random.default_rng(0)


def ci(e, num, den, n=2000):
    """연도 단위 재표집 95% 구간. e는 연도별 합."""
    v = e.values[rng.integers(0, len(e), (n, len(e)))].sum(1)
    i, j = e.columns.get_loc(num), e.columns.get_loc(den)
    return [round(float(x), 3) for x in np.percentile(1 - v[:, i] / v[:, j], [2.5, 97.5])]


def drought_cases(a):
    """한 발표일의 세 선행시간. 검증 해는 기준과 시나리오에서 모두 뺀다."""
    y, m, d = a
    first = pd.Timestamp(y, m, 1)
    day = first + pd.offsets.MonthEnd(0) if d == 31 else pd.Timestamp(y, m, d)
    out = []
    for k in (1, 2, 3):
        end = D.month_end(day, k)
        if end > R.t1:
            continue
        obs = R.total(D.window(end), end)
        ys = [q for q in YEARS if q not in {end.year, D.window(end).year, day.year}]
        th = D.threshold(D.climatology(R, end, [q for q in ys if q <= 2020]))
        tot = R.total(D.window(end), day) + D.scenarios(R, day, end, ys)
        n = (~np.isnan(tot)).sum(0)
        clim = D.climatology(R, end, ys)
        for s in range(len(R.stn)):
            if not np.isnan(obs[s]) and n[s] > 25:
                out.append((y, m, d, k, s, float(obs[s] <= th[s]), (tot[:, s] <= th[s]).sum() / n[s], np.nanmean(clim[:, s] <= th[s])))
    return out


def init():
    global R
    warnings.simplefilter("ignore")
    R = D.Rain(D.matrix())


def drought():
    jobs = [(y, m, d) for y in range(1992, 2027) for m in range(1, 13) for d in (1, 10, 20, 31)
            if pd.Timestamp(y, m, 1) <= pd.Timestamp("2026-11-01")]
    with Pool(4, init) as p:
        r = pd.DataFrame(sum(p.map(drought_cases, jobs, chunksize=8), []), columns="y m d k s o p c".split())
    out = {"n": len(r), "base": round(r.o.mean(), 3), "leads": {}}
    for name, g0 in (("all", r), ("recent", r[r.y >= 2021])):
        for (d, k), g in g0.groupby(["d", "k"]):
            e = pd.DataFrame(dict(y=g.y, b=(g.p - g.o) ** 2, c=(g.c - g.o) ** 2)).groupby("y").sum()
            out["leads"].setdefault(name, {})[f"{d}-{k}"] = dict(bss=round(1 - e.b.sum() / e.c.sum(), 3), ci=ci(e, "b", "c"), n=len(g))
    bins = [-.01, .1, .3, .5, .7, .9, 1]
    out["reliability"] = {name: {str(k): [[round(x.p.mean(), 3), round(x.o.mean(), 3), len(x)] for _, x in g.groupby(pd.cut(g.p, bins), observed=True)]
                                 for k, g in g0.groupby("k")} for name, g0 in (("all", r), ("recent", r[r.y >= 2021]))}
    return out


def station_skill(a):
    """지점 하나의 2개월째(다음 달) 예보 오차 합: 과거 평균, 추세, 화면에 쓰는 방식."""
    o, sigs, first = a
    out = []
    for y in range(first, 2027):
        for m in range(1, 13):
            t0 = pd.Timestamp(y, m, 1)
            if t0 in o.index and not np.isnan(o[t0]) and t0 in sigs[y].index:
                out.append((y, *(T.crps(*T.predict(o, sigs[y], y, m, k), o[t0]) for k in ("clim", "trend", T.MODE))))
    return out


def temperature(first=2011):
    M = T.monthly(); nat = M.mean(axis=1); d = T.table()
    rows = []
    for y in range(first, 2027):
        sig = T.anomalies(d, "t", y)
        for m in range(1, 13):
            t0 = pd.Timestamp(y, m, 1)
            if t0 not in nat.index or np.isnan(nat[t0]):
                continue
            hist = nat[(nat.index.year < y) & (nat.index.month == m)]
            q = hist.quantile([1 / 3, 2 / 3]).values
            for lead in (2, 3):
                if lead not in sig.index.levels[0] or t0 not in sig[lead].index:
                    continue
                r = dict(y=y, m=m, lead=lead, o=nat[t0])
                for mode in ("clim", "trend", "model", "both"):
                    mu, sd = T.predict(nat, sig[lead], y, m, mode)
                    r[mode] = T.crps(mu, sd, nat[t0]); r["mu_" + mode] = mu; r["sd_" + mode] = sd
                    r["pa_" + mode] = 1 - T.stats.norm.cdf(q[1], mu, sd)
                r["above"] = float(nat[t0] > q[1])
                rows.append(r)
    r = pd.DataFrame(rows); out = {}
    r.to_pickle("/tmp/temp_cases.pkl")
    for lead, g in r.groupby("lead"):
        e = g.groupby("y")[["clim", "trend", "model", "both"]].sum()
        out[str(lead)] = {f"{a}_vs_{b}": dict(skill=round(1 - e[a].sum() / e[b].sum(), 3), ci=ci(e, a, b))
                          for a, b in (("trend", "clim"), ("model", "clim"), ("both", "clim"), ("model", "trend"), ("both", "trend"))}
        out[str(lead)].update(n=len(g), years=[int(g.y.min()), int(g.y.max())],
                              mae={k: round((g["mu_" + k] - g.o).abs().mean(), 2) for k in ("clim", "trend", "model", "both")},
                              cover80={k: round(((g.o - g["mu_" + k]).abs() < 1.2816 * g["sd_" + k]).mean(), 3) for k in ("model", "both")},
                              corr={k: round(np.corrcoef(g["mu_" + k] - g.mu_clim, g.o - g.mu_clim)[0, 1], 2) for k in ("trend", "model", "both")})
    sigs = {y: T.anomalies(d, "t", y)[2] for y in range(first, 2027)}
    with Pool(4) as p:
        e = pd.DataFrame(sum(p.map(station_skill, [(M[s], sigs, first) for s in M.columns]), []), columns="y clim trend use".split()).groupby("y").sum()
    out["2"]["station"] = dict(vs_clim=dict(skill=round(1 - e.use.sum() / e.clim.sum(), 3), ci=ci(e, "use", "clim")),
                               vs_trend=dict(skill=round(1 - e.use.sum() / e.trend.sum(), 3), ci=ci(e, "use", "trend")))
    return out


if __name__ == "__main__":
    f = HERE / "verification.json"
    v = json.loads(f.read_text()) if f.exists() else {}
    for part in sys.argv[1:] or ["drought", "temperature"]:
        v[part] = globals()[part]()
    f.write_text(json.dumps(v, ensure_ascii=False))
    print(json.dumps(v.get(sys.argv[1] if len(sys.argv) > 1 else "temperature"), ensure_ascii=False)[:3000])
