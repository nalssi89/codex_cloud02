"""Open-Meteo가 AWS에 공개하는 모델별 예보 원자료와 기상청 지상관측 전문을 받는다.
모든 모델에서 같은 시각(세계시 12시 = 밤 9시)에 출발한 예보만 쓴다."""
import datetime as dt, json, threading, time, urllib.request
import numpy as np
from places import CITY, MODEL, LEADS
UTC = dt.timezone.utc
_l = threading.local()

def s3():
    import fsspec
    if not hasattr(_l, "fs"): _l.fs = fsspec.filesystem("s3", anon=True, skip_instance_cache=True)
    return _l.fs

def om(path):
    from omfiles import OmFileReader
    return OmFileReader.from_fsspec(s3(), "openmeteo/" + path)

def whole(path):
    """통째로 읽을 파일은 내려받아 연다."""
    import tempfile
    from omfiles import OmFileReader
    f = tempfile.mktemp(".om"); s3().get("openmeteo/" + path, f); return OmFileReader.from_path(f)

def cells():
    """모델마다 도시에서 가장 가까운 육지 격자와 그 해발고도."""
    out = {}
    for m, *_ in MODEL:
        r = whole(f"data/{m}/static/HSURF.om"); meta = json.loads(s3().cat(f"openmeteo/data_run/{m}/latest.json")); rows = []
        if m.endswith("native"):
            H = r.read_array((slice(0, 1), slice(0, r.shape[1])))[0]; c = whole(f"data/{m}/static/coordinates.om")
            la, lo = (c.get_child_by_name(n).read_array((slice(None), slice(None)))[0] for n in ("lat", "lon"))
        else:
            box = [float(x) for x in meta["crs_wkt"].split("BBOX[")[1].split("]")[0].split(",")]; ny, nx = r.shape[:2]
            dy, dx = (box[2] - box[0]) / (ny - 1), (box[3] - box[1]) / (nx - 1)
        for _, name, y, x, h in CITY:
            if m.endswith("native"):
                d = np.hypot(la - y, (lo - x) * np.cos(np.radians(y))); ix = np.argsort(d)[:9]; cand = [(d[i], 0, int(i), float(H[i])) for i in ix]
            else:
                j, i = round((y - box[0]) / dy), round((x - box[1]) / dx); B = r.read_array((slice(j - 1, j + 2), slice(i - 1, i + 2)))
                cand = [(float(np.hypot(box[0] + a * dy - y, (box[1] + b * dx - x) * np.cos(np.radians(y)))), a, b, float(B[a - j + 1, b - i + 1])) for a in range(j - 1, j + 2) for b in range(i - 1, i + 2)]
            d, a, b, e = min(cand, key=lambda c: c[0] + (.14 if c[3] <= 0 else 0))       # 바다 격자는 15km 더 먼 것으로 친다
            rows.append([a, b, round(max(e, 0), 1), round(float(d) * 111, 1)])
        out[m] = rows
    return out

def smooth(t, v, x):
    """드문 간격의 기온을 매시 값으로 잇는다(3차 곡선). 원래 있던 시각의 값은 그대로다."""
    from scipy.interpolate import CubicSpline
    ok = np.isfinite(v); y = np.full(len(x), np.nan)
    if ok.sum() < 4: return y
    t, v = t[ok], v[ok]; y = CubicSpline(t, v)(x); y[(x < t[0]) | (x > t[-1])] = np.nan
    gap = np.diff(t)[np.clip(np.searchsorted(t, x, "left") - 1, 0, len(t) - 2)]; y[gap > 6.01] = np.nan
    return y

