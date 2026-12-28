"""받은 예보와 관측을 archive.npz 하나에 쌓는다. 사용: python3 store.py [며칠 전까지 다시 볼지]
T [모델, 출발일, 도시, 며칠 앞, 시각] 기온(0.01도), R [모델, 출발일, 도시, 며칠 앞] 하루 강수(0.1mm), OT·OR 관측. 빈 값은 -32768."""
import concurrent.futures as C, datetime as dt, json, os, sys
import numpy as np
import fetch
from places import CITY, MODEL, LEADS
HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, "archive.npz"); CELL = os.path.join(HERE, "cells.json")
DAY0 = dt.date(2026, 9, 24); NO = -32768       # 공개 저장소에 남아 있던 첫날

def pack(a, k): return np.where(np.isfinite(a), np.clip(np.round(np.nan_to_num(a) * k), -32000, 32000), NO).astype(np.int16)
def unpack(a, k): return np.where(a == NO, np.nan, a / k).astype(np.float32)
def shape(n): return dict(T=(len(MODEL), n, len(CITY), LEADS, 24), R=(len(MODEL), n, len(CITY), LEADS), OT=(n, len(CITY), 24), OR=(n, len(CITY)))

def load(n=0):
    A = dict(np.load(FILE)) if os.path.exists(FILE) else {k: np.full(s, NO, np.int16) for k, s in shape(1).items()}
    n = max(n, A["OT"].shape[0])
    for k, s in shape(n).items():
        B = np.full(s, NO, np.int16); w = tuple(slice(0, x) for x in A[k].shape); B[w] = A[k]; A[k] = B
    return A

def save(A):
    np.savez_compressed(FILE + ".new.npz", **A); os.replace(FILE + ".new.npz", FILE)

def update(now=None, back=10, workers=12):
    now = now or dt.datetime.now(dt.timezone.utc); today = (now + dt.timedelta(hours=9)).date(); last = (now - dt.timedelta(hours=12)).date()
    n = (today - DAY0).days; A = load(n); log = []
    if not os.path.exists(CELL): json.dump(fetch.cells(), open(CELL, "w"), ensure_ascii=False)
    cell = json.load(open(CELL)); first = max(0, n - back)
    # 관측은 하루 전체가 빠졌거나 시간 자료가 덜 찬 날만, 예보는 빠진 출발일만 받는다
    obs = [i for i in range(first, n) if (A["OR"][i] == NO).any() or (A["OT"][i] == NO).mean() > .02]
    runs = [(mi, i) for mi in range(len(MODEL)) for i in range(first, (last - DAY0).days + 1) if i < n and (A["T"][mi, i] == NO).all()]
    def fc(a):
        mi, i = a; m = MODEL[mi][0]
        try: T, R = fetch.run(m, DAY0 + dt.timedelta(i), cell[m]); A["T"][mi, i] = pack(T, 100); A["R"][mi, i] = pack(R, 10)
        except Exception as e: log.append(f"{MODEL[mi][2]} {DAY0 + dt.timedelta(i)} 예보 없음: {type(e).__name__}")
    with C.ThreadPoolExecutor(workers) as e: list(e.map(fc, runs))
    save(A)
    if obs:
        i, j = obs[0], obs[-1]
        try: T, R = fetch.observed(DAY0 + dt.timedelta(i), DAY0 + dt.timedelta(j)); A["OT"][i:j + 1] = pack(T, 100); A["OR"][i:j + 1] = pack(R, 10); save(A)
        except Exception as e: log.append(f"{DAY0 + dt.timedelta(i)}부터 관측 없음: {e}")
    return log
if __name__ == "__main__":
    for l in update(back=int(sys.argv[1]) if len(sys.argv) > 1 else 10): print(l)
