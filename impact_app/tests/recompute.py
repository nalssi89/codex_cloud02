"""6번 항목: 화면 자료를 원자료(GRIB, ASOS 원문)에서 다른 코드로 다시 계산해 비교한다."""
import sys, json, gzip, glob, math, datetime as dt, urllib.request, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np, eccodes as ec
D = json.load(open(sys.argv[1])); H = os.path.dirname(os.path.abspath(__file__)) + "/.."
t0 = dt.datetime.fromisoformat(D["init"]); run = f"{t0:%Y%m%d}/{t0:%H}z/ifs/0p25/enfo/{t0:%Y%m%d%H}0000"
SITES = (108, 100, 184 if any(s["id"] == 184 for s in D["st"]) else 159); DAYS = (1, 7)
B = "https://storage.googleapis.com/ecmwf-open-data/"
def web(u, r=None):
    for _ in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={"Range": r} if r else {}), timeout=60).read()
        except Exception as e: err = e
    raise err
def field(day, hour, names):       # 한국 날짜 00UTC 기준 시각 → {지점: [멤버값]}
    step = int((dt.datetime.combine(day, dt.time(), dt.timezone.utc) - t0).total_seconds() / 3600 + hour)
    rows = [json.loads(x) for x in web(f"{B}{run}-{step}h-enfo-ef.index").decode().splitlines() if x[0] == "{"]
    name = next(n for n in names if any(r["param"] == n and r["levtype"] == "sfc" for r in rows))
    rows = sorted((r for r in rows if r["param"] == name and r["levtype"] == "sfc"), key=lambda r: int(r.get("number", 0)))
    def one(r):
        h = ec.codes_new_from_message(web(f"{B}{run}-{step}h-enfo-ef.grib2", f"bytes={r['_offset']}-{r['_offset']+r['_length']-1}"))
        out = [ec.codes_grib_find_nearest(h, s["la"], s["lo"])[0].value for s in S]; ec.codes_release(h); return out
    with ThreadPoolExecutor(8) as ex: return np.array(list(ex.map(one, rows)))
S = [next(s for s in D["st"] if s["id"] == i) for i in SITES]; cal = np.load(f"{H}/calibration.npz"); order = [s["id"] for s in D["st"]]
# 관측 원문을 직접 읽는다
ob = {i: {} for i in SITES}
def eat(t):
    for l in t.splitlines():
        p = l.split()
        if p and p[0].isdigit() and int(p[1]) in ob:
            f = [float(x) for x in p]; ob[int(p[1])][dt.datetime.strptime(p[0], "%Y%m%d").date()] = dict(gust=f[8], tmax=f[11], tmin=f[13], rh=f[18], rhmin=f[19], rain=max(f[38], 0), snow=max(f[47], 0))
for f in glob.glob(f"{H}/../observations/kmahub_refresh/raw/*.gz"): eat(gzip.open(f, "rt", encoding="euc-kr", errors="ignore").read())
eat(web(f"https://apihub.kma.go.kr/api/typ01/url/kma_sfcdd3.php?tm1={t0-dt.timedelta(12):%Y%m%d}&tm2={D['obs_to'].replace('-','')}&stn=0&help=0&authKey={os.environ['KMA_AUTHKEY']}").decode("euc-kr", "ignore"))
def feel(t, r):
    tw = t*math.atan(.151977*(r+8.313659)**.5)+math.atan(t+r)-math.atan(r-1.67633)+.00391838*r**1.5*math.atan(.023101*r)-4.686035
    return -.2442+.55399*tw+.45535*t-.0022*tw*tw+.00278*tw*t+3
def cdf(a, x): return (sum(v < x for v in a) + sum(v <= x for v in a)) / 2 / len(a)
def EFI(m, c):
    s = 0; n = 400
    for i in range(n):
        th = (i+.5)/n*math.pi/2; x = np.quantile(c, math.sin(th)**2); s += cdf(c, x) - cdf(m, x)
    return max(-1, min(1, 2*s/n))
W = dict(zip(D["impacts"], cal["w"])); bad = []; n = 0
def cmp(tag, a, b, tol):
    global n; n += 1
    if (a is None) != (b is None) or (a is not None and abs(a-b) > tol): bad.append((tag, a, b))
near = [D["days"][0]]; RH1 = {}
for di in sorted({0, *DAYS} | {d-q for d in DAYS for q in range(5) if d-q >= 0}):
    day = dt.date.fromisoformat(D["days"][di]); far = (dt.datetime.combine(day, dt.time(15), dt.timezone.utc) - t0).total_seconds()/3600 > 144
    T, Td = field(day, 6, ["2t"]) - 273.15, field(day, 6, ["2d"]) - 273.15
    r = 100*np.exp(17.625*Td/(243.04+Td))/np.exp(17.625*T/(243.04+T)); r = np.clip(r, 1, 100); RH1[di] = r
