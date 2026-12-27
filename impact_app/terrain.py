"""표고 타일(z=8, dem.npz) → 남한 주변 지형 격자(int16, base64)"""
import sys, math, json, base64, numpy as np
z = np.load(sys.argv[1]); im = z["im"]; n = 2 ** int(z["z"]) * 256
la = np.linspace(38.75, 33.05, 286); lo = np.linspace(125.7, 129.75, 163)
x = (lo + 180) / 360 * n - z["x0"] * 256; y = (1 - np.arcsinh(np.tan(np.radians(la))) / math.pi) / 2 * n - z["y0"] * 256
h = np.zeros((len(la), len(lo)))
for a in range(-1, 2):
    for b in range(-1, 2): h += im[np.clip((y + a).astype(int), 0, im.shape[0]-1)][:, (x + b).astype(int)] / 9
LA, LO = np.meshgrid(la, lo, indexing='ij'); h[(LO > 129.12) & (LA < 34.9)] = -1      # 쓰시마는 뺀다
h = np.where(h <= 0.5, -1, h).round().astype("<i2")
json.dump({"la": [38.75, 33.05], "lo": [125.7, 129.75], "ny": len(la), "nx": len(lo), "h": base64.b64encode(h.tobytes()).decode()}, open(sys.argv[2], "w"))
q = h >= 0; t = ((q[:-1,:-1] + q[1:,:-1] + q[:-1,1:] + q[1:,1:]) > 0).sum() * 2; print(h.shape, h.max(), "삼각형", t)
