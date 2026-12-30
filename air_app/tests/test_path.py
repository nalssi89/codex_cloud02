"""경로 계산식 점검: 답을 아는 바람에서 맞는 곳으로 가는가, 갔다가 돌아오면 제자리인가."""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import path as P
from fields import LEVELS, ROWS

lat = np.radians(90 - np.arange(ROWS) / 2)[:, None]; lon = np.radians(np.arange(720) / 2)[None]


def wind(u, v, w=0., nt=17):
    f = np.zeros((nt, 3, 8, ROWS, 720), 'f4'); f[:, 0], f[:, 1], f[:, 2] = u, v, w
    return P.Wind(None, f, np.full((nt, ROWS, 720), 1020., 'f4'))


def test_solid_rotation():
    # 축이 45도 기운 강체 회전: 정답은 회전행렬
    U, a = 30., np.radians(45)
    w = wind(U * (np.cos(lat) * np.cos(a) + np.sin(lat) * np.cos(lon) * np.sin(a)), -U * np.sin(lon) * np.sin(a))
    x0 = P.unit(np.array([37.5, 60., 85.]), np.array([127., 100., 40.]))
    X, _ = P.follow(w, 48, x0, np.full(3, 700.), -48)
    k = np.array([-np.sin(a), 0, np.cos(a)]); th = -U * 48 * 3600 / P.R
    y = x0 * np.cos(th) + np.cross(k, x0) * np.sin(th) + (x0 @ k)[:, None] * k * (1 - np.cos(th))
    e = P.km(X[-1], y); print('강체 회전 오차 km', e.round(2)); assert e.max() < 10      # 이동 거리 5184km


def test_vertical():
    w = wind(np.zeros((1, 1)), 0., .1)
    _, p = P.follow(w, 24, P.unit(np.array([37.]), np.array([127.])), np.array([850.]), -24)
    assert abs(p[-1, 0] - (850 - .1 * 86400 / 100)) < .1
    _, p = P.follow(wind(0., 0., -1.), 24, P.unit(np.array([37.]), np.array([127.])), np.array([850.]), -24)
    assert p.max() <= 1015.001                                                            # 지면 아래로 가지 않음


def test_interp_levels():
    f = np.zeros((2, 3, 8, ROWS, 720), 'f4'); f[:, 0] = np.log(np.array(LEVELS))[None, :, None, None]
    v = P.Wind(None, f, np.full((2, ROWS, 720), 1020., 'f4')).at(1.5, P.unit(np.array([10.2, 88.]), np.array([359.9, 3.])), np.array([777., 333.]))
    assert np.allclose(v[0], np.log([777, 333]), atol=1e-4)


if __name__ == '__main__':
    test_solid_rotation(); test_vertical(); test_interp_levels(); print('통과')
