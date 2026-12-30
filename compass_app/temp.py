"""다음 달 기온: 여러 기관 계절예측 평균을 관측에 회귀해 확률로 바꾼다. 온난화 추세만 쓴 예보와 비교해 채점한다."""
import numpy as np, pandas as pd
from scipy import stats

import drought, fetch_obs, fetch_seas

MODE = "both"   # 화면에 쓰는 방식: 온난화 추세 + 계절예측
# 화면에 쓰는 기관. ECMWF·프랑스·이탈리아·독일·캐나다 단순 평균은 ECMWF 하나보다 낫지 않았다(-2%, 95% 범위 -3~0%).
USE = ["ecmwf"]
SEASON = lambda m: [(m - 2) % 12 + 1, m, m % 12 + 1]   # 앞뒤 한 달씩 묶어 표본을 늘린다


def monthly(col="TA"):
    """지점별 월평균(또는 월합계). 이틀 넘게 빠진 달은 결측."""
    d = fetch_obs.load()
    p = d.pivot(index="date", columns="STN", values=col).sort_index()
    g = p.resample("MS")
    v = g.mean() if col == "TA" else g.sum()
    dim = pd.Series(v.index.days_in_month, v.index)
    return v.where(g.count().ge(dim - 2, axis=0))


def table(models=None):
    """기관·발표월·목표월별 앙상블 평균. 열: centre init lead target t p"""
    out = []
    for c in models or USE:
        for f in sorted(fetch_seas.OUT.glob(f"{c}*.csv")):
            d = pd.read_csv(f, parse_dates=["init"])
            out.append(d.assign(centre=c))
    d = pd.concat(out).drop_duplicates(["centre", "init", "lead"], keep="last")
    # 발표월의 1일로 맞춘 뒤(기관에 따라 초기일이 다르다) lead 1 = 발표한 달
    m0 = d.init.dt.to_period("M")
    d["init"] = m0.dt.to_timestamp()
    d["target"] = (m0 + (d.lead - 1).astype(int)).dt.to_timestamp()
    return d


def anomalies(d, var, train_until, n_min=15):
    """기관·목표월·선행시간별로 훈련 해(목표연도 < train_until)의 평균을 빼고 기관끼리 평균한다."""
    d = d.assign(m=d.target.dt.month)
    base = d[d.target.dt.year < train_until].groupby(["centre", "lead", "m"])[var].agg(["mean", "count"]).reset_index()
    x = d.merge(base[base["count"] >= n_min], on=["centre", "lead", "m"])
    x["a"] = x[var] - x["mean"]
    return x.groupby(["lead", "target"]).a.mean()


def regress(X, y, x0):
    """최소제곱 예측분포(정규 근사): 평균과, 모수 불확실성을 더한 표준편차."""
    A = np.c_[np.ones(len(y)), X]; a0 = np.r_[1, x0]
    G = np.linalg.pinv(A.T @ A); w = G @ A.T @ y
    r = y - A @ w; s2 = (r @ r) / max(len(y) - A.shape[1], 1)
    return a0 @ w, np.sqrt(s2 * (1 + a0 @ G @ a0)), w


def predict(obs, sig, year, month, mode):
    """obs: 전국(또는 지점) 월평균 Series, sig: anomalies()의 한 선행시간 Series. mode: clim, trend, model, both"""
    tr = obs[(obs.index.year < year) & obs.index.month.isin(SEASON(month))].dropna()
    base = obs[(obs.index.year < year)].groupby(obs[(obs.index.year < year)].index.month).mean()
    a = tr - base.reindex(tr.index.month).values
    t0 = pd.Timestamp(year, month, 1)
    feats, x0 = [], []
    if mode in ("trend", "both"):
        feats.append(tr.index.year.values - 2010.); x0.append(year - 2010.)
    if mode in ("model", "both"):
        s = sig.reindex(tr.index); ok = s.notna().values
        a = a[ok]; feats = [f[ok] for f in feats] + [s[ok].values]; x0.append(sig.get(t0, np.nan))
    if mode == "clim":
        x = obs[(obs.index.year < year) & (obs.index.month == month)].dropna()
        return base[month], x.std(ddof=1) * np.sqrt(1 + 1 / len(x))
    mu, sd, _ = regress(np.column_stack(feats), a.values, np.array(x0))
    return base[month] + mu, sd


def crps(mu, sd, y):
    z = (y - mu) / sd
    return sd * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))