for di in DAYS:
    day = dt.date.fromisoformat(D["days"][di]); far = (dt.datetime.combine(day, dt.time(15), dt.timezone.utc) - t0).total_seconds()/3600 > 144
    tx = field(day, 6, ["mx2t6", "mx2t3"] if far else ["mx2t3"]) - 273.15; tn = field(day, 0 if far else -3, ["mn2t6", "mn2t3"] if far else ["mn2t3"]) - 273.15
    p = np.maximum((field(day, 12 if far else 15, ["tp"]) - field(day, -12 if far else -9, ["tp"]))*1000, 0)
    g = np.max([field(day, h, ["10fg", "10fg3", "10fg6"]) for h in ((-6,0,6,12) if far else (-3,3,6,9))], 0)
    w = 2*math.pi*day.timetuple().tm_yday/365; x = np.array([1, math.cos(w), math.sin(w)])
    for j, i in enumerate(SITES):
        k = order.index(i); z = D["st"][k]["d"][di]; q = lambda a, c: np.maximum(cal[c][2,k] + (a-cal[c][0,k])*cal[c][3,k]/cal[c][1,k], 1)
        m = dict(tmax=tx[:,j]+x@cal["tmax"][:,k], tmin=tn[:,j]+x@cal["tmin"][:,k], gust=q(g[:,j],"gust"), rain=p[:,j]*cal["rain"][k]); hr = np.minimum(q(RH1[di][:,j],"rhmin"),100)
        m["feel"] = np.array([feel(a,b) for a,b in zip(m["tmax"],hr)]) + cal["feel"][k]; m["snow"] = m["rain"]*np.clip((2-(m["tmax"]+m["tmin"])/2)/2,0,1)
        er = np.zeros(len(tx)); ws = [.7**a for a in range(5)]
        for a in range(5):
            if di-a >= 0: v = np.minimum(np.minimum(q(RH1[di-a][:,j],"rhmin"),100)+cal["rhd"][k],100)
            else:
                o = ob[i].get(day-dt.timedelta(a)); v = o["rh"] if o else np.minimum(np.minimum(q(RH1[0][:,j],"rhmin"),100)+cal["rhd"][k],100)
            er = er + ws[a]/sum(ws)*v
        m["erh"] = er; dy = day.timetuple().tm_yday; C = {v: [] for v in m}
        for d_, o in ob[i].items():
            if 1996 <= d_.year <= 2025 and abs((d_.timetuple().tm_yday-dy+182)%365-182) <= 15:
                for v in ("tmax","tmin","rain","snow"): C[v].append(o[v])
                if o["gust"] > 0: C["gust"].append(o["gust"])
                C["feel"].append(feel(o["tmax"], o["rhmin"])); pr = [ob[i].get(d_-dt.timedelta(a)) for a in range(5)]
                if all(pr): C["erh"].append(sum(ws[a]*pr[a]["rh"] for a in range(5))/sum(ws))
        C = {v: np.array(a) for v, a in C.items()}
        for v in ("tmax","tmin","rain","gust"):
            for a, b in zip((.1,.5,.9), z[v]): cmp((i,di,v,a), float(np.quantile(m[v],a)), b, .0501+1e-3)
            cmp((i,di,v,"efi"), EFI(m[v],C[v]), z["e"][v][0], .0051+1e-3)
        ev = {"pipe":lambda u:u["tmin"]<-10,"cold":lambda u:u["tmin"]<=-12,"ice":lambda u:(u["tmin"]<=0)&(u["rain"]>=1),"snow":lambda u:u["snow"]>=5,"wind":lambda u:u["gust"]>=20,"work":lambda u:u["gust"]>=15,
              "fire":lambda u:u["erh"]<=35,"rain":lambda u:u["rain"]>=80,"wet":lambda u:u["rain"]>=10,"heat":lambda u:u["feel"]>=33,"night":lambda u:u["tmin"]>=25,"frost":lambda u:u["tmin"]<=0}
        for v, (c, pv, b) in z["p"].items():
            e = ev[v](m); f = float(ev[v](C).mean()); cmp((i,di,v,"n"), int(e.sum()), c, 0); cmp((i,di,v,"b"), f, b, .0021); cmp((i,di,v,"p"), f+W[v]*(float(e.mean())-f), pv, .0021)
print(json.dumps({"compared": n, "mismatch": len(bad), "bad": [str(b) for b in bad[:12]]}, ensure_ascii=False)); json.dump({"compared": n, "mismatch": len(bad)}, open(sys.argv[2], "w"))
