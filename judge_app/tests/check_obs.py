"""국제 전문으로 받은 관측을 기상청 원자료와 대조한다. python3 tests/check_obs.py 일자료.txt [시간자료.npz ...]  (일자료: API 허브 kma_sfcdd3)"""
import datetime as dt, os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import store
from places import CITY
A = store.load(); R = store.unpack(A["OR"], 10); O = store.unpack(A["OT"], 100); ix = {c[0]: i for i, c in enumerate(CITY)}; r = []; bad = 0
for l in open(sys.argv[1], encoding="euc-kr", errors="ignore"):
    p = l.split()
    if l[0].isdigit() and int(p[1]) in ix: r.append((R[(dt.date(int(p[0][:4]), int(p[0][4:6]), int(p[0][6:8])) - store.DAY0).days, ix[int(p[1])]], max(0, float(p[38]))))
r = np.array(r); ok = np.isfinite(r[:, 0]); d = (r[ok, 0] >= 1) != (r[ok, 1] >= 1)
print(f"강수 {len(r)}건, 결측 {(~ok).sum()}, 비 온 날(1mm) {(r[:, 1] >= 1).sum()}, 판정 다름 {d.sum()}, 상관 {np.corrcoef(r[ok].T)[0, 1]:.4f}, 평균 차이 {np.abs(np.diff(r[ok])).mean():.2f}mm"); bad += d.sum() > 2
D = []
for f in sys.argv[2:]:
    D.append(O[(dt.date.fromisoformat(os.path.basename(f)[:10]) - store.DAY0).days] - np.load(f)["T"])
if D: D = np.concatenate(D); D = D[np.isfinite(D)]; print(f"기온 {D.size}건, 가장 큰 차이 {np.abs(D).max():.2f}"); bad += np.abs(D).max() > .05
sys.exit(int(bad))
