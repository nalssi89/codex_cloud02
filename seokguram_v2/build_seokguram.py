"""
석굴암 v2 — 처음부터 다시 만든 모델 (Blender 4.2+ / 5.x, numpy)

  Blender -b -P build_seokguram.py -- --views front,section --samples 128 --res 1600 1000 \
          --out ./renders --save ./seokguram_v2.blend

돌 하나하나를 실제 부재처럼 따로 만들고 모서리를 깎았다. 치수 단위는 당척(TR = 0.297 m).
본존과 부조는 실물 사진에서 추정한 깊이(assets/*.npz)로 만든다.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
ASSETS = os.path.join(HERE, "assets")
TR = 0.297
R_BASE, R = 12 * TR, 12.25 * TR            # 안상석 / 판석 원 반경
BASE_H, SLAB_H, SLAB_T, HEAD_H = 3 * TR, 9 * TR, 1.3 * TR, 1.5 * TR
SLAB_TOP = BASE_H + SLAB_H                 # 3.56
HEAD_TOP = SLAB_TOP + HEAD_H               # 4.01
NICHE_H = 4.5 * TR
SPRING = HEAD_TOP + NICHE_H                # 5.35 돔이 시작되는 높이
ENT_Y = -10.5 * TR
COR_X, COR_Y1 = 6 * TR, ENT_Y - 9 * TR
ANT_X, ANT_Y1 = 11.25 * TR, COR_Y1 - 4.63
GAP = math.acos(-ENT_Y / R)                # 입구가 차지하는 반각
BUD_Y, PED_H = 0.6, 1.6
rng = np.random.default_rng(7)


# ------------------------------------------------------------------ mesh tools
def coll(name):
    c = bpy.data.collections.get(name)
    if not c:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def obj_from(name, V, F, mat, col, smooth=False, bevel=0.0, seg=2):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", np.full(len(me.polygons), smooth))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    coll(col).objects.link(ob)
    if bevel:
        m = ob.modifiers.new("Bevel", 'BEVEL')
        m.width, m.segments, m.limit_method, m.angle_limit = bevel, seg, 'ANGLE', math.radians(40)
        m.harden_normals = False
    return ob


def fast_mesh(name, V, Q, mat, col):
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel())
    me.loops.add(Q.size); me.loops.foreach_set("vertex_index", Q.astype(np.int32).ravel()); me.polygons.add(len(Q))
    me.polygons.foreach_set("loop_start", np.arange(0, Q.size, 4, dtype=np.int32)); me.polygons.foreach_set("loop_total", np.full(len(Q), 4, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(Q), bool)); me.update(calc_edges=True); me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); coll(col).objects.link(ob); return ob


def grid_quads(n, m, keep=None):
    i = np.arange(n*m).reshape(n, m); Q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1)
    return Q.reshape(-1, 4) if keep is None else Q[keep[:-1, :-1] & keep[1:, :-1] & keep[1:, 1:] & keep[:-1, 1:]]


_rel = None
def height(name):
    """assets/reliefs.npz 의 높이맵. '-이름'이면 좌우를 뒤집는다."""
    global _rel
    if _rel is None: _rel = np.load(os.path.join(ASSETS, "reliefs.npz"))
    H = _rel[name.lstrip("-")].astype(np.float32) / 65535 * 1.6 - .2
    return H[:, ::-1] if name[0] == "-" else H


class Pile:
    """같은 종류의 부재를 한 오브젝트로 모은다."""
    def __init__(s): s.V, s.F = [], []

    def add(s, V, F):
        o = len(s.V); s.V.extend(V); s.F.extend([tuple(i + o for i in f) for f in F])

    def make(s, name, mat, col, **k): return obj_from(name, s.V, s.F, mat, col, **k)


def lattice(fn, nu, nv, nw=1):
    """매개변수 상자 (u,v,w in 0..1) → 겉면만 있는 닫힌 블록."""
    idx, V, F = {}, [], []
    def vid(i, j, k):
        if (i, j, k) not in idx:
            idx[i, j, k] = len(V); V.append(fn(i / nu, j / nv, k / nw))
        return idx[i, j, k]
    for k in (0, nw):
        for i in range(nu):
            for j in range(nv):
                F.append((vid(i, j, k), vid(i+1, j, k), vid(i+1, j+1, k), vid(i, j+1, k)))
    for j in (0, nv):
        for i in range(nu):
            for k in range(nw):
                F.append((vid(i, j, k), vid(i+1, j, k), vid(i+1, j, k+1), vid(i, j, k+1)))
    for i in (0, nu):
        for j in range(nv):
            for k in range(nw):
                F.append((vid(i, j, k), vid(i, j+1, k), vid(i, j+1, k+1), vid(i, j, k+1)))
    return V, F


def pol(a, r, z): return (r * math.cos(a), r * math.sin(a), z)


def ring_block(a0, a1, r0, r1, z0, z1, g=0.004, nu=6):
    """곡면 석재 하나. g: 이웃 돌과의 줄눈."""
    d = g / r0
    return lattice(lambda u, v, w: pol(a0 + d + (a1 - a0 - 2 * d) * u, r0 + (r1 - r0) * w, z0 + (z1 - z0) * v), nu, 1)


def ring_profile(a0, a1, prof, g=0.004, nu=8):
    """(r,z) 단면을 원호를 따라 돌려 만든 몰딩 부재."""
    n, V, F = len(prof), [], []
    d = g / prof[0][0]
    for i in range(nu + 1):
        a = a0 + d + (a1 - a0 - 2 * d) * i / nu
        V += [pol(a, r, z) for r, z in prof]
    for i in range(nu):
        for j in range(n):
            k = (j + 1) % n
            F.append((i*n + j, i*n + k, (i+1)*n + k, (i+1)*n + j))
    F += [tuple(range(n)), tuple(nu*n + j for j in range(n))]
    return V, F


class Wall:
    """평평한 벽의 국소좌표: s=수평, d=방 안쪽, z=위."""
    def __init__(s, p, inward):
        s.p = Vector((*p, 0)); s.n = Vector((*inward, 0)).normalized(); s.t = Vector((0, 0, 1)).cross(s.n)   # t: 벽을 마주 본 사람의 오른쪽
    def __call__(s, h, d, z): return tuple(s.p + s.t * h + s.n * d + Vector((0, 0, z)))
    def vec(s, h, d, z):
        return np.stack([s.p.x + s.t.x*h + s.n.x*d, s.p.y + s.t.y*h + s.n.y*d, z], -1)
    def box(s, h0, h1, d0, d1, z0, z1):
        return lattice(lambda u, v, w: s(h0 + (h1-h0)*u, d0 + (d1-d0)*w, z0 + (z1-z0)*v), 1, 1)
    def profile(s, h0, h1, prof):
        n = len(prof); V = [s(h, d, z) for h in (h0, h1) for d, z in prof]
        return V, [(j, (j+1) % n, n + (j+1) % n, n + j) for j in range(n)] + [tuple(range(n)), tuple(range(n, 2*n))]


class Curve:
    """곡면 벽의 국소좌표 (s = 호 길이)."""
    def __init__(s, a, r): s.a, s.r = a, r
    def __call__(s, h, d, z): return pol(s.a - h / s.r, s.r - d, z)
    def vec(s, h, d, z):
        a = s.a - h / s.r; return np.stack([(s.r - d)*np.cos(a), (s.r - d)*np.sin(a), z], -1)


def tube(path, r, n=8, closed=True):
    P = [Vector(p) for p in path]; m = len(P); V, F = [], []
    for i, p in enumerate(P):
        t = (P[(i+1) % m] - P[i-1]).normalized() if closed or 0 < i < m-1 else (P[min(i+1, m-1)] - P[max(i-1, 0)]).normalized()
        a = t.orthogonal().normalized(); b = t.cross(a)
        if i:
            a = (pa - t * pa.dot(t)).normalized(); b = t.cross(a)
        pa = a
        V += [tuple(p + (a * math.cos(q) + b * math.sin(q)) * r) for q in np.linspace(0, math.tau, n, endpoint=False)]
    for i in range(m if closed else m - 1):
        k = (i + 1) % m
        F += [(i*n + j, i*n + (j+1) % n, k*n + (j+1) % n, k*n + j) for j in range(n)]
    return V, F


def grid_disc(h, rad, nr=120, nt=512):
    """높이함수 h(r,θ)로 새긴 원판 (국소 xy, z=높이)."""
    r = np.linspace(0.0, 1, nr + 1)[1:] * rad; t = np.linspace(0, math.tau, nt, endpoint=False)
    RR, TT = np.meshgrid(r, t, indexing='ij'); Z = h(RR, TT)
    V = np.stack([RR*np.cos(TT), RR*np.sin(TT), Z], -1).reshape(-1, 3).tolist() + [[0, 0, float(h(np.array(0.), np.array(0.)))]]
    F = [(i*nt + j, (i+1)*nt + j, (i+1)*nt + (j+1) % nt, i*nt + (j+1) % nt) for i in range(nr-1) for j in range(nt)]
    F += [(nr*nt, j, (j+1) % nt) for j in range(nt)]
    return V, F


def lathe(prof, h=None, nt=720, sub=10):
    """(r,z) 단면 회전체. h(s,θ)로 표면에 꽃잎을 새긴다."""
    P = np.array(prof, float); pts = []
    for a, b in zip(P[:-1], P[1:]):
        pts += [a + (b-a) * q for q in np.linspace(0, 1, sub, endpoint=False)]
    pts = np.array(pts + [P[-1]]); t = np.linspace(0, math.tau, nt, endpoint=False)
    S = np.linspace(0, len(prof)-1, len(pts))
    r = pts[:, :1] + (h(S[:, None], t[None]) if h else 0.0) + 0 * t[None]
    V = np.stack([r*np.cos(t), r*np.sin(t), np.repeat(pts[:, 1:], nt, 1)], -1).reshape(-1, 3).tolist()
    m = len(pts)
    F = [(i*nt+j, i*nt+(j+1) % nt, (i+1)*nt+(j+1) % nt, (i+1)*nt+j) for i in range(m-1) for j in range(nt)]
    return V, F + [tuple(range(nt)), tuple(range((m-1)*nt, m*nt))]


def sstep(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)


def petal(u, v, tip=1.0):
    """연꽃잎 하나의 높이. u: -1..1 폭, v: 0(뿌리)..1(끝). 겹테두리와 가운데 볼록."""
    w = 0.96 * np.sqrt(np.clip(1 - np.clip((v - 0.55) / 0.45, 0, 1) ** 2.4, 0, 1))   # 끝이 둥근 윤곽
    e = np.abs(u) / np.maximum(w, 1e-3)
    body = sstep(1.0, 0.86, e) * sstep(1.0, 0.95, v)
    lobes = np.exp(-((np.abs(u) - 0.40) / 0.24) ** 2) * sstep(0.05, 0.25, v) * sstep(0.88, 0.62, v)
    lip = np.exp(-((e - 0.84) / 0.07) ** 2)
    return body * (0.45 + 0.55 * lobes + 0.25 * lip * tip)


# ------------------------------------------------------------------ materials
def granite(name, base, stain=0.5, bump=1.0, grain=1.0, k=1.0):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    bs = N["Principled BSDF"]; geo = N.new("ShaderNodeNewGeometry")
    def noise(scale, det, rough=0.6):
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = det; n.inputs["Roughness"].default_value = rough
        L.new(geo.outputs["Position"], n.inputs["Vector"]); return n.outputs[0]
    def ramp(src, a, b, ca, cb):
        r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements
        e[0].position, e[1].position, e[0].color, e[1].color = a, b, (*ca, 1), (*cb, 1)
        L.new(src, r.inputs[0]); return r.outputs[0]
    def mul(a, b, f=1.0):
        x = N.new("ShaderNodeMixRGB"); x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = f
        L.new(a, x.inputs[1]); L.new(b, x.inputs[2]); return x.outputs[0]
    W = (1, 1, 1)
    c = ramp(noise(1.3, 6), .35, .68, [v*.80 for v in base], [min(1, v*1.12) for v in base])
    c = mul(c, ramp(noise(95*grain, 3, .7), .36, .50, (.34, .32, .30), W), .8*k)      # 흑운모 알갱이
    c = mul(c, ramp(noise(48*grain, 3, .7), .40, .62, (.80, .77, .72), W), .9*k)      # 장석 얼룩
    c = mul(c, ramp(noise(2.6, 9, .72), .50, .72, W, (.78, .60, .42)), stain) # 철분 얼룩
    rnd = N.new("ShaderNodeNewGeometry")                                       # 돌마다 다른 색
    c = mul(c, ramp(rnd.outputs["Random Per Island"], 0, 1, (.80, .78, .75), W), .9)
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.samples = 4; ao.inputs["Distance"].default_value = .10
    c = mul(c, ramp(ao.outputs["AO"], .35, .85, (.36, .32, .28), W), .75)      # 틈새 때
    L.new(c, bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value = .86
    add = N.new("ShaderNodeMath"); add.operation = 'MULTIPLY_ADD'; add.inputs[1].default_value = .35
    L.new(noise(130*grain, 3, .7), add.inputs[0]); L.new(noise(22*grain, 6, .65), add.inputs[2])
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = .008 * bump; bp.inputs["Strength"].default_value = .55
    L.new(add.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], bs.inputs["Normal"])
    return m


# ------------------------------------------------------------------ parts
def ansang_path(W, w, d=0.0, z0=0.17, z1=0.74):
    """안상(眼象): 위쪽이 꽃잎처럼 굴곡진 창 모양 윤곽."""
    hw = w / 2; pts = [(-hw*.80, z0), (hw*.80, z0)]
    for q in np.linspace(0, 1, 10): pts.append((hw*(.80 + .16*math.sin(q*math.pi/2)), z0 + (z1-z0)*.72*q))
    xs = np.linspace(.96, -.96, 61)
    for x in xs:
        cusp = abs(math.sin(x * math.pi * 1.55)) * .055
        pts.append((hw*x, z1 - .055 + cusp - .10*max(0, abs(x)-.7)/.26))
    for q in np.linspace(1, 0, 10): pts.append((-hw*(.80 + .16*math.sin(q*math.pi/2)), z0 + (z1-z0)*.72*q))
    return [W(x, d, z) for x, z in pts]


def base_profile(r):   # 안상석 단면: 아래위 띠가 살짝 나온다
    return [(r-.03, 0), (r-.03, .12), (r+.012, .135), (r+.012, .775), (r-.03, .79), (r-.03, BASE_H), (r+.446, BASE_H), (r+.446, 0)]


def flat_base(): return [(r_, z) for r_, z in ((.03, 0), (.03, .12), (-.012, .135), (-.012, .775), (.03, .79), (.03, BASE_H), (-.446, BASE_H), (-.446, 0))]


def slab_front(W, w, relief, mat, col, depth):
    """판석 앞면에 실제 부조 사진에서 추정한 높이를 새긴다."""
    H = height(relief); n, m = H.shape; m_ = .035
    h = np.linspace(-w/2 + m_, w/2 - m_, m)[None].repeat(n, 0); z = np.linspace(SLAB_TOP - m_, BASE_H + m_, n)[:, None].repeat(m, 1)
    fast_mesh("부조_" + relief, W.vec(h, H*depth - .003, z).reshape(-1, 3), grid_quads(n, m), mat, col)


RELIEFS = ["indra", "manjusri"] + [f"disciple{i}" for i in range(1, 6)] + ["guanyin"] + \
          [f"disciple{i}" for i in range(6, 11)] + ["samantabhadra", "brahma"]


def rotunda(M):
    a0, span = -math.pi/2 + GAP, math.tau - 2*GAP
    base, slab, head, line = Pile(), Pile(), Pile(), Pile()
    for i in range(10):
        a, b = a0 + span*i/10, a0 + span*(i+1)/10
        base.add(*ring_profile(a, b, base_profile(R_BASE), nu=14))
    for i in range(20):
        a = a0 + span*(i+.5)/20
        line.add(*tube(ansang_path(Curve(a, R_BASE+.012), span/20*R_BASE*.90), .009, 6))
    for i in range(15):
        a, b = a0 + span*i/15, a0 + span*(i+1)/15
        slab.add(*ring_block(a, b, R, R+SLAB_T, BASE_H, SLAB_TOP, .006, 10))
        slab_front(Curve((a+b)/2, R), (b-a)*R, RELIEFS[14-i], M["slab"], "주실", .15)
    r, z = R, SLAB_TOP
    prof = [(r-.02, z), (r-.02, z+.13), (r-.07, z+.16), (r-.07, z+.30), (r-.11, z+.33), (r-.11, z+HEAD_H), (r+.6, z+HEAD_H), (r+.6, z)]
    for i in range(12): head.add(*ring_profile(a0-.03 + (span+.06)*i/12, a0-.03 + (span+.06)*(i+1)/12, prof, nu=12))
    base.make("안상석", M["wall"], "주실", bevel=.010)
    slab.make("판석", M["slab"], "주실", bevel=.010)
    head.make("이맛돌", M["wall"], "주실", bevel=.012)
    line.make("안상_테두리", M["slab"], "주실", smooth=True)


def niches(M):
    """감실 10개: 덮개돌에 둥근 홍예를 파낸다."""
    unit, r0, r1 = (4.1 + 1.25) * TR / R, R - .03, R + .78
    half = .36                                         # 광배 양옆 벽의 반각
    cutters, blocks, line = Pile(), Pile(), Pile()
    for s in (-1, 1):
        for k in range(5):
            a = math.pi/2 + s*(half + unit*(k+.5))
            blocks.add(*ring_block(a-unit/2, a+unit/2, r0, r1, HEAD_TOP, SPRING, .004, 12))
            hw, zb, zt = 4.1*TR/2, HEAD_TOP + .015, SPRING - .17
            out = [(-hw, zb), (hw, zb)]
            for q in np.linspace(0, math.pi/2, 14):    # 어깨가 둥근 홍예, 가운데는 완만한 활
                out.append((hw - .27*(1-math.cos(q)), zt - .33 + .27*math.sin(q)))
            for x in np.linspace(hw-.27, -(hw-.27), 16)[1:-1]:
                out.append((x, zt - .06 + .06*(1-(x/(hw-.27))**2)))
            for q in np.linspace(math.pi/2, 0, 14):
                out.append((-(hw - .27*(1-math.cos(q))), zt - .33 + .27*math.sin(q)))
            n = len(out); V = [Curve(a, r)(x, 0, z) if j else pol(a - x/R, r, z) for j, r in enumerate((R-.4, R+.62)) for x, z in out]
            V = [pol(a - x/R, r, z) for r in (R-.4, R+.62) for x, z in out]
            cutters.add(V, [tuple(range(n)), tuple(range(n, 2*n))] + [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)])
            if k < 4:                                  # 감실 상 8구 (2구는 예부터 비어 있다)
                nm = ("n3", "n4", "-n3", "-n4")[(k + (s > 0)) % 4]; H = height(nm); n_, m_ = H.shape; W = Curve(a, R + .30)
                fw = 1.02 * m_ / n_; hh, zz = np.meshgrid(np.linspace(-fw/2, fw/2, m_), np.linspace(HEAD_TOP + 1.03, HEAD_TOP + .005, n_))
                fast_mesh("감실상", W.vec(hh, H*.24, zz).reshape(-1, 3), grid_quads(n_, m_, H > -.15), M["slab"], "주실")
            edge = [pol(a - x*1.09/R, r0, z + (.05 if z > zt-.34 else 0)) for x, z in out[1:]] + [pol(a + hw*1.09/R, r0, zb)]
            line.add(*tube(edge, .008, 6, closed=False))
    # 광배 자리의 벽과 입구 위 벽
    walls = Pile()
    walls.add(*ring_block(math.pi/2-half, math.pi/2+half, r0, r1, HEAD_TOP, SPRING, .004, 12))
    e = half + unit*5; f0 = math.pi/2 + e; f1 = 2.5*math.pi - e
    for a, b in ((f0, 1.5*math.pi-GAP*.93), (1.5*math.pi+GAP*.93, f1)):
        walls.add(*ring_block(a, b, r0, r1, HEAD_TOP, SPRING, .004, 6))
    ob = blocks.make("감실", M["wall"], "주실")
    cu = cutters.make("감실_자르개", M["wall"], "주실"); cu.hide_render = True; cu.hide_viewport = True
    b = ob.modifiers.new("Niche", 'BOOLEAN'); b.object, b.operation, b.solver = cu, 'DIFFERENCE', 'EXACT'
    v = ob.modifiers.new("Bevel", 'BEVEL'); v.width, v.segments, v.limit_method = .010, 2, 'ANGLE'
    walls.make("감실띠_벽", M["wall"], "주실", bevel=.012)
    line.make("감실_테두리", M["wall"], "주실", smooth=True)


def lotus_disc(rad, n, inner, plain=True):
    def h(r, t):
        x = r / rad
        u = ((t * n / math.tau) % 1) * 2 - 1
        p = petal(u, np.clip((x - inner) / (.955 - inner), 0, 1)) * (x > inner)
        ring = np.exp(-((x - inner + .012) / .014) ** 2) + .8*np.exp(-((x - .982) / .012) ** 2)
        return .075*p*rad + .022*ring*rad + (0 if plain else .10*rad*sstep(inner, inner*.55, x))
    return h


def halo(M):
    rad, z = 1.12, HEAD_TOP + 1.30
    T = Matrix.Translation((0, R - .20, z)) @ Matrix.Rotation(math.pi/2, 4, 'X')
    V, F = grid_disc(lotus_disc(rad, 28, .69), rad, 150, 896)
    obj_from("광배", V, F, M["slab"], "주실", smooth=True).matrix_world = T
    V, F = lattice(lambda u, v, w: (0, 0, 0), 1, 1)
    side = Pile(); n = 128
    side.add([(rad*math.cos(q), rad*math.sin(q), h) for h in (0.004, -.42) for q in np.linspace(0, math.tau, n, endpoint=False)],
             [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)] + [tuple(range(n, 2*n))])
    side.make("광배_몸", M["slab"], "주실").matrix_world = T


def dome(M):
    """판석 5단 + 위 3단 사이의 쐐기돌 30개 + 연화 덮개돌."""
    cap = 1.24; rd = R - .03; phi1 = math.acos(cap / rd); n = 5
    st, we = Pile(), Pile()
    P = [phi1 * i / n for i in range(n + 1)]
    def sph(a, ph, r): return (r*math.cos(ph)*math.cos(a), r*math.cos(ph)*math.sin(a), SPRING + r*math.sin(ph))
    for k in range(n):
        cnt = (13, 12, 10, 10, 10)[k]; off = (.3, .7, 0, .5, 0)[k]
        for j in range(cnt):
            da = math.tau / cnt; a = (j + off) * da; w = 0
            if k >= 2: w = .15 / (rd * math.cos((P[k]+P[k+1])/2))      # 쐐기돌이 들어갈 틈
            g = .005 / rd
            st.add(*lattice(lambda u, v, x: sph(a + w + g + (da - 2*w - 2*g)*u, P[k] + g + (P[k+1]-P[k]-2*g)*v,
                                               rd + .42*x + .012*math.sin(3*a+k)), 10, 6))
            if k >= 2:
                pm, hh = (P[k]+P[k+1])/2, (P[k+1]-P[k])/2 - .006
                def f(u, v, x, a=a, pm=pm, hh=hh, w=w):
                    r = rd - .20 + 2.1*x                                # 안쪽 머리만 .2 m 내밀고 밖으로 길게 뻗음
                    s = 1 - .10*(x == 0)
                    c = Vector(sph(a, pm, 1)) - Vector((0, 0, SPRING)); tz = Vector((-math.sin(a), math.cos(a), 0)); up = c.cross(tz)
                    p = Vector((0, 0, SPRING)) + c*r + tz*((u-.5)*.285*s) + up*((v-.5)*2*hh*rd*.98*s)
                    return tuple(p)
                we.add(*lattice(f, 1, 1))
    st.make("돔_판석", M["wall"], "돔", bevel=.014)
    we.make("돔_쐐기돌", M["slab"], "돔", bevel=.035, seg=4)
    V, F = grid_disc(lambda r, t: -lotus_disc(cap+.05, 16, .36, False)(r, t) - .035*0, cap + .05, 150, 640)
    zc = SPRING + rd*math.sin(phi1) + .06
    # 덮개돌은 실제로 세 조각으로 갈라져 있다
    V = np.array(V); th = np.arctan2(V[:, 1], V[:, 0]); r = np.hypot(V[:, 0], V[:, 1])
    for q in (.4, 2.3, 4.6):
        d = np.abs(np.angle(np.exp(1j*(th - q - .10*np.sin(r*6))))) * r
        V[:, 2] += .05*np.exp(-(d/.010)**2)
    V[:, 2] += zc
    obj_from("연화_덮개돌", V, F, M["slab"], "돔", smooth=True)
    back = Pile(); back.add(*ring_block(0, math.pi, .001, cap+.35, zc+.06, zc+.7, 0, 32)); back.add(*ring_block(math.pi, math.tau, .001, cap+.35, zc+.06, zc+.7, 0, 32))
    back.make("덮개돌_몸", M["wall"], "돔")


def pedestal(M):
    T = Matrix.Translation((0, BUD_Y, 0)); mk = lambda *a, **k: setattr(obj_from(*a, **k), "matrix_world", T)
    def low(s, t):
        return .075*petal(((t*20/math.tau) % 1)*2-1, np.clip((s-3)/3, 0, 1)) * (s >= 3) * (s <= 6)
    # 아래에서 위로: 지대 → 복련 → 받침단
    prof = [(1.72, 0), (1.72, .25), (1.70, .27), (1.18, .60), (1.0, .60), (1.0, .60), (1.0, .60)]
    prof = [(1.72, 0), (1.74, .02), (1.74, .24), (1.72, .26), (1.55, .27)]
    mk("대좌_지대", *lathe(prof, nt=256, sub=4), M["slab"], "대좌", smooth=False)
    def h_low(s, t):
        v = np.clip(1 - s/3.0, 0, 1)                    # 꽃잎 끝이 아래
        return .085*petal(((t*24/math.tau) % 1)*2-1, v)
    mk("대좌_복련", *lathe([(1.50, .27), (1.46, .36), (1.32, .45), (1.10, .52), (1.10, .56), (1.02, .565), (1.02, .60)], h_low, sub=16), M["slab"], "대좌", smooth=True)
    def h_up(s, t):
        v = np.clip((s-2)/3.0, 0, 1)
        return .075*petal(((t*24/math.tau) % 1)*2-1, v) * (s >= 2)
    mk("대좌_앙련", *lathe([(1.0, 1.06), (1.0, 1.10), (1.04, 1.105), (1.14, 1.20), (1.26, 1.32), (1.32, 1.43)], h_up, sub=16), M["slab"], "대좌", smooth=True)
    mk("대좌_상면", *lathe([(1.33, 1.43), (1.39, 1.44), (1.40, 1.46), (1.40, 1.57), (1.385, PED_H), (1.30, PED_H)], nt=256, sub=4), M["slab"], "대좌", smooth=False)
    c = Pile(); r_in, r_out = .70, .86
    def octo(r, z0, z1, rot=math.pi/8):
        V = [(r*math.cos(rot+i*math.pi/4), r*math.sin(rot+i*math.pi/4), z) for z in (z0, z1) for i in range(8)]
        return V, [tuple(range(8)), tuple(range(8, 16))] + [(i, (i+1) % 8, 8+(i+1) % 8, 8+i) for i in range(8)]
    c.add(*octo(r_in, .59, 1.07)); c.add(*octo(.93, .595, .64)); c.add(*octo(.93, 1.02, 1.065))
    for i in range(8):                                   # 모서리 기둥 8개
        a = math.pi/8 + i*math.pi/4
        def f(u, v, w, a=a):
            q = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-q.y, q.x, 0))
            return tuple(q*(r_in - .08 + .20*w) + s*((u-.5)*.15) + Vector((0, 0, .63 + .40*v)))
        c.add(*lattice(f, 1, 1))
    ob = c.make("대좌_중대", M["slab"], "대좌", bevel=.010); ob.matrix_world = T


def straight(W, L, names, P, eaves, mat):
    """전실·비도의 평평한 벽."""
    n = len(names); w = L / n
    for i, nm in enumerate(names):
        h0 = -L/2 + i*w
        P["base"].add(*W.profile(h0+.003, h0+w-.003, flat_base()))
        P["slab"].add(*W.box(h0+.003, h0+w-.003, -SLAB_T, 0, BASE_H, SLAB_TOP))
        Wi = lambda h, d, z, c=h0+w/2: W(c + h, d, z)
        P["line"].add(*tube(ansang_path(Wi, w*.90, -.012), .009, 6))
        Wc = Wall((0, 0), W.n[:2]); Wc.p = W.p + W.t*(h0 + w/2)
        slab_front(Wc, w, nm, mat, "전실·비도", .23 if "vajra" in nm else .17)
    if eaves:
        P["head"].add(*W.box(-L/2, L/2, -.55, .20, SLAB_TOP, SLAB_TOP+.36))
        for i in range(n):                                # 머릿돌: 안팎으로 교차해 내민다
            c = -L/2 + (i+.5)*w
            pr = [(.62, SLAB_TOP+.10), (.62, SLAB_TOP+.42), (-1.0, SLAB_TOP+.42), (-1.0, SLAB_TOP+.02), (.50, SLAB_TOP+.02)]
            P["head"].add(*W.profile(c-.21, c+.21, pr))
    else:
        P["head"].add(*W.box(-L/2, L/2, -.6, .05, SLAB_TOP, HEAD_TOP))
        P["head"].add(*W.box(-L/2, L/2, -.6, -.02, HEAD_TOP+.004, SPRING-.10))


def approach(M):
    P = {k: Pile() for k in ("base", "slab", "head", "line")}
    yc, L = (ENT_Y + COR_Y1)/2, ENT_Y - COR_Y1
    # 사진을 구하지 못한 상(지국천·다문천, 팔부신중 3구)은 다른 상을 좌우로 뒤집어 대신했다
    lay = (("king1", "king2"), ("-king2", "-king1"))
    gua = (("guardian7", "guardian6", "guardian3", "guardian2"), ("guardian4", "-guardian3", "-guardian7", "-guardian2"))
    ya, La = (COR_Y1 + ANT_Y1)/2, COR_Y1 - ANT_Y1
    for s, ks, g, v in ((-1, lay[0], gua[0], "vajra1"), (1, lay[1], gua[1], "vajra2")):
        straight(Wall((s*COR_X, yc), (-s, 0)), L - .01, ks, P, False, M["slab"])
        straight(Wall((s*ANT_X, ya), (-s, 0)), La - .01, g, P, True, M["slab"])
        x0, x1 = COR_X + .012, ANT_X - .012
        straight(Wall((s*(x0+x1)/2, COR_Y1 - .012), (0, -1)), x1 - x0, [v], P, True, M["slab"])
        W = Wall((s*(ANT_X-.42), ANT_Y1 - .012), (0, -1))   # 전실 앞끝의 꺾인 기단석
        P["base"].add(*W.box(-.42, .42, -.42, 0, 0, BASE_H))
        # 주실 입구에서 판석이 접히는 자리
        P["slab"].add(*lattice(lambda u, q, w, s=s: (s*(COR_X+.02+.55*u), ENT_Y+.02+.40*w, HEAD_TOP*q), 1, 1))
    # 비도 천장
    for i in range(3):
        y = COR_Y1 + L*(i+.5)/3
        P["head"].add(*lattice(lambda u, v, w: ((u-.5)*2*(COR_X+.55), y+(w-.5)*(L/3-.008), SPRING-.095+.42*v), 1, 1))
    for k, nm, mt, kw in (("base", "안상석", "wall", dict(bevel=.010)), ("slab", "판석", "slab", dict(bevel=.010)),
                          ("head", "처마돌", "wall", dict(bevel=.016)), ("line", "안상_테두리", "slab", dict(smooth=True))):
        if P[k].V: P[k].make("전실비도_" + nm, M[mt], "전실·비도", **kw)
    pillars(M)


def pillars(M):
    y, x = ENT_Y + .30, COR_X - .26
    oc = lambda r: (lambda t: r*math.cos(math.pi/8)/np.cos((t + math.pi/8) % (math.pi/4) - math.pi/8))   # 팔각 단면 반지름
    for s in (-1, 1):
        T = Matrix.Translation((s*x, y, 0)); o = oc(.215)
        prof = [(0, 0), (0, SLAB_TOP - .02)]
        nt, zs = 160, np.linspace(0, SLAB_TOP-.02, 60); t = np.linspace(0, math.tau, nt, endpoint=False)
        V = [(o(q)*math.cos(q), o(q)*math.sin(q), z) for z in (zs[0], zs[-1]) for q in t]
        F = [(j, (j+1) % nt, nt+(j+1) % nt, nt+j) for j in range(nt)] + [tuple(range(nt)), tuple(range(nt, 2*nt))]
        obj_from("팔각기둥", V, F, M["slab"], "입구").matrix_world = T
        def hp(n, up):
            return lambda S, q: .05*petal(((q*n/math.tau) % 1)*2-1, np.clip(S/3 if up else 1-S/3, 0, 1))
        obj_from("기둥_연화받침", *lathe([(.36, .0), (.34, .10), (.28, .18), (.23, .22)], hp(10, False), nt=400, sub=14), M["slab"], "입구", smooth=True).matrix_world = T
        zc = 1.70
        obj_from("기둥_연화띠_하", *lathe([(.23, zc-.20), (.27, zc-.15), (.31, zc-.08), (.32, zc-.02)], hp(10, True), nt=400, sub=14), M["slab"], "입구", smooth=True).matrix_world = T
        obj_from("기둥_연화띠_상", *lathe([(.32, zc+.02), (.31, zc+.08), (.27, zc+.15), (.23, zc+.20)], hp(10, False), nt=400, sub=14), M["slab"], "입구", smooth=True).matrix_world = T
        obj_from("기둥_띠", *lathe([(.23, zc-.03), (.335, zc-.02), (.335, zc+.02), (.23, zc+.03)], nt=160, sub=1), M["slab"], "입구").matrix_world = T
        # 첨차석: 아랫모서리가 둥글게 깎인 받침돌
        c = Pile(); z0, z1, hw = SLAB_TOP-.03, HEAD_TOP, .60
        W = Wall((s*x, y), (0, -1))
        side = [(-hw, z1), (-hw, z0+.24)] + [(-hw+.30*(1-math.cos(q)), z0+.24-.24*math.sin(q)) for q in np.linspace(0, math.pi/2, 9)[1:]]
        side += [(-a, b) for a, b in side[::-1]]; n = len(side)
        for d0, d1, lift, sc in ((-.27, .27, 0, 1.0),):
            V = [W(a*sc, d, b+lift) for d in (d0, d1) for a, b in side]
            c.add(V, [tuple(range(n)), tuple(range(n, 2*n))] + [(i, (i+1) % n, n+(i+1) % n, n+i) for i in range(n)])
        c.add(*W.box(-.24, .24, -.24, .24, HEAD_TOP+.004, HEAD_TOP+.52))
        c.make("첨차석", M["wall"], "입구", bevel=.014)
    # 두 기둥 사이에 걸친 홍예석 (세 토막)
    a = Pile(); span, rise = x - .22, .42; rho = (span**2 + rise**2)/(2*rise); am = math.asin(span/rho); cz = HEAD_TOP + .03 + rise - rho
    for i in range(3):
        q0, q1 = -am + 2*am*i/3, -am + 2*am*(i+1)/3
        a.add(*lattice(lambda u, v, w: ((rho+.34*v)*math.sin(q0+.002+(q1-q0-.004)*u), y+(w-.5)*.46, cz+(rho+.34*v)*math.cos(q0+.002+(q1-q0-.004)*u)), 14, 1))
    a.make("홍예석", M["wall"], "입구", bevel=.014)


def floors(M):
    p = Pile(); s = .62
    for i in range(-7, 8):
        for j in range(-19, 7):
            x, y = i*s, j*s
            if math.hypot(x, y) < R_BASE+.2 or (y < ENT_Y+.5 and abs(x) < (COR_X if y > COR_Y1 else ANT_X)+.1 and y > ANT_Y1-.8):
                dz = float(rng.uniform(-.004, 0)); e = .004
                p.add(*lattice(lambda u, v, w: (x+(u-.5)*(s-2*e), y+(w-.5)*(s-2*e), dz-.12*(1-v)), 1, 1))
    p.make("바닥돌", M["floor"], "바닥", bevel=.008)


def buddha(M):
    """본존불: 정면 사진에서 추정한 깊이(앞면) + 옆모습 사진에 맞춰 부풀린 뒷면을 이어 붙인 닫힌 입체."""
    D = np.load(os.path.join(ASSETS, "buddha.npz")); n, m = D["shape"]; px = float(D["px"])
    K = np.unpackbits(D["mask"])[:n*m].reshape(n, m).astype(bool)
    zf, zb = [(D[k].astype(np.float32) - 5000) / 20000 for k in ("front", "back")]
    j, i = np.meshgrid(np.arange(m), np.arange(n)); row = i * 900 / m; cx = 458 * m / 900
    X = (j - cx) * px; seat = 792
    up = (seat - row) * px * m / 900; low = np.clip(row - seat, 0, None) * px * m / 900
    Z = np.where(row < seat, up, .012 - .10*low) + PED_H          # 무릎 아래 옷자락은 좌대 위에 눕힌다
    adv = low * 1.0
    F = np.stack([X, BUD_Y + 1.12 - zf - adv, Z], -1); B = np.stack([X, BUD_Y + 1.12 - zb - adv*.4, Z], -1)
    q = grid_quads(n, m, K); N = n*m
    E = np.concatenate([q[:, [a, (a+1) % 4]] for a in range(4)]); key = np.sort(E, 1); key = key[:, 0].astype(np.int64)*N + key[:, 1]
    _, inv, cnt = np.unique(key, return_inverse=True, return_counts=True); rim = E[cnt[inv] == 1]
    P = np.concatenate([F.reshape(-1, 3), B.reshape(-1, 3)])
    nb = np.zeros((2*N, 3)); c = np.zeros(2*N); e2 = np.concatenate([rim, rim[:, ::-1]]); e2 = np.concatenate([e2, e2 + N])
    for _ in range(25):                                            # 윤곽선의 계단을 다듬는다
        nb[:] = 0; c[:] = 0; np.add.at(nb, e2[:, 0], P[e2[:, 1]]); np.add.at(c, e2[:, 0], 1); k = c > 0; P[k] = .5*P[k] + .5*nb[k]/c[k][:, None]
    Q = np.concatenate([q, q[:, ::-1] + N, np.stack([rim[:, 1], rim[:, 0], rim[:, 0] + N, rim[:, 1] + N], -1)])
    used, Q = np.unique(Q, return_inverse=True)
    fast_mesh("본존불", P[used], Q.reshape(-1, 4), M["buddha"], "본존")


# ------------------------------------------------------------------ light, camera
def light(name, kind, loc, tgt, power, color, size, cone=60):
    d = bpy.data.lights.new(name, kind); d.energy, d.color = power, color
    if kind == 'AREA': d.size = size
    else: d.shadow_soft_size = size
    if kind == 'SPOT': d.spot_size, d.spot_blend = math.radians(cone), .7
    o = bpy.data.objects.new(name, d); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); coll("조명").objects.link(o); return o


VIEWS = {   # 위치, 바라볼 점, 렌즈, 숨길 컬렉션
    "front":   ((0, ANT_Y1+1.0, 1.62), (0, 0, 2.55), 25, ()),
    "inside":  ((-.6, -2.75, 1.55), (.1, 1.2, 4.0), 17, ()),
    "dome":    ((0, -1.6, 1.2), (0, -.2, 9), 14, ()),
    "buddha":  ((0, -3.05, 3.05), (0, .6, 3.12), 25, ()),
    "face":    ((-.5, -2.4, 4.05), (.04, .6, 4.36), 58, ()),
    "side":    ((-3.0, -1.35, 2.7), (0, .7, 3.1), 24, ()),
    "wall":    ((1.5, -1.5, 2.3), (-2.6, 2.3, 2.75), 24, ()),
    "back":    ((0, -1.4, 3.6), (0, 3.6, 4.55), 26, ()),
    "above":   ((4.6, -15.5, 11.5), (0, -2.6, 1.9), 33, ("돔",)),
    "outside": ((7.5, -9.5, 13.0), (0, .3, 6.3), 38, ()),
}


def scene_setup():
    warm = (1, .87, .70)
    light("주광_앞", 'SPOT', (-2.35, -1.75, 1.0), (.15, .5, 3.35), 620, warm, .12, 85)     # 참고 사진처럼 왼쪽 아래에서 비스듬히
    light("보조광", 'SPOT', (.9, ENT_Y-1.2, 2.2), (0, .4, 3.2), 170, (1, .93, .84), .3, 60)
    light("비도_빛", 'AREA', (0, COR_Y1+.7, 4.6), (0, COR_Y1+.4, 0), 45, warm, .8)
    light("주실_윗빛", 'AREA', (0, -.6, 7.4), (0, .3, 0), 70, (1, .92, .82), 2.0)
    light("뒷벽_빛", 'SPOT', (-.9, 1.9, 1.5), (0, 3.6, 4.4), 170, warm, .2, 110)
    light("전실_빛", 'AREA', (0, ANT_Y1-2.5, 7.0), (0, COR_Y1, 1.6), 650, (1, .95, .88), 4.0)
    light("바깥_키", 'AREA', (-9, -12, 17), (0, -2, 3), 3200, (1, .96, .9), 5.0)
    w = bpy.data.worlds.new("World"); bpy.context.scene.world = w
    if not w.node_tree: w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.015, .015, .017, 1)
    for n, (loc, tgt, lens, _) in VIEWS.items():
        c = bpy.data.cameras.new(n); c.lens, c.clip_start = lens, .05
        o = bpy.data.objects.new("CAM_"+n, c); o.location = loc
        o.rotation_euler = (Vector(tgt)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); coll("카메라").objects.link(o)
    bpy.context.scene.camera = bpy.data.objects["CAM_front"]


def main():
    av = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    get = lambda k, n, d: av[av.index(k)+1:av.index(k)+1+n] if k in av else d
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = {"wall": granite("화강암_벽", (.50, .45, .385), .5, 1.0, 1.5, .85), "slab": granite("화강암_판석", (.57, .52, .455), .4, .7, 1.9, .7),
         "floor": granite("화강암_바닥", (.30, .275, .24), .5), "buddha": granite("화강암_본존", (.70, .65, .575), .18, .45, 2.6, .5)}
    for f in (rotunda, niches, halo, dome, pedestal, approach, floors, buddha): f(M)
    scene_setup()
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    sc.cycles.samples = int(get("--samples", 1, ["128"])[0]); sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5
    rx, ry = get("--res", 2, ["1600", "1000"]); sc.render.resolution_x, sc.render.resolution_y = int(rx), int(ry)
    sc.view_settings.view_transform = 'AgX'
    for lk in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: sc.view_settings.look = lk; break
        except TypeError: pass
    try:                                                   # 맥에서는 Metal GPU
        pr = bpy.context.preferences.addons['cycles'].preferences
        for t in ('METAL', 'OPTIX', 'CUDA', 'HIP'):
            try: pr.compute_device_type = t; break
            except TypeError: pass
        pr.get_devices()
        if any(d.type != 'CPU' for d in pr.devices):
            for d in pr.devices: d.use = True
            sc.cycles.device = 'GPU'
    except Exception as e: print("GPU 설정 생략:", e)
    if "--save" in av: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(get("--save", 1, None)[0]))
    out = get("--out", 1, ["renders"])[0]
    for v in filter(None, get("--views", 1, [""])[0].split(",")):
        sc.camera = bpy.data.objects["CAM_"+v]
        for c in bpy.data.collections: c.hide_render = c.name in VIEWS[v][3]
        bpy.data.objects["바깥_키"].hide_render = v not in ("above", "outside")
        sc.render.filepath = os.path.join(os.path.abspath(out), v + ".png"); bpy.ops.render.render(write_still=True)
    print("[석굴암] 완료")


if __name__ == "__main__":
    main()
