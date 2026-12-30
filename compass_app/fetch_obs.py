"""기상청 지상관측 일자료를 저장소의 1991~2026-10-05 자료 뒤에 이어 받는다. 인증키는 환경변수 KMA_AUTHKEY."""
import datetime as dt, gzip, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
BASE = HERE.parent / "observations/kmahub_refresh/station_daily.csv.gz"
RECENT = HERE / "data/obs_recent.csv"
URL = "https://apihub.kma.go.kr/api/typ01/url/kma_sfcdd3.php"


def request(a, b):
    # 키가 프로세스 목록이나 로그에 남지 않도록 설정을 표준입력으로 넘긴다.
    url = f"{URL}?tm1={a:%Y%m%d}&tm2={b:%Y%m%d}&stn=0&help=0&authKey={os.environ['KMA_AUTHKEY']}"
    for k in range(8):
        r = subprocess.run(["curl", "-sS", "-m", "90", "-K", "-"], input=f'url = "{url}"'.encode(), capture_output=True)
        text = r.stdout.decode("euc-kr", "replace")
        if r.returncode == 0 and "#7777END" in text:
            return parse(text)
        time.sleep(3 * (k + 1))
    raise RuntimeError(f"관측을 받지 못함: {a} ~ {b}")


def parse(text):
    rows = []
    for line in text.splitlines():
        v = line.split()
        if line.startswith("#") or len(v) < 56:
            continue
        ta, rn = float(v[10]), float(v[38])
        # 원자료 규칙과 같다: 기온 -90 이하는 결측, 강수 -9는 무강수, 그 밖의 음수는 결측
        rows.append((int(v[0]), int(v[1]), ta if ta > -90 else None, 0.0 if rn == -9 else rn if rn >= 0 else None))
    return pd.DataFrame(rows, columns=["DATE", "STN", "TA", "PRCP"])


def load():
    d = pd.read_csv(BASE)
    d["TA"] = d.TA_AVG_RAW.where(d.T15M_VALID == 1)
    d["PRCP"] = d.PRCP.where(d.PRCP_VALID == 1)
    d = d[["DATE", "STN", "TA", "PRCP"]]
    if RECENT.exists():
        r = pd.read_csv(RECENT)
        d = pd.concat([d[d.DATE < r.DATE.min()], r[r.STN.isin(d.STN.unique())]])
    d["date"] = pd.to_datetime(d.DATE.astype(str))
    return d


def update():
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=9)).date()
    old = pd.read_csv(RECENT) if RECENT.exists() else None
    # 마지막 7일은 정정될 수 있어 다시 받는다.
    start = dt.date(2026, 10, 1) if old is None else pd.to_datetime(str(old.DATE.max())).date() - dt.timedelta(days=7)
    spans, a = [], start
    while a < today:
        b = min(a + dt.timedelta(days=4), today - dt.timedelta(days=1))
        spans.append((a, b)); a = b + dt.timedelta(days=1)
    with ThreadPoolExecutor(4) as ex:
        new = pd.concat(ex.map(lambda s: request(*s), spans))
    if old is not None:
        new = pd.concat([old[old.DATE < int(f"{start:%Y%m%d}")], new])
    stations = pd.read_csv(BASE, usecols=["STN"]).STN.unique()
    new = new[new.STN.isin(stations)].drop_duplicates(["DATE", "STN"], keep="last").sort_values(["DATE", "STN"])
    new.to_csv(RECENT, index=False)
    print(f"관측 {new.DATE.min()}~{new.DATE.max()}, {new.STN.nunique()}지점, {len(new)}행")


if __name__ == "__main__":
    update()
