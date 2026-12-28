"""관측과 계절예측으로 화면 자료 web/data.json을 만든다."""
import json
from pathlib import Path

import numpy as np, pandas as pd
from scipy import stats

import drought as D, temp as T

HERE = Path(__file__).parent
f1 = lambda x: None if x is None or np.isnan(x) else round(float(x), 1)


def temperature(day, v):
    """발표가 끝난 가장 새 계절예측으로 다음 달 기온을 낸다. 없거나 두 달 넘게 묵었으면 None."""
    try:
        d = T.table()
    except (ValueError, FileNotFoundError):
        return None
    t0 = (day + pd.offsets.MonthBegin(1)).normalize()
    use = d[d.target == t0]
    if use.empty:
        return None
    # 가장 짧은 선행시간 가운데 기관이 셋 이상 모인 것
    n = use.groupby("lead").centre.nunique()
    ok = n[n >= min(3, n.max())]
    lead = int(ok.index.min())
    if lead < 2 and len(ok) > 1:
        lead = 2
    if str(lead) not in v:
        return None
    sig = T.anomalies(d, "t", t0.year)[lead]
    M = T.monthly(); M["전국"] = M.mean(axis=1)
    out = {}
    for s in M.columns:
        o = M[s]; ref = o[(o.index.year >= 1991) & (o.index.year <= 2020) & (o.index.month == t0.month)]
        norm, sd0 = ref.mean(), ref.std(ddof=1)
        lo, hi = norm - 0.4307 * sd0, norm + 0.4307 * sd0          # 평년과 비슷한 범위: 정규분포 삼분위
        mu, sd = T.predict(o, sig, t0.year, t0.month, T.MODE)
        tm, _ = T.predict(o, sig, t0.year, t0.month, "trend")
        b, a = stats.norm.cdf(lo, mu, sd), 1 - stats.norm.cdf(hi, mu, sd)
        last = o[(o.index.month == t0.month)].dropna().tail(10)
        out[str(s)] = dict(mu=f1(mu), sd=round(float(sd), 2), norm=f1(norm), lo=f1(lo), hi=f1(hi), trend=f1(tm),
                           p=[round(float(b), 3), round(float(1 - a - b), 3), round(float(a), 3)],
                           last=[[int(i.year), f1(x)] for i, x in last.items()])
    base = d[(d.lead == lead) & (d.target.dt.month == t0.month) & (d.target.dt.year < t0.year)].groupby("centre").t.mean()
    cen = use[use.lead == lead].set_index("centre").t - base
    return dict(month=f"{t0:%Y-%m}", init=f"{use[use.lead == lead].init.max():%Y-%m}", lead=lead,
                centres={k: round(float(x), 2) for k, x in cen.dropna().items()}, by=out)


def main():
    v = json.loads((HERE / "verification.json").read_text())
    p = D.matrix(); R = D.Rain(p); day = R.t1
    ref = range(D.REF[0], D.REF[1] + 1)
    st = pd.read_csv(HERE / "stations.csv").set_index("stn").loc[R.stn]
    temp = temperature(day, v.get("temperature", {}))
    a0 = D.window(day)
    now = dict(frm=f"{a0:%Y-%m-%d}", r=R.total(a0, day), c=D.climatology(R, day, ref))
    now["spi"] = D.spi(now["r"], now["c"])
    leads = []
    for k in (1, 2, 3):
        end = D.month_end(day, k); a = D.window(end); clim = D.climatology(R, end, ref)
        ys = [y for y in range(1991, end.year + 1)]
        sc = D.scenarios(R, day, end, ys)
        keep = ~np.isnan(sc).all(1)
        leads.append(dict(end=end, a=a, th=D.threshold(clim), med=np.nanmedian(clim, 0), base=R.total(a, day),
                          sc=sc[keep], ys=[y for y, q in zip(ys, keep) if q]))
    S = []
    for i, s in enumerate(R.stn):
        L = []
        for l in leads:
            x = l["sc"][:, i]; tot = l["base"][i] + x; good = ~np.isnan(x)
            L.append(dict(b=f1(l["base"][i]), th=f1(l["th"][i]), med=f1(l["med"][i]), k=int((tot[good] <= l["th"][i]).sum()),
                          n=int(good.sum()), f=[f1(q) for q in x]))
        S.append(dict(id=int(s), n=st["name"].iloc[i], la=round(float(st.lat.iloc[i]), 4), lo=round(float(st.lon.iloc[i]), 4),
                      spi=round(float(now["spi"][i]), 2), r6=f1(now["r"][i]), m6=f1(np.nanmedian(now["c"][:, i])), L=L))
    bucket = min((1, 10, 20, 31), key=lambda d: abs(d - day.day))
    dv = v["drought"]
    ver = dict(n=dv["n"], base=dv["base"], all=[dv["leads"]["all"][f"{bucket}-{k}"] for k in (1, 2, 3)],
               recent=[dv["leads"]["recent"][f"{bucket}-{k}"] for k in (1, 2, 3)], rel=dv["reliability"]["all"], rel5=dv["reliability"]["recent"],
               temp=v.get("temperature", {}).get(str(temp["lead"])) if temp else None)
    out = dict(obs_to=f"{day:%Y-%m-%d}", now_from=now["frm"], temp=temp, ver=ver, st=S,
               leads=[dict(end=f"{l['end']:%Y-%m-%d}", frm=f"{l['a']:%Y-%m-%d}", ys=l["ys"]) for l in leads])
    txt = json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    (HERE / "web/data.json").write_text(txt)
    print("관측", out["obs_to"], "기온", temp and (temp["month"], temp["init"], temp["by"]["전국"]), "SPI≤-1 지점", sum(s["spi"] <= -1 for s in S), len(txt))


if __name__ == "__main__":
    main()
