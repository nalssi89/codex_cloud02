"""채점과 보정. 모든 계산은 예보를 낼 때 알 수 있던 관측만 쓴다.
배열 F [모델, 며칠 앞, 날짜, 도시, 26]: 앞 24칸은 매시 기온, 24는 하루 최고, 25는 하루 최저(정시 기온 기준). 날짜는 예보가 가리키는 날."""
import numpy as np
from places import MODEL, LEADS
import store
WIN = 30; NEED = 15; COMMON = [3, 9, 15, 21]      # 모든 모델이 직접 내놓는 시각. 이때만 써야 6시간 간격 모델이 손해 보지 않는다
WET = 1.0                                         # 하루 1mm 이상이면 비(눈)가 온 날

def day(x):
    bad = np.isnan(x).any(-1); hi, lo = x.max(-1), x.min(-1); hi[bad] = lo[bad] = np.nan
    return np.concatenate([x, hi[..., None], lo[..., None]], -1)

def arrays(A):
    T, R = store.unpack(A["T"], 100), store.unpack(A["R"], 10); nm, n, nc = T.shape[:3]; tail = LEADS
    F = np.full((nm, LEADS, n + tail, nc, 24), np.nan, np.float32); P = np.full((nm, LEADS, n + tail, nc), np.nan, np.float32)
    for d in range(LEADS): F[:, d, d + 1:d + 1 + n] = T[:, :, :, d]; P[:, d, d + 1:d + 1 + n] = R[:, :, :, d]
    pad = lambda x: np.concatenate([x, np.full((tail,) + x.shape[1:], np.nan, np.float32)])
    return day(F), P, day(pad(store.unpack(A["OT"], 100))), pad(store.unpack(A["OR"], 10))

def mean(x, ax): 
    n = np.isfinite(x).sum(ax); return np.where(n > 0, np.nansum(x, ax) / np.maximum(n, 1), np.nan)

def correct(F, O, d, k):
    """k일을 가리키는 d+1일 앞 예보의 보정값 [모델, 도시, 26]과 무게 [모델, 도시]. 출발일(k-d-1)까지의 관측만 쓴다."""
    z = k - d; E = F[:, d, max(0, z - WIN):z] - O[None, max(0, z - WIN):z]; n = np.isfinite(E).sum(1)
    b = mean(E, 1); b[n < NEED] = np.nan; v = mean(((E - b[:, None])[..., :24]) ** 2, (1, 3))
    G = F[:, d, k] - b; w = 1 / np.maximum(v, 1e-6); return G, w

def blend(G, w):
    ok = np.isfinite(G); W = np.where(ok, w[..., None], 0); W[~np.isfinite(W)] = 0; s = W.sum(0)
    return np.where(s > 0, (W * np.nan_to_num(G)).sum(0) / np.where(s > 0, s, 1), np.nan)

def hindcast(F, O):
    """날마다 그날의 정보로 만든 예보들 [며칠 앞, 날짜, 도시, 26]."""
    n = F.shape[2]; B = np.full(F.shape[1:], np.nan, np.float32); C = np.full(F.shape, np.nan, np.float32); Q = B.copy()
    for d in range(LEADS):
        for k in range(NEED + d + 1, n):
            G, w = correct(F, O, d, k); C[:, d, k] = G; B[d, k] = blend(G, w)
            z = k - d; a = mean(np.abs(F[:, d, max(0, z - WIN):z] - O[None, max(0, z - WIN):z])[..., COMMON], (1, 3))      # 지난 30일 1위를 그대로 믿기
            for c in range(F.shape[3]):
                if np.isfinite(a[:, c]).any(): Q[d, k, c] = F[np.nanargmin(a[:, c]), d, k, c]
    return B, C, Q

def rank(F, O, d, a, z):
    """a~z일의 하루 평균 오차 [모델, 날짜, 도시]. 모든 모델이 있는 날만 센다. 너무 자주 빠진 모델은 순위에서 뺀다."""
    E = np.abs(F[:, d, a:z] - O[a:z])[..., COMMON].mean(-1); use = np.isfinite(E).mean((1, 2)) >= .7
    ok = np.isfinite(E[use]).all(0); return np.where(ok, E, np.nan), use

def boot(x, y, seed=0, block=5, n=2000):
    """날짜 묶음(5일)을 다시 뽑아 구한 1-평균x/평균y의 95% 구간(%). x,y [날짜, 도시]."""
    g = np.arange(len(x)) // block; u = np.unique(g); s = np.array([[np.nansum(x[g == i]), np.nansum(y[g == i])] for i in u]); r = np.random.default_rng(seed)
    q = s[r.integers(0, len(u), (n, len(u)))].sum(1); return np.percentile(100 * (1 - q[:, 0] / q[:, 1]), [2.5, 97.5])

def vote(P):
    """비(눈)를 예보한 모델의 비율 [며칠 앞, 날짜, 도시]. 로지스틱 회귀로 만든 확률도 시험했지만 이 단순한 표결보다 낫지 않았다."""
    ok = np.isfinite(P); n = ok.sum(0); return np.where(n >= 5, (np.where(ok, P, 0) >= WET).sum(0) / np.maximum(n, 1), np.nan)

def table(f, o):
    h, m, a, n = (f & o).sum(), (~f & o).sum(), (f & ~o).sum(), f.size; r = (h + m) * (h + a) / n
    return dict(hit=int(h), miss=int(m), false=int(a), n=int(n), ets=float((h - r) / (h + m + a - r)))
