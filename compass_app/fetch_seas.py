"""Copernicus C3S 계절예측 월평균(기온·강수)을 한 건씩 받는다. 인증키는 환경변수 CDSAPI_KEY."""
import os, sys, time
from pathlib import Path

import eccodes as ec, numpy as np, pandas as pd
from ecmwf.datastores import Client

HERE = Path(__file__).parent
OUT = HERE / "data/seas"
DATASET = "seasonal-monthly-single-levels"
AREA = [39, 125, 33, 130]
# 과거 재예보와 실시간 예보가 같은 체계로 이어지고 2026-12 발표분까지 있는 것만 쓴다.
MODELS = {"ecmwf": "51", "meteo_france": "9", "cmcc": "4", "dwd": "22", "eccc": "5", "ncep": "2"}


def spec(centre, system, years, months):
    return dict(originating_centre=centre, system=system, variable=["2m_temperature", "total_precipitation"],
                product_type=["monthly_mean"], year=[str(y) for y in years], month=[f"{m:02d}" for m in months],
                leadtime_month=["1", "2", "3", "4"], data_format="grib", area=AREA)


def running(client, req):
    """같은 조건의 요청이 서버에 남아 있으면 새로 넣지 않고 이어받는다."""
    norm = lambda v: sorted(map(str, v)) if isinstance(v, (list, tuple)) else [str(v)]
    same = lambda a: a.keys() == req.keys() and all(norm(a[k]) == norm(req[k]) for k in req)   # 영역·변수까지 같아야 한다
    since = pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=20)                                 # 오래된 결과는 서버에서 지워진다
    for i in client.get_jobs(limit=20).request_ids:
        job = client.get_remote(i)
        if job.status in ("accepted", "running", "successful") and job.created_at > since and same(job.request):
            return job


def retrieve(client, req, target):
    if target.exists():
        return
    job = running(client, req) or client.submit(DATASET, req)
    while (status := client.get_remote(job.request_id).status) not in ("successful", "failed", "rejected", "dismissed", "deleted"):
        time.sleep(10)
    if status != "successful":
        raise RuntimeError(f"{target.name}: {status}")
    part = target.with_suffix(".part")
    job.download(str(part))
    part.rename(target)
    print(target.name, target.stat().st_size, flush=True)


def reduce(path):
    """남한 부근 상자(위도 가중)의 앙상블별 값 → 표. 기온은 ℃, 강수는 mm/일."""
    rows, w, shape = {}, None, None
    with open(path, "rb") as f:
        while (h := ec.codes_grib_new_from_file(f)) is not None:
            name = ec.codes_get(h, "shortName")
            v = ec.codes_get_values(h)
            if w is None or shape != v.size:
                la = ec.codes_get_array(h, "latitudes"); w = np.cos(np.deg2rad(la)); w /= w.sum(); shape = v.size
            x = float(w @ v)
            key = (ec.codes_get(h, "dataDate"), ec.codes_get(h, "forecastMonth"), ec.codes_get(h, "number"))
            rows.setdefault(key, {})["t" if name == "2t" else "p"] = x - 273.15 if name == "2t" else x * 86400e3
            ec.codes_release(h)
    d = pd.DataFrame([(*k, r.get("t"), r.get("p")) for k, r in rows.items()], columns=["init", "lead", "mem", "t", "p"])
    d["init"] = pd.to_datetime(d.init.astype(str))
    return d


def client():
    return Client(url="https://cds.climate.copernicus.eu/api", key=os.environ["CDSAPI_KEY"])


def to_csv(grib):
    """앙상블 평균만 작은 표로 남긴다(저장소에 넣는 파일)."""
    d = reduce(grib)
    g = d.groupby(["init", "lead"]).agg(t=("t", "mean"), p=("p", "mean"), t_sd=("t", "std"), n=("mem", "size")).round(4).reset_index()
    g.to_csv(grib.with_suffix(".csv"), index=False)


def history():
    c = client()
    for centre, system in MODELS.items():
        f = OUT / f"{centre}.grib"
        if f.with_suffix(".csv").exists():
            continue
        retrieve(c, spec(centre, system, range(1993, 2027), range(1, 13)), f)
        to_csv(f)


def latest(centres=("ecmwf",)):
    """화면에 쓰는 기관(temp.USE)의 이번 달 발표분을 한 건씩 받는다. 아직 공개 전이면 건너뛰고 지난달 발표분을 계속 쓴다."""
    now = pd.Timestamp.now(tz="UTC")
    if now.day < 6:
        return
    c = client()
    for centre in centres:
        system = MODELS[centre]
        base = OUT / f"{centre}.csv"
        f = OUT / f"{centre}_{now:%Y%m}.grib"
        if not base.exists() or f.with_suffix(".csv").exists():
            continue
        if pd.read_csv(base, parse_dates=["init"]).init.max() >= pd.Timestamp(now.year, now.month, 1):
            continue
        try:
            retrieve(c, spec(centre, system, [now.year], [now.month]), f)
            to_csv(f)
        except Exception as e:
            print(f"{centre}: 아직 받을 수 없음 ({type(e).__name__})")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    history() if sys.argv[1:] == ["history"] else latest()
