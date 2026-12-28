"""기상가뭄(SPI6) 확률: 이미 온 비 + 과거 해들이 같은 날짜 뒤에 실제로 받은 비. 강수 예보는 쓰지 않는다."""
import numpy as np, pandas as pd
from scipy import stats

import fetch_obs

Q1 = stats.norm.cdf(-1)
REF = (1991, 2020)


def matrix():
    d = fetch_obs.load()
    p = d.pivot(index="date", columns="STN", values="PRCP").sort_index()
    p = p.reindex(pd.date_range(p.index[0], p.index[-1]))
    return p


class Rain:
    """일강수 누적합. total(a, b)는 a일부터 b일까지(양 끝 포함) 합."""
    def __init__(self, p):
        self.t0, self.t1, self.stn = p.index[0], p.index[-1], list(p.columns)
        self.c = np.vstack([np.zeros(p.shape[1]), np.nancumsum(p.values, 0)])
        self.n = np.vstack([np.zeros(p.shape[1]), np.cumsum(np.isnan(p.values), 0)])

    def total(self, a, b):
        i, j = (a - self.t0).days, (b - self.t0).days + 1
        if i < 0 or b > self.t1:
            return np.full(len(self.stn), np.nan)
        # 6개월에 이틀까지의 결측은 허용한다(월 1일 결측 허용과 비슷한 수준).
        return np.where(self.n[j] - self.n[i] <= 2, self.c[j] - self.c[i], np.nan)


def shift(day, year_from, year_to, end=False):
    """같은 날짜를 다른 해로 옮긴다. end면 월말은 월말로(2월 28일 → 윤년 29일)."""
    y = day.year + year_to - year_from
    if end and day.is_month_end:
        return pd.Timestamp(y, day.month, 1) + pd.offsets.MonthEnd(0)
    return pd.Timestamp(y, day.month, min(day.day, pd.Timestamp(y, day.month, 1).days_in_month))


def window(end):
    """end로 끝나는 6개월 창의 첫날."""
    return end - pd.DateOffset(months=6) + pd.Timedelta(days=1) if not end.is_month_end else \
        (end + pd.Timedelta(days=1)) - pd.DateOffset(months=6)


def fit(x):
    """지점별 감마분포(Thom 1958 근사, SPI 표준 절차)와 무강수 비율. x: (해, 지점)"""
    y = np.where(x > 0, x, np.nan)
    zero = (x <= 0).sum(0) / (~np.isnan(x)).sum(0)
    mean = np.nanmean(y, 0)
    A = np.log(mean) - np.nanmean(np.log(y), 0)
    a = (1 + np.sqrt(1 + 4 * A / 3)) / (4 * A)
    return zero, a, mean / a


def climatology(rain, end, years, skip=()):
    a = window(end)
    return np.array([rain.total(shift(a, end.year, y), shift(end, end.year, y, True)) if y not in skip
                     else np.full(len(rain.stn), np.nan) for y in years])


def threshold(clim, q=Q1):
    z, a, b = fit(clim)
    return stats.gamma.ppf(np.maximum(0, (q - z) / (1 - z)), a, scale=b)


def spi(value, clim):
    z, a, b = fit(clim)
    return stats.norm.ppf(np.clip(z + (1 - z) * stats.gamma.cdf(value, a, scale=b), 1e-4, 1 - 1e-4))


def scenarios(rain, issue, end, years):
    """issue 다음 날부터 end까지의 비를 과거 각 해에서 그대로 가져온다. (해, 지점)"""
    a = issue + pd.Timedelta(days=1)
    return np.array([rain.total(shift(a, end.year, y), shift(end, end.year, y, True)) for y in years])


def month_end(day, k):
    """day가 속한 달부터 k달 뒤의 말일."""
    return day + pd.offsets.MonthEnd(0) + pd.offsets.MonthEnd(k) if k else day + pd.offsets.MonthEnd(0)


def logit(p):
    p = np.clip(p, 0.01, 0.99)
    return np.log(p / (1 - p))
