"""python3 tests/test_score.py: 미래 관측을 몰래 쓰지 않는지, 답을 아는 자료에서 보정이 맞는지, 화면 자료를 따로 계산해도 같은지."""
import datetime as dt, json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import score as S, store, fetch
from places import MODEL, CITY
A = store.load(); F, P, O, OR = S.arrays(A); B, C, Q = S.hindcast(F, O); bad = []
def ok(n, c, x=""): print("통과" if c else "실패", n, x); c or bad.append(n)
k = 70; O2 = O.copy(); O2[k - 1:] += 50            # 하루 앞 예보의 출발일은 k-1. 그 밤에는 그날 관측이 다 모이지 않지만 앱은 다음 날 아침에 계산한다
B2 = S.hindcast(F, O2)[0]; ok("이틀 앞 이상은 출발일 뒤 관측을 쓰지 않음", np.array_equal(B[1:, k], B2[1:, k], equal_nan=True))
O3 = O.copy(); O3[k:] += 50; ok("하루 앞도 목표일 관측을 쓰지 않음", np.array_equal(B[0, k], S.hindcast(F, O3)[0][0, k], equal_nan=True))
rng = np.random.default_rng(0); T = np.broadcast_to(O[None, None, :60], (2, 5, 60) + O.shape[1:]).copy(); T[0] += 3; T[1] -= 2; G = S.hindcast(T, O[:60])[0]; e = np.abs(G - O[:60])[:, 40:]
ok("일정하게 치우친 예보는 완전히 고침", np.nanmax(e) < 1e-3, f"{np.nanmax(e):.5f}")
x = np.arange(0, 121, 6.); h = np.arange(0, 121.); f = lambda t: 5 * np.sin(2 * np.pi * t / 24); e = np.abs(fetch.smooth(x, f(x), h) - f(h)); ok("6시간 간격을 매시로 잇기(일교차 10℃)", e[3:114].max() < .8 and e[12:108].max() < .4, f"가운데 {e[12:108].max():.2f}, 쓰는 구간 전체 {e[3:114].max():.2f}℃")
# 화면 자료 다시 계산: 배열 함수 없이 하나씩
D = json.load(open(os.path.join(store.HERE, "web/data.json"))); T, OT = store.unpack(A["T"], 100), store.unpack(A["OT"], 100); worst = 0
a, z = [(dt.date.fromisoformat(s) - store.DAY0).days for s in D["win"]]
for d in (0, 2, 4):
    s = D["score"][d]; use = s[0]["order"]
    for c in (0, 5, 11):
        for m in use[:3]:
            v = []
            for day in range(a, z + 1):
                E = [np.mean([abs(float(T[i, day - d - 1, c, d, h]) - float(OT[day, c, h])) for h in (3, 9, 15, 21)]) for i in use]
                if np.isfinite(E).all(): v.append(E[use.index(m)])
            worst = max(worst, abs(np.mean(v) - s[c + 1]["m"][m]))
ok("화면의 평균 오차를 따로 계산", worst < .006, f"차이 {worst:.4f}℃")
n = 0
for i, day in enumerate(D["fc"][0]):
    n += abs(max(day["h"]) - day["hi"]) > 1.5 or day["lo"] > day["hi"] or any(l > h + 1e-6 for l, h in zip(day["a"], day["z"]))
ok("예보의 앞뒤가 맞음", n == 0); sys.exit(len(bad))
