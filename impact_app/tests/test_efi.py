"""1번 항목: 정규분포를 s만큼 옮긴 사례에서 EFI를 해석식(수치적분)과 비교."""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/..")
import numpy as np; from scipy import stats; from core import efi
c = stats.norm.ppf((np.arange(20000) + .5) / 20000); m = stats.norm.ppf((np.arange(5000) + .5) / 5000); e = []
for s in (-3, -2, -1, -.5, 0, .5, 1, 2, 3):
    q = np.sin((np.arange(200000) + .5) / 200000 * np.pi / 2) ** 2
    e.append(abs(efi(m + s, c) - 2 * np.mean(q - stats.norm.cdf(stats.norm.ppf(q) - s))))
print("최대 오차", round(max(e), 5)); assert max(e) <= .02
