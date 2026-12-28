"""기상청 지상관측(ASOS) 일자료를 읽는다. 저장소 원자료 + API 허브의 최근 자료."""
import glob, gzip, io, os, sys, urllib.request, datetime as dt
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "../observations/kmahub_refresh/raw/*.gz")
COL = {"date": 0, "stn": 1, "gust": 8, "tmax": 11, "tmin": 13, "rh": 18, "rhmin": 19, "rain": 38, "snow": 47}

def parse(txt):
    r = []
    for l in txt.splitlines():
        if not l or l[0] == "#": continue
        p = l.split()
        if len(p) >= 48: r.append([float(p[i]) for i in COL.values()])
    d = pd.DataFrame(r, columns=list(COL))
    d["date"] = pd.to_datetime(d.date.astype(int).astype(str)); d["stn"] = d.stn.astype(int)
    for c in ("tmax", "tmin"): d.loc[d[c] < -50, c] = np.nan
    for c in ("gust", "rh", "rhmin"): d.loc[d[c] < 0, c] = np.nan
    for c in ("rain", "snow"): d.loc[d[c] < 0, c] = 0.0      # -9는 강수·적설 없음
    return d

def recent(start, end):
    k = os.environ["KMA_AUTHKEY"]
    u = f"https://apihub.kma.go.kr/api/typ01/url/kma_sfcdd3.php?tm1={start:%Y%m%d}&tm2={end:%Y%m%d}&stn=0&help=0&authKey={k}"
    with urllib.request.urlopen(u, timeout=90) as r: return parse(r.read().decode("euc-kr", "ignore"))

def load(cache, today):
    if os.path.exists(cache): d = pd.read_pickle(cache)
    else:
        d = pd.concat([parse(gzip.open(f, "rt", encoding="euc-kr", errors="ignore").read()) for f in sorted(glob.glob(RAW))])
    last = d.date.max().date()
    s = last - dt.timedelta(3)
    while s < today:
        e = min(s + dt.timedelta(30), today - dt.timedelta(1)); n = recent(s, e)
        if len(n): d = pd.concat([d, n])
        s = e + dt.timedelta(1)
    st = pd.read_csv(os.path.join(HERE, "stations.csv")).stn
    d = d[d.stn.isin(st)].drop_duplicates(["date", "stn"], keep="last").sort_values(["date", "stn"])
    d.to_pickle(cache); return d
if __name__ == "__main__":
    d = load(sys.argv[1], dt.date.fromisoformat(sys.argv[2]))
    print(d.tail(3).to_string(), d.date.max(), d.isna().mean().round(4).to_dict(), d.describe().round(1).to_string())