def run(m, day, cell):
    """day 밤 9시에 출발한 예보. 기온 [도시, 며칠 앞, 24시각], 하루 강수 [도시, 며칠 앞]. 고도 차이는 100m에 0.65도로 맞춘다."""
    b = f"data_run/{m}/{day:%Y/%m/%d}/1200Z/"; nc = len(CITY)
    meta = json.loads(s3().cat("openmeteo/" + b + "meta.json")); t0 = dt.datetime(day.year, day.month, day.day, 12, tzinfo=UTC)
    if dt.datetime.fromisoformat(meta["reference_time"]) != t0: raise RuntimeError("출발 시각이 다름")
    t = np.array([(dt.datetime.fromisoformat(x) - t0).total_seconds() / 3600 for x in meta["valid_times"]])
    nt = len(t); k = int(np.searchsorted(t, 24 * LEADS + 10)); t = t[:k]; hours = 3 + np.arange(24 * LEADS)       # 다음 날 0시(한국) = 출발 3시간 뒤
    rt, rp = om(b + "temperature_2m.om"), om(b + "precipitation.om"); T = np.full((nc, LEADS, 24), np.nan); R = np.full((nc, LEADS), np.nan)
    for c, (j, i, e, _) in enumerate(cell):
        v = rt.read_array((slice(j, j + 1), slice(i, i + 1), slice(0, k))).ravel().astype(float)
        T[c] = (smooth(t, v, hours) + .0065 * (e - CITY[c][4])).reshape(LEADS, 24)
        q = rp.read_array((slice(j, j + 1), slice(i, i + 1), slice(0, min(k, rp.shape[2])))).ravel().astype(float)
        p = np.full(k, np.nan); lag = nt - rp.shape[2]; p[lag:] = q[:k - lag]       # 출발 시각의 강수를 싣지 않는 모델이 있다
        h = np.full(24 * LEADS + 24, np.nan)
        for n in range(1, k):                                      # 값은 앞 간격의 합계. 시간마다 고르게 나눠 한국 날짜로 다시 더한다
            a, z = int(t[n - 1]), int(t[n]); h[a:z] = p[n] / (z - a)
        R[c] = h[3:3 + 24 * LEADS].reshape(LEADS, 24).sum(1)
    return T.astype(np.float32), R.astype(np.float32)

def synop(stn, first, last, tries=4):
    """기상청이 세계기상기구에 보내는 지상관측 전문(SYNOP). ogimet.com이 모아 둔 것을 읽는다.
    정시 기온 [날짜, 24]와 하루 강수 [날짜]. 강수는 1시~24시의 강수를 더하며, 전문 규약상 1mm부터는 정수다."""
    n = (last - first).days + 1; T = np.full(n * 24 + 1, np.nan, np.float32); P = T.copy()
    a = dt.datetime(first.year, first.month, first.day) - dt.timedelta(hours=9); b = a + dt.timedelta(n)
    u = f"https://www.ogimet.com/cgi-bin/getsynop?block=47{stn}&begin={a:%Y%m%d%H%M}&end={b:%Y%m%d%H%M}"
    for i in range(tries):
        try:
            with urllib.request.urlopen(u, timeout=60) as r: s = r.read().decode("ascii", "ignore")
            break
        except OSError as e:
            if i == tries - 1: raise RuntimeError(f"관측 전문을 받지 못함: {type(e).__name__}") from None
            time.sleep(5 * 2 ** i)
    for l in s.splitlines():
        p = l.split(",")
        if len(p) < 7 or p[0] != f"47{stn}" or p[5] != "00": continue
        w = p[6].replace("=", "").split(); cut = w.index("333") if "333" in w else len(w); h = int((dt.datetime(*map(int, p[1:5])) - a).total_seconds() // 3600)
        if len(w) < 5 or "NIL" in w or not 0 <= h <= n * 24: continue
        g = [x for x in w[5:cut] if len(x) == 5 and x[0] == "1" and x[1] in "01" and x[2:].isdigit()]
        if g: T[h] = int(g[0][2:]) / 10 * (-1 if g[0][1] == "1" else 1)
        g = [x for x in w[cut:] if len(x) == 5 and x[0] == "6" and x[4] == "5" and x[1:4].isdigit()]      # 6RRR5: 앞 1시간 강수
        if g: v = int(g[0][1:4]); P[h] = v if v < 990 else (v - 990) / 10
        elif w[3][0] != "4": P[h] = 0                                                                  # 강수 자료가 없다는 표시(4)가 아니면 무강수
    P[P > 200] = np.nan; R = np.full(n, np.nan, np.float32)                                            # 깨진 전문
    for i in range(n):
        x = P[1:].reshape(n, 24)[i]
        if (first + dt.timedelta(i)).month in (11, 12, 1, 2, 3): x = x[2::3]                           # 겨울철(11~3월) 기상청은 3시간 강수만 잰다
        if np.isnan(x).mean() < .1: R[i] = np.nansum(x)
    return T[:-1].reshape(n, 24), R

def observed(first, last):
    """모든 도시의 정시 기온 [날짜, 도시, 24]와 하루 강수 [날짜, 도시]."""
    x = []
    for c in CITY: x.append(synop(c[0], first, last)); time.sleep(1)
    return np.stack([a for a, _ in x], 1), np.stack([b for _, b in x], 1)
