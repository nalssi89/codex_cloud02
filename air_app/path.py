"""공기 덩이를 바람을 거슬러 따라간다. 구면 위에서 15분 간격, 페터슨(예측-수정) 방법."""
import numpy as np
from fields import LEVELS

LP = np.log(np.array(LEVELS, float))
R = 6.371e6


class Wind:
    def __init__(self, t0, f, sp):
        self.t0, self.f, self.sp = t0, f, sp       # f: (시각, 변수, 고도, 위도, 경도)

    def _grid(self, x):
        lat = np.degrees(np.arcsin(np.clip(x[..., 2], -1, 1)))
        lon = np.degrees(np.arctan2(x[..., 1], x[..., 0])) % 360
        r = np.clip((90 - lat) * 2, 0, self.f.shape[3] - 1.001); c = lon * 2
        j = r.astype(int); i = np.floor(c).astype(int)
        return j, i, r - j, c - i

    def _time(self, h):
        h = np.clip(h / 3, 0, len(self.f) - 1)
        n = min(int(h), max(len(self.f) - 2, 0))
        return n, h - n

    def at(self, h, x, p, n_var=None):
        """시각 h(시간), 위치 x(단위벡터), 기압 p(hPa)에서 모든 변수. 고도는 기압의 로그로 보간."""
        j, i, fj, fi = self._grid(x); n, fn = self._time(h)
        lp = np.log(p)
        k = np.clip(np.searchsorted(-LP, -lp) - 1, 0, len(LP) - 2)
        fk = np.clip((LP[k] - lp) / (LP[k] - LP[k + 1]), 0, 1)
        out = 0
        for a, wa in ((n, 1 - fn), (n + 1, fn)):
            if wa == 0: continue
            for b, wb in ((k, 1 - fk), (k + 1, fk)):
                for c, wc in ((j, 1 - fj), (j + 1, fj)):
                    for d, wd in ((i, 1 - fi), (i + 1, fi)):
                        out = out + self.f[a, :n_var, b, c, d % 720].T.astype('f8') * (wa * wb * wc * wd)
        return out

    def surface(self, h, x):
        j, i, fj, fi = self._grid(x); n, fn = self._time(h)
        out = 0
        for a, wa in ((n, 1 - fn), (n + 1, fn)):
            if wa == 0: continue
            for c, wc in ((j, 1 - fj), (j + 1, fj)):
                for d, wd in ((i, 1 - fi), (i + 1, fi)):
                    out = out + self.sp[a][c, d % 720] * (wa * wc * wd)
        return out

    def speed(self, h, x, p):
        v = self.at(h, x, p, 3)
        s = np.maximum(np.hypot(x[..., 0], x[..., 1]), 1e-9)
        east = np.stack([-x[..., 1] / s, x[..., 0] / s, 0 * s], -1)
        north = np.cross(x, east)
        return (v[0][..., None] * east + v[1][..., None] * north) / R, v[2] / 100


def unit(lat, lon):
    a, b = np.radians(lat), np.radians(lon)
    return np.stack([np.cos(a) * np.cos(b), np.cos(a) * np.sin(b), np.sin(a)], -1)


def latlon(x):
    return np.degrees(np.arcsin(np.clip(x[..., 2], -1, 1))), np.degrees(np.arctan2(x[..., 1], x[..., 0])) % 360


def km(a, b):
    return R / 1000 * 2 * np.arcsin(np.clip(np.linalg.norm(a - b, axis=-1) / 2, 0, 1))


def follow(wind, h, x, p, hours, every=3, dt=900):
    """h(시간)에서 hours만큼 따라간다. 음수면 과거로. 위치·기압을 every시간마다 돌려준다."""
    s = np.sign(hours) * dt
    keep = int(every * 3600 / dt)
    x = np.array(x, float); p = np.minimum(np.array(p, float), wind.surface(h, x) - 5)
    X, P = [x], [p]
    for n in range(int(abs(hours) * 3600 / dt)):
        t0, t1 = h + n * s / 3600, h + (n + 1) * s / 3600
        a, wa = wind.speed(t0, x, p)
        y, q = x + a * s, p + wa * s
        for _ in range(2):
            y /= np.linalg.norm(y, axis=-1, keepdims=True)
            q = np.clip(q, LEVELS[-1], 1050)
            b, wb = wind.speed(t1, y, q)
            y, q = x + (a + b) / 2 * s, p + (wa + wb) / 2 * s
        x = y / np.linalg.norm(y, axis=-1, keepdims=True)
        p = np.clip(q, LEVELS[-1], wind.surface(t1, x) - 5)   # 땅속으로는 내려가지 않는다
        if (n + 1) % keep == 0:
            X.append(x); P.append(p)
    return np.stack(X), np.stack(P)
