"""ECMWF·GFS 공개 예보에서 바람(u, v, w)과 기온·수증기를 필요한 부분만 받아 0.5도 격자로 저장한다."""
import json, os, time, datetime as D, urllib.request as U, urllib.error, concurrent.futures as C
import numpy as np, eccodes as E

LEVELS = [1000, 925, 850, 700, 600, 500, 400, 300]
VARS = ['u', 'v', 'w', 't', 'q']               # m/s, m/s, Pa/s, ℃, g/kg
ROWS = 201                                       # 북위 90도 ~ 남위 10도, 0.5도 간격
EC = 'https://storage.googleapis.com/ecmwf-open-data'
GFS = 'https://noaa-gfs-bdp-pds.s3.amazonaws.com'


def get(url, span=None, tries=5):
    for i in range(tries):
        try:
            h = {'Range': 'bytes=%d-%d' % span} if span else {}
            b = U.urlopen(U.Request(url, headers=h), timeout=60).read()
            if span and len(b) != span[1] - span[0] + 1:
                raise OSError('잘린 응답')
            return b
        except urllib.error.HTTPError as e:
            if e.code == 404 or i == tries - 1:
                raise
        except OSError:
            if i == tries - 1:
                raise
        time.sleep(1 + 2 * i)


def decode(b):
    """GRIB 한 개를 경도 0도부터 시작하는 0.5도 배열로 바꾼다."""
    h = E.codes_new_from_message(b)
    ni, nj = E.codes_get(h, 'Ni'), E.codes_get(h, 'Nj')
    lon0, lat0 = E.codes_get(h, 'longitudeOfFirstGridPointInDegrees'), E.codes_get(h, 'latitudeOfFirstGridPointInDegrees')
    v = E.codes_get_values(h).reshape(nj, ni)
    E.codes_release(h)
    assert lat0 == 90
    v = np.roll(v, round(lon0 / (360 / ni)), 1)
    if ni == 360:                                # 1도 자료는 0.5도로 선형 보간
        v = np.concatenate([v, v[:, :1]], 1)
        a = np.empty((361, 721)); a[::2, ::2] = v
        a[1::2, ::2] = (v[1:] + v[:-1]) / 2
        a[:, 1::2] = (a[:, :-2:2] + a[:, 2::2]) / 2
        return a[:ROWS, :720]
    s = ni // 720
    return v[::s, ::s][:ROWS]


def ec_url(cycle, step):
    d = cycle.strftime('%Y%m%d')
    return f'{EC}/{d}/{cycle:%H}z/ifs/0p25/oper/{d}{cycle:%H}0000-{step}h-oper-fc'


def ec_parts(cycle, step, names):
    out = []
    for line in get(ec_url(cycle, step) + '.index').decode().splitlines():
        x = json.loads(line)
        if x.get('levtype') == 'pl' and x['param'] in names and int(x['levelist']) in LEVELS:
            out.append((x['param'], LEVELS.index(int(x['levelist'])), x['_offset'], x['_offset'] + x['_length'] - 1))
        elif x.get('levtype') == 'sfc' and x['param'] == 'sp':
            out.append(('sp', 0, x['_offset'], x['_offset'] + x['_length'] - 1))
    return ec_url(cycle, step) + '.grib2', out


def gfs_parts(cycle, step, names):
    url = f'{GFS}/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos/gfs.t{cycle:%H}z.pgrb2.1p00.f{step:03d}'
    rows = [r.split(':') for r in get(url + '.idx').decode().splitlines()]
    key = {'UGRD': 'u', 'VGRD': 'v', 'VVEL': 'w'}
    out = []
    for i, r in enumerate(rows):
        end = int(rows[i + 1][1]) - 1 if i + 1 < len(rows) else None
        lev = r[4][:-3] if r[4].endswith(' mb') else ''
        if r[3] in key and lev.isdigit() and int(lev) in LEVELS:
            out.append((key[r[3]], LEVELS.index(int(lev)), int(r[1]), end))
        elif r[3] == 'PRES' and r[4] == 'surface':
            out.append(('sp', 0, int(r[1]), end))
    return url, out


def load(model, cycle, step, cache, full=True):
    """(변수, 고도, 위도, 경도) 배열과 지면기압(hPa). 두 번째부터는 저장본을 쓴다."""
    names = VARS if model == 'ec' and full else VARS[:3]
    path = os.path.join(cache, f'{model}_{cycle:%Y%m%d%H}_{step:03d}_{len(names)}.npz')
    if os.path.exists(path):
        z = np.load(path)
        return z['f'], z['sp']
    url, parts = (ec_parts if model == 'ec' else gfs_parts)(cycle, step, names)
    if len(parts) != len(names) * len(LEVELS) + 1:
        raise ValueError(f'{url}: 필요한 자료 {len(names) * len(LEVELS) + 1}개 중 {len(parts)}개만 있음')
    f = np.empty((len(names), len(LEVELS), ROWS, 720), 'f2')
    sp = None
    for name, k, a, b in parts:
        v = decode(get(url, (a, b)))
        if name == 'sp':
            sp = (v / 100).astype('f4')
        else:
            v = v - 273.15 if name == 't' else np.maximum(v, 0) * 1000 if name == 'q' else v
            f[names.index(name), k] = v
    if not (np.isfinite(f).all() and 400 < sp.min() and sp.max() < 1100):
        raise ValueError(f'{url}: 값이 정상 범위를 벗어남')
    tmp = path + f'.{os.getpid()}.tmp.npz'
    np.savez(tmp, f=f, sp=sp)
    os.replace(tmp, path)
    return f, sp


def latest_cycle(now, need):
    """need 시각까지 예보가 다 올라온 가장 최근 00·12시(UTC) 예보."""
    c = now.replace(hour=now.hour // 12 * 12, minute=0, second=0, microsecond=0)
    for _ in range(6):
        step = -(-int((need - c).total_seconds() // 3600) // 3) * 3
        try:
            get(ec_url(c, step) + '.index')
            get(f'{GFS}/gfs.{c:%Y%m%d}/{c:%H}/atmos/gfs.t{c:%H}z.pgrb2.1p00.f{step:03d}.idx')
            return c
        except urllib.error.HTTPError:
            c -= D.timedelta(hours=12)
    raise RuntimeError('최근 3일 안에 쓸 수 있는 예보가 없음')


def series(model, base, start, end, cache, full=True, workers=16):
    """start~end를 3시간 간격으로. 지난 시각은 그때의 예보(0~9시간 앞), 이후는 base 예보."""
    times, jobs = [], []
    t = start
    while t <= end:
        c = min(t.replace(hour=t.hour // 12 * 12), base)
        times.append(t); jobs.append((c, int((t - c).total_seconds() // 3600)))
        t += D.timedelta(hours=3)
    os.makedirs(cache, exist_ok=True)
    with C.ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(lambda j: load(model, *j, cache, full), jobs))
    return times, np.stack([g[0] for g in got]), np.stack([g[1] for g in got])
