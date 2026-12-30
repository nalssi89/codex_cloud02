"""web/data.json을 다른 방법(판다스 직접 합산, scipy 최대우도 감마)으로 다시 계산해 맞춰 본다."""
import json, sys
from pathlib import Path

import numpy as np, pandas as pd
from scipy import stats

HERE = Path(__file__).parent.parent
sys.path.insert(0, str(HERE))
import fetch_obs, temp as T

J = json.loads((HERE / "web/data.json").read_text())
P = fetch_obs.load().pivot(index="date", columns="STN", values="PRCP")


def test_rain_and_counts():
    day = pd.Timestamp(J["obs_to"])
    for s in J["st"]:
        x = P[s["id"]]
        for L, l in zip(J["leads"], s["L"]):
            assert abs(x[L["frm"]:day].sum() - l["b"]) < .06
            tot = []
            for y, f in zip(L["ys"], l["f"]):
                if f is None:
                    continue
                e = pd.Timestamp(L["end"]); a = day + pd.Timedelta(days=1); off = e.year - y
                e2 = pd.Timestamp(y, e.month, 1) + pd.offsets.MonthEnd(0)
                assert abs(x[pd.Timestamp(a.year - off, a.month, a.day):e2].sum() - f) < .06, (s["n"], y)
                tot.append(l["b"] + f)
            assert len(tot) == l["n"]
            assert abs(sum(t <= l["th"] for t in tot) - l["k"]) <= 1      # 반올림 경계 한 해까지 허용


def test_threshold_matches_scipy():
    d = []
    for s in J["st"]:
        for L, l in zip(J["leads"], s["L"]):
            e = pd.Timestamp(L["end"]); v = []
            for y in range(1991, 2021):
                b = pd.Timestamp(y, e.month, 1) + pd.offsets.MonthEnd(0); a = b + pd.Timedelta(days=1) - pd.DateOffset(months=6)
                if a >= P.index[0]:
                    v.append(P[s["id"]][a:b].sum())
            a, _, b = stats.gamma.fit(v, floc=0)
            d.append(l["th"] / stats.gamma.ppf(stats.norm.cdf(-1), a, scale=b) - 1)
    assert np.abs(d).max() < .02, np.abs(d).max()


def test_crps():
    z = np.random.default_rng(0).normal(1, 2, 40000); y = 2.5
    e = np.abs(z - y).mean() - .5 * np.abs(z[::2] - z[1::2]).mean()
    assert abs(T.crps(1, 2, y) - e) < .03


def test_no_future_in_training():
    """목표 해 이후 관측을 지워도 예보가 같아야 한다."""
    o = T.monthly().mean(axis=1); s = T.anomalies(T.table(), "t", 2018)[2]
    a = T.predict(o, s, 2018, 1, T.MODE); b = T.predict(o[:"2017-12"], s, 2018, 1, T.MODE)
    assert np.allclose(a, b)


def test_probabilities():
    if J["temp"]:
        for t in J["temp"]["by"].values():
            assert abs(sum(t["p"]) - 1) < .003 and t["lo"] <= t["norm"] <= t["hi"]
