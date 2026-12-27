"""최신 ECMWF 앙상블 → 지점별 극한지수·영향 확률 → data.json"""
import sys, os, json, datetime as dt, urllib.request, time
import numpy as np, pandas as pd
from ens import index, stem, fetch
from core import *
HERE = os.path.dirname(os.path.abspath(__file__))
st = pd.read_csv(f"{HERE}/stations.csv"); la, lo = st.lat.values, st.lon.values; S = len(st)
UTC = dt.timezone.utc; KST = dt.timezone(dt.timedelta(hours=9))

def latest(now):
    """360시간까지 다 올라온 가장 최근 00·12시 자료."""
    for h in range(0, 60, 12):
        t = now - dt.timedelta(hours=h); t = t.replace(hour=12 * (t.hour // 12), minute=0, second=0, microsecond=0)
        if len(index(f"{t:%Y%m%d}", t.hour, 240)) > 100: return t
    raise SystemExit("이틀 안의 예보를 찾지 못했습니다")

def plan(t0, day):
    """한국 날짜 하루에 필요한 (이름, 후보 변수, 예보시간)."""
    z = dt.datetime.combine(day, dt.time(), UTC); q = lambda h: int((z - t0).total_seconds() // 3600 + h)
    far = q(15) > 144
    r = [("tx", ("mx2t6", "mx2t3") if far else ("mx2t3",), q(6)), ("tn", ("mn2t6", "mn2t3") if far else ("mn2t3",), q(0 if far else -3)),
         ("td", ("2d",), q(6)), ("t15", ("2t",), q(6)), ("p0", ("tp",), q(-12 if far else -9)), ("p1", ("tp",), q(12 if far else 15))]
    return r + [(f"g{i}", ("10fg", "10fg3", "10fg6"), q(h)) for i, h in enumerate((-6, 0, 6, 12) if far else (-3, 3, 6, 9))]

def main(cache, out, days=9):
    now = dt.datetime.now(UTC); t0 = latest(now); s, hh = f"{t0:%Y%m%d}", t0.hour
    raw_f = f"{out}/raw_{s}{hh:02d}.npz"
    dates = [(t0 + dt.timedelta(hours=9)).date() + dt.timedelta(i + 1) for i in range(days)]
    if os.path.exists(raw_f): raw = dict(np.load(raw_f))
    else:
        P_ = {d: plan(t0, d) for d in dates}; steps = sorted({x[2] for v in P_.values() for x in v})
        ix = {q: index(s, hh, q) for q in steps}; jobs = []
        for i, d in enumerate(dates):
            for n, ps, q in P_[d]:
                for m in range(51):
                    p = next((p for p in ps if (p, m) in ix[q]), None)
                    if p: jobs.append(((i, n, m), stem(s, hh, q) + ".grib2", ix[q][(p, m)]))
        r = fetch(jobs, la, lo); print("받은 자료", len(jobs))
        raw = {n: np.array([[r.get((i, n, m), np.full(S, np.nan, "f4")) for m in range(51)] for i in range(days)]) for n, _, _ in P_[dates[0]]}
        np.savez_compressed(raw_f, **raw)
    keep = ~np.isnan(raw["tx"]).all((0, 2)); raw = {n: v[:, keep] for n, v in raw.items()}      # 날×멤버×지점
    c = np.load(f"{HERE}/calibration.npz"); W = dict(zip(IMPACTS, c["w"])); m = members_to_vars(raw); v = {}
    doy = np.array([d.timetuple().tm_yday for d in dates]); X = np.c_[np.ones(days), np.cos(2*np.pi*doy/365), np.sin(2*np.pi*doy/365)]
    for n in ("tmax", "tmin"): v[n] = m[n] + (X @ c[n])[:, None]
    for n in ("gust", "rhmin"):
        a, b, p, q = c[n]; v[n] = np.maximum(p + (m[n] - a) * q / b, 1)
    v["rhmin"] = np.minimum(v["rhmin"], 100); v["rain"] = m["rain"] * c["rain"]
    v["snow"] = v["rain"] * np.clip((2 - (v["tmax"] + v["tmin"]) / 2) / 2, 0, 1); v["feel"] = feels(v["tmax"], v["rhmin"]) + c["feel"]
    o = pd.read_pickle(cache); T = pd.date_range(o.date.min(), o.date.max())
    O = {k: o.pivot(index="date", columns="stn", values=k).reindex(index=T, columns=st.stn).values.copy() for k in ("tmax","tmin","gust","rain","snow","rh","rhmin")}
    O["gust"][O["gust"] <= 0] = np.nan; O["feel"] = feels(O["tmax"], O["rhmin"])
    w = .7 ** np.arange(5); w /= w.sum(); O["erh"] = np.full_like(O["rh"], np.nan); O["erh"][4:] = sum(w[i] * O["rh"][4-i:len(T)-i] for i in range(5))
    r = np.minimum(v["rhmin"] + c["rhd"], 100); v["erh"] = np.zeros_like(r)
    for i, d in enumerate(dates):
        for q in range(5):
            j = i - q
            if j >= 0: x = r[j]
            else:
                e = (pd.Timestamp(d) - pd.Timedelta(days=q) - T[0]).days; x = O["rh"][e] if e < len(T) else np.full(S, np.nan)
                x = np.where(np.isfinite(x), x, r[0])
            v["erh"][i] += w[q] * x
    ty, yy = T.dayofyear.values, T.year.values
    st_out = [{"id": int(a.stn), "n": a.name_, "la": round(a.lat, 4), "lo": round(a.lon, 4), "d": []} for a in st.rename(columns={"name": "name_"}).itertuples()]
    R = lambda x, k=1: None if not np.isfinite(x) else round(float(x), k)
    for i, d in enumerate(dates):
        g = (np.abs((ty - doy[i] + 182) % 365 - 182) <= 15) & (yy >= 1996) & (yy <= 2025); C = {k: a[g] for k, a in O.items()}
        prob = {}
        for q, (_, _, fn, months, _, _) in IMPACTS.items():
            if d.month in months:
                e = fn({k: a[i] for k, a in v.items()}); f = e.mean(0); b = fn(C).mean(0); prob[q] = (e.sum(0), b + W[q] * (f - b), b)
        for k in range(S):
            z = {n: [R(np.nanquantile(v[n][i, :, k], a)) for a in (.1, .5, .9)] for n in ("tmax", "tmin", "rain", "gust")}
            z["e"] = {n: [R(efi(v[n][i, :, k], C[n][:, k]), 2), R(sot(v[n][i, :, k], C[n][:, k], n != "tmin"), 1)] for n in ("tmax", "tmin", "rain", "gust")}
            z["p"] = {q: [int(a[k]), R(p[k], 3), R(b[k], 3)] for q, (a, p, b) in prob.items()}
            st_out[k]["d"].append(z)
    # ECMWF 공식 주간 EFI
    u = "https://seasonal-api.open-meteo.com/v1/seasonal?weekly=temperature_2m_efi,precipitation_efi,temperature_2m_anomaly,precipitation_anomaly&timezone=Asia/Seoul"
    wk = None
    try:
        res = []
        for a in range(0, S, 31):
            with urllib.request.urlopen(u + "&latitude=" + ",".join(f"{x:.3f}" for x in la[a:a+31]) + "&longitude=" + ",".join(f"{x:.3f}" for x in lo[a:a+31]), timeout=60) as f: res += json.load(f)
        tt = res[0]["weekly"]["time"]; today = f"{now.astimezone(KST):%Y-%m-%d}"
        ii = [i for i, x in enumerate(tt) if x > today and res[0]["weekly"]["temperature_2m_efi"][i] is not None]; wk = [tt[i] for i in ii]
        for k, x in enumerate(res): st_out[k]["w"] = [[x["weekly"][n][i] for n in ("temperature_2m_efi", "precipitation_efi", "temperature_2m_anomaly", "precipitation_anomaly")] for i in ii]
    except Exception as e: print("주간 EFI 실패", repr(e)[:100])
    imp = {q: {"n": a, "s": b, "t": t, "o": o_} for q, (a, b, _, _, t, o_) in IMPACTS.items()}
    ver = json.load(open(f"{HERE}/verification.json"))
    D = {"init": t0.isoformat(), "made": now.isoformat(timespec="minutes"), "members": int(keep.sum()), "obs_to": f"{T[-1]:%Y-%m-%d}", "days": [f"{d}" for d in dates],
         "weeks": wk, "impacts": imp, "ver": ver, "st": st_out}
    json.dump(D, open(f"{out}/data.json", "w"), ensure_ascii=False, separators=(",", ":")); print(t0, len(st_out), os.path.getsize(f"{out}/data.json"))
if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
