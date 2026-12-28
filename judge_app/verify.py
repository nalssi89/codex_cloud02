"""쌓인 자료 전체로 보정의 효과를 재서 web/verification.json에 적는다."""
import json, os, numpy as np, store, score as S
from places import MODEL, LEADS, CITY
def e_shift(O, d):
    """어제(출발일) 기온이 그대로 이어진다고 볼 때의 오차."""
    return np.abs(O[:O.shape[0] - d - 1] - O[d + 1:])[..., S.COMMON].mean(-1)

def main(out=os.path.join(store.HERE, "web/verification.json"), show=True):
    F, P, O, OR = S.arrays(store.load()); B, C, Q = S.hindcast(F, O); r = dict(first=None, temp=[], rain=[]); n = O.shape[0]; names = [m[2] for m in MODEL]
    for d in range(LEADS):
        e = lambda x: np.abs(x - O)[..., S.COMMON].mean(-1)
        raw = np.stack([e(F[m, d]) for m in range(len(MODEL))]); cor = np.stack([e(C[m, d]) for m in range(len(MODEL))]); eq = e(S.mean(F[:, d], 0)); pers = np.full_like(eq, np.nan); pers[d + 1:] = e_shift(O, d)
        use = np.isfinite(cor).mean((1, 2)) > .5; ok = np.isfinite(cor[use]).all(0) & np.isfinite(e(B[d])) & np.isfinite(e(Q[d])) & np.isfinite(pers); m1 = lambda x: float(x[ok].mean()); M = lambda x: np.where(ok, x, np.nan)
        ra = {names[i]: round(m1(raw[i]), 3) for i in np.where(use)[0]}; co = {names[i]: round(m1(cor[i]), 3) for i in np.where(use)[0]}; b = min(ra, key=ra.get); c = min(co, key=co.get); bl = e(B[d])
        hl = [round(float(np.nanmean(np.where(ok, np.abs(x[..., j] - O[..., j]), np.nan))), 3) for j in (24, 25) for x in (F[0, d], B[d])]
        days = np.where(ok.any(1))[0]; r["first"] = r["first"] or str(store.DAY0 + store.dt.timedelta(int(days[0]))); r["last"] = str(store.DAY0 + store.dt.timedelta(int(days[-1])))
        r["temp"].append(dict(lead=d + 1, n=int(ok.sum()), days=len(days), raw=ra, cor=co, best=b, best_cor=c, pick=round(m1(e(Q[d])), 3), mean=round(m1(eq), 3), persist=round(m1(pers), 3), blend=round(m1(bl), 3), hilo_ecmwf_blend=hl,
            vs_best=[round(float(x), 1) for x in S.boot(M(bl), M(raw[names.index(b)]))], vs_pick=[round(float(x), 1) for x in S.boot(M(bl), M(e(Q[d])))], vs_cor=[round(float(x), 1) for x in S.boot(M(bl), M(cor[names.index(c)]))]))
        # 비
        pu = np.isfinite(P[:, d]).mean((1, 2)) > .7; ok = np.isfinite(P[pu, d]).all(0) & np.isfinite(OR); y = OR >= S.WET; V = S.vote(P)[d]
        tb = {names[i]: S.table(P[i, d][ok] >= S.WET, y[ok]) for i in np.where(pu)[0]}; bm = max(tb, key=lambda k: tb[k]["ets"])
        br = lambda q: (np.where(ok, q, np.nan) - np.where(ok, y, np.nan)) ** 2; cl = np.full(OR.shape, y[ok].mean()); one = P[names.index(bm), d] >= S.WET; f = lambda q: round(float(np.nanmean(br(q))), 4)
        bins = [[a, z, int(g.sum()), int(y[g].sum())] for a, z in ((0, .05), (.05, .4), (.4, .7), (.7, .95), (.95, 1.01)) for g in [ok & (V >= a) & (V < z)]]
        r["rain"].append(dict(lead=d + 1, n=int(ok.sum()), days=int(ok.any(1).sum()), wet=int(y[ok].sum()), wetdays=int((y & ok).any(1).sum()), models=tb, best=bm, vote=S.table(V[ok] >= .5, y[ok]), brier=dict(vote=f(V), best=f(one), clim=f(cl)), vs_best=[round(float(q), 1) for q in S.boot(br(V), br(one))], bins=bins))
    json.dump(r, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
    if show:
        for t in r["temp"]: print(t)
        for t in r["rain"]: print({k: v for k, v in t.items() if k != "models"}, {k: (round(v["ets"], 2), v["hit"], v["miss"], v["false"]) for k, v in t["models"].items()})
    return r
if __name__ == "__main__": main()
