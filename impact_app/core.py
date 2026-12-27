"""극한지수와 영향 확률의 계산식. 검증과 운영이 같은 함수를 쓴다."""
import numpy as np

THETA = (np.arange(400) + 0.5) / 400 * np.pi / 2
P = np.sin(THETA) ** 2          # 1/sqrt(p(1-p)) 가중을 없애는 치환


def efi(members, clim):
    """EFI = 2/pi * ∫ (p - Ff(p)) / sqrt(p(1-p)) dp. members, clim: 1차원."""
    m, c = np.sort(members[np.isfinite(members)]), clim[np.isfinite(clim)]
    if len(m) < 10 or len(c) < 100: return np.nan
    q = np.quantile(c, P)
    # 같은 값(예: 비 0mm)은 절반씩 나눠 센다
    F = 0.5 * (np.searchsorted(m, q, "left") + np.searchsorted(m, q, "right")) / len(m)
    Fc = np.sort(c); G = 0.5 * (np.searchsorted(Fc, q, "left") + np.searchsorted(Fc, q, "right")) / len(c)
    return float(np.clip(4 / np.pi * np.mean(G - F) * np.pi / 2, -1, 1))


def sot(members, clim, upper=True):
    """꼬리 이동 지수: 앙상블 상위 10%가 기후 상위 1%를 넘으면 양수."""
    m, c = members[np.isfinite(members)], clim[np.isfinite(clim)]
    if len(m) < 10 or len(c) < 100: return np.nan
    a, b, f = (.99, .90, .90) if upper else (.01, .10, .10)
    d = np.quantile(c, a) - np.quantile(c, b)
    return float((np.quantile(m, f) - np.quantile(c, a)) / d) if abs(d) > 1e-6 else np.nan


def rh(t, td):
    e = lambda x: np.exp(17.625 * x / (243.04 + x))
    return np.clip(100 * e(td) / e(t), 1, 100)


def feels(ta, r):
    """기상청 여름철 체감온도 (Stull 습구온도)."""
    tw = (ta*np.arctan(0.151977*np.sqrt(r+8.313659)) + np.arctan(ta+r) - np.arctan(r-1.67633)
          + 0.00391838*r**1.5*np.arctan(0.023101*r) - 4.686035)
    return -0.2442 + 0.55399*tw + 0.45535*ta - 0.0022*tw**2 + 0.00278*tw*ta + 3.0


# key: (이름, 분야, 필요한 변수, 사건 함수(v, 월), 달, 기준 설명, 공식 기준 여부)
ALL = tuple(range(1, 13)); WARM = (5, 6, 7, 8, 9); COLD = (10, 11, 12, 1, 2, 3, 4)
IMPACTS = {
    "pipe":  ("수도 동파", "시설", lambda v: v["tmin"] < -10, COLD, "최저기온 −10℃ 미만", "서울시 동파 경계 단계의 기온"),
    "cold":  ("한파", "건강", lambda v: v["tmin"] <= -12, COLD, "최저기온 −12℃ 이하", "기상청 한파주의보의 기온"),
    "ice":   ("빙판길", "교통", lambda v: (v["tmin"] <= 0) & (v["rain"] >= 1), COLD, "강수 1mm 이상이고 최저기온 0℃ 이하", None),
    "snow":  ("대설", "교통", lambda v: v["snow"] >= 5, COLD, "하루 새로 쌓인 눈 5cm 이상", "기상청 대설주의보의 적설"),
    "wind":  ("강풍 피해", "시설", lambda v: v["gust"] >= 20, ALL, "순간풍속 20m/s 이상", "기상청 강풍주의보(육상)의 순간풍속"),
    "work":  ("고소작업 위험", "산업", lambda v: v["gust"] >= 15, ALL, "순간풍속 15m/s 이상", None),
    "fire":  ("산불·건조", "산림", lambda v: v["erh"] <= 35, ALL, "실효습도 35% 이하", "기상청 건조주의보의 실효습도"),
    "rain":  ("호우 침수", "시설", lambda v: v["rain"] >= 80, ALL, "하루 강수 80mm 이상", None),
    "wet":   ("야외활동 차질", "생활", lambda v: v["rain"] >= 10, ALL, "하루 강수 10mm 이상", None),
    "heat":  ("폭염", "건강", lambda v: v["feel"] >= 33, WARM, "최고 체감온도 33℃ 이상", "기상청 폭염주의보의 체감온도"),
    "night": ("열대야", "건강", lambda v: v["tmin"] >= 25, WARM, "최저기온 25℃ 이상", "기상청 열대야주의보의 기본 기온"),
    "frost": ("농작물 언 피해", "농업", lambda v: v["tmin"] <= 0, (4, 5, 10), "4·5·10월 최저기온 0℃ 이하", None),
}


def members_to_vars(raw):
    """앙상블 원자료(K, m, m/s) → 관측과 같은 뜻의 변수. 배열 모양은 그대로."""
    tx, tn = raw["tx"] - 273.15, raw["tn"] - 273.15
    r = rh(raw["t15"] - 273.15, raw["td"] - 273.15)
    g = np.fmax.reduce([raw[k] for k in ("g0", "g1", "g2", "g3") if k in raw])
    p = np.maximum((raw["p1"] - raw["p0"]) * 1000, 0)
    return {"tmax": tx, "tmin": tn, "gust": g, "rain": p, "rhmin": r}
