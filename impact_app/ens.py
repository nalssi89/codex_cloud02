"""ECMWF 공개 앙상블(CC-BY-4.0)에서 지점 값만 뽑는다."""
import json, time, urllib.request, urllib.error
import numpy as np
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor

BASE = "https://storage.googleapis.com/ecmwf-open-data"


def get(url, rng=None, tries=5):
    for i in range(tries):
        try:
            h = {"Range": f"bytes={rng[0]}-{rng[0]+rng[1]-1}"} if rng else {}
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
                b = r.read()
            if rng and len(b) != rng[1]:
                raise IOError("짧은 응답")
            return b
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            err = e
        except Exception as e:
            err = e
        time.sleep(1.5 ** i)
    raise err


def stem(init, hh, step):
    return f"{BASE}/{init}/{hh:02d}z/ifs/0p25/enfo/{init}{hh:02d}0000-{step}h-enfo-ef"


def index(init, hh, step):
    b = get(stem(init, hh, step) + ".index")
    if b is None:
        return {}
    out = {}
    for l in b.decode().splitlines():
        if l.startswith("{"):
            r = json.loads(l)
            if r["levtype"] == "sfc":
                out[(r["param"], int(r.get("number", 0)))] = (r["_offset"], r["_length"])
    return out


def decode(args):
    """GRIB 한 건을 풀어 지점별 최근접 격자값을 돌려준다."""
    buf, lats, lons = args
    import eccodes as ec
    h = ec.codes_new_from_message(buf)
    try:
        ni, nj = ec.codes_get(h, "Ni"), ec.codes_get(h, "Nj")
        la1 = ec.codes_get(h, "latitudeOfFirstGridPointInDegrees")
        lo1 = ec.codes_get(h, "longitudeOfFirstGridPointInDegrees")
        d = ec.codes_get(h, "iDirectionIncrementInDegrees")
        v = ec.codes_get_values(h).reshape(nj, ni)
    finally:
        ec.codes_release(h)
    j = np.rint((la1 - lats) / d).astype(int)
    i = np.rint(((lons - lo1) % 360) / d).astype(int) % ni
    return v[j, i].astype("f4")


def fetch(jobs, lats, lons, threads=24, procs=4):
    """jobs: [(key, url, (offset, length))] → {key: 지점 값}"""
    out = {}
    with ThreadPoolExecutor(threads) as tp, ProcessPoolExecutor(procs) as pp:
        for s in range(0, len(jobs), 240):      # 메모리를 아끼려고 나눠 받는다
            part = jobs[s:s + 240]
            bufs = list(tp.map(lambda j: get(j[1], j[2]), part))
            vals = pp.map(decode, [(b, lats, lons) for b in bufs], chunksize=8)
            for j, v in zip(part, vals):
                out[j[0]] = v
    return out
