"""새 예보와 관측을 받아 채점하고 web/data.json을 만든다. 사용: python3 build.py [--offline]"""
import datetime as dt, json, os, sys
import numpy as np
import score as S, store, verify
from places import CITY, MODEL, LEADS
r1 = lambda x, k=1: None if x is None or not np.isfinite(x) else round(float(x), k)

def forecast(F, P, O, d0):
    """가장 최근 출발(모델 6개 이상)의 보정 예보. d0는 출발일 순번."""
    out = []; V = S.vote(P)
    for c in range(len(CITY)):
        days = []
        for d in range(LEADS):
            k = d0 + d + 1; G, w = S.correct(F, O, d, k); b = S.blend(G, w)[c]; ok = np.isfinite(G[:, c, 0]) & np.isfinite(w[:, c])
            days.append(dict(hi=r1(b[24]), lo=r1(b[25]), h=[r1(x) for x in b[:24]], a=[r1(x) for x in np.nanmin(G[ok, c, :24], 0)], z=[r1(x) for x in np.nanmax(G[ok, c, :24], 0)], m=int(ok.sum()),
                             wet=[None if not np.isfinite(x) else r1(x) for x in P[:, d, k, c]], v=r1(V[d, k, c], 3)))
        out.append(days)
    return out

def main(offline=False):
    log = [] if offline else store.update()
    A = store.load(); F, P, O, OR = S.arrays(A); n = A["OT"].shape[0]; have = (A["T"] != store.NO).any((2, 3, 4)); d0 = max(i for i in range(n) if have[:, i].sum() >= 6)
    B, C, Q = S.hindcast(F, O); ver = verify.main(show=False); day = lambda i: str(store.DAY0 + dt.timedelta(int(i)))
    seen = [k for k in range(n) if np.isfinite(O[k][:, S.COMMON]).all(-1).mean() > .8]; last = seen[-1]; a, z = last - S.WIN + 1, last + 1
    # 순위: 지역 0은 전국 평균, 그 뒤는 도시 순서
    score = []
    for d in range(LEADS):
        E, use = S.rank(F, O, d, a, z); b = np.abs(B[d, a:z] - O[a:z])[..., S.COMMON].mean(-1); b = np.where(np.isfinite(E[use]).all(0), b, np.nan); X = np.concatenate([E, b[None]]); reg = []
        for g in range(len(CITY) + 1):
            Y = S.mean(X, 2) if g == 0 else X[:, :, g - 1]; m = S.mean(Y, 1); o = [i for i in np.argsort(np.where(np.isfinite(m[:-1]), m[:-1], 99)) if np.isfinite(m[i])]
            ci = S.boot(Y[o[0]][:, None], Y[o[1]][:, None]); reg.append(dict(m=[r1(x, 2) for x in m], d=[[None if not np.isfinite(x) else int(round(float(x) * 10)) for x in y] for y in Y], order=[int(i) for i in o], sure=bool(ci[0] > 0), n=int(np.isfinite(Y[o[0]]).sum())))
        score.append(reg)
    # 보정 예보의 최고·최저 오차: 열 번 중 여덟 번은 이 안에 든다
    band = [[r1(np.nanquantile(np.abs(B[d, :, :, j] - O[..., j]), .8)) for j in (24, 25)] for d in range(LEADS)]
    data = dict(made=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), base=day(d0), first=day(d0 + 1), obs_to=day(last), win=[day(a), day(last)], models=[[m[1], m[2]] for m in MODEL], city=[c[1] for c in CITY],
                missing=[MODEL[i][1] for i in range(len(MODEL)) if not have[i, d0]], fc=forecast(F, P, O, d0), band=band, score=score, common=S.COMMON)
    p = os.path.join(store.HERE, "web/data.json"); json.dump(data, open(p + ".new", "w"), ensure_ascii=False, separators=(",", ":"), allow_nan=False); os.replace(p + ".new", p)
    for l in log: print(l)
    print(f"출발 {day(d0)} 밤 9시, 모델 {have[:, d0].sum()}개, 관측 {day(last)}까지")
if __name__ == "__main__": main("--offline" in sys.argv)
