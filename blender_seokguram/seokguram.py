"""
석굴암(石窟庵) 절차적 모델링 스크립트 — Blender 4.x / 5.x

구성
  - 전실(前室): 팔부신중 부조 8구, 금강역사 2구, 목조 지붕
  - 비도(扉道): 사천왕 부조 4구, 팔각 돌기둥 2개
  - 주실(主室): 원형 평면(판석 원 반경 12¼ 당척 ≈ 3.64 m), 벽면 부조 15구
               (범천·제석천, 문수·보현보살, 십대제자, 십일면관음),
               감실 10개, 뒷벽 연화 광배
  - 돔 천장: 5단 판석 + 주먹돌(돌못) 30개 + 연화 덮개돌
  - 본존불: 음함수(SDF) 조각 — 항마촉지인, 편단우견 가사와 옷주름, 나발(螺髮), 연화대좌
  - 부조상: 입체로 조각한 뒤 깊이를 눌러 만든 돋을새김 (제자·보살·천부·사천왕·금강역사·팔부신중)

사용법
  1) Blender GUI: Scripting 탭에서 이 파일을 열고 ▶ Run Script
     → 장면만 생성 (F12로 렌더)
  2) 터미널(맥):
     /Applications/Blender.app/Contents/MacOS/Blender -b -P seokguram.py -- \
         --render --views main,inside,ref,face,cutaway --samples 128 --res 1920 1080 \
         --out ./renders --save ./seokguram.blend
"""

import bpy
import bmesh
import math
import numpy as np
import os
import sys
from mathutils import Matrix, Vector, Euler

# ---------------------------------------------------------------------------
# 치수 — 윤재신(2020) 「석굴암의 돌은 말한다」의 3D 스캔 실측·설계 치수 기반
#   1 당척(唐尺, TR) ≈ 29.7 cm (요네다 미요지 추정치를 따름)
#   [실측] 논문 수치 / [추정] 자료가 없어 비례로 잡은 값
# ---------------------------------------------------------------------------
TR = 0.297
R_BASE = 12.0 * TR      # [실측] 주실 안상석(기단석) 원 반경 12 TR ≈ 3.56 m
R = 12.25 * TR          # [실측] 불상판석·이맛돌 원 반경 12¼ TR (안상석보다 ¼ TR 뒤물림)
BASE_H = 3.0 * TR       # [실측] 안상석 높이 3 TR ≈ 0.89 m, 두께 1.5 TR
PANEL_H = 9.0 * TR      # [실측] 불상판석 높이 9 TR ≈ 2.67 m, 폭 4 TR
PANEL_W = 4.0 * TR
PANEL_T = 1.3 * TR      # [실측] 판석 두께 약 39 cm
LINTEL_H = 1.5 * TR     # [실측] 이맛돌 높이 1.5 TR
NICHE_H = 4.5 * TR      # [실측] 감실 높이 4.5 TR, 바닥 = 이맛돌 윗면
NICHE_W = 4.1 * TR      # [실측] 감실 내부 폭 121.4 cm
NICHE_POST = 1.25 * TR  # [실측] 감실 기둥 전면 폭 37.2 cm
PANEL_TOP = BASE_H + PANEL_H          # 3.56 m
LINTEL_TOP = PANEL_TOP + LINTEL_H     # 4.01 m
WALL_H = LINTEL_TOP + NICHE_H         # 5.35 m — 감실 띠 위에서 돔 시작
ENT_Y = -10.5 * TR      # [실측] 주실 중심 → 주실 입구선 10½ TR
COR_LEN = 9.0 * TR      # [실측] 통로 깊이 9 TR
COR_HALF = 6.0 * TR     # [실측] 통로 불상판석 사이 12 TR (안상석 사이 11½ TR)
ANT_LEN = 4.63          # [실측] 현재(1960년대 수리 후 펼친) 전실 깊이 4.63 m
ANT_HALF = 11.25 * TR   # [실측] 전실 불상판석 사이 22½ TR ≈ 6.68 m
COR_H = LINTEL_TOP + 0.9  # [영상 단면도] 통로는 전실보다 천장이 높다 (감실 띠 중간쯤)
ANT_H = 5.6             # [추정] 현대 목조 전실 지붕 높이
PED_H = 1.6             # [영상 단면도] 대좌 윗면 ≈ 전실에 선 사람의 눈높이 (지름 12 TR)
BUDDHA_H = 3.5          # [실측·위키백과] 본존 좌상 높이 3.5 m
# [실측] 주실 원의 중심은 팔각 중대석의 앞면에 접한다 → 대좌 중심은 그만큼 뒤
SHAFT_R = 0.80
BUDDHA_Y = 0.60         # [영상 단면도] 대좌 중심은 주실 중심보다 약 0.6 m 뒤
# [실측] 본존의 비틀림: 하체 오른쪽 5.7°, 어깨 왼쪽 3.0°, 머리 왼쪽 4.2°
LEG_TWIST, HEAD_TWIST = math.radians(-5.7), math.radians(4.2)

GAP_HALF = math.sqrt(R * R - ENT_Y * ENT_Y)   # 입구선에서 판석 원의 반폭 ≈ 1.87 m
GAP_ANG = math.asin(GAP_HALF / R)
COR_Y0 = ENT_Y                           # 비도 시작(주실 쪽)
COR_Y1 = COR_Y0 - COR_LEN                # 비도 끝(전실 쪽)
ANT_Y1 = COR_Y1 - ANT_LEN                # 전실 앞면
HALO_Z = 5.0                             # build_buddha()에서 시선 정렬로 다시 계산
HEAD_C = Vector((0, 0, 4.1))

# ---------------------------------------------------------------------------
# 유틸
# ---------------------------------------------------------------------------
def TRS(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return (Matrix.Translation(Vector(loc))
            @ Euler(rot, 'XYZ').to_matrix().to_4x4()
            @ Matrix.Diagonal((*scale, 1.0)))


def frame(pos, inward):
    """벽면 국소좌표계: X=벽 접선, Y=방 안쪽, Z=위."""
    y = Vector(inward).normalized()
    z = Vector((0, 0, 1))
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(pos)
    return m


def wall_frame(angle, radius=R):
    p = (radius * math.cos(angle), radius * math.sin(angle), 0)
    return frame(p, (-math.cos(angle), -math.sin(angle), 0))


def get_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


class Builder:
    """bmesh에 기본 도형을 모아 하나의 오브젝트로 만든다 (bpy.ops 없이 빠르게)."""

    def __init__(self, name, mat, collection):
        self.bm = bmesh.new()
        self.name, self.mat, self.col = name, mat, collection

    def box(self, M):
        bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)

    def cyl(self, M, r1=1.0, r2=None, depth=1.0, seg=24):
        bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg,
                              radius1=r1, radius2=r1 if r2 is None else r2,
                              depth=depth, matrix=M)

    def sphere(self, M, seg=24, rings=14):
        bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings,
                                  radius=1.0, matrix=M)

    def hemisphere(self, center, r, seg=64, rings=32):
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=rings, radius=r,
                                        matrix=Matrix.Translation(center))
        low = [v for v in res["verts"] if v.co.z < center.z - 1e-4]
        bmesh.ops.delete(self.bm, geom=low, context='VERTS')

    def tube(self, r_in, r_out, z0, z1, a0=0.0, a1=math.tau, seg=96):
        """두꺼운 원통 벽(부채꼴 가능)."""
        bm, vs = self.bm, []
        for i in range(seg + 1):
            a = a0 + (a1 - a0) * i / seg
            c, s_ = math.cos(a), math.sin(a)
            vs.append([bm.verts.new((r * c, r * s_, z)) for r in (r_in, r_out) for z in (z0, z1)])
        for i in range(seg):
            A, B_ = vs[i], vs[i + 1]   # 인덱스: 0 안쪽아래 1 안쪽위 2 바깥아래 3 바깥위
            bm.faces.new((A[1], A[0], B_[0], B_[1]))   # 안쪽 면
            bm.faces.new((A[2], A[3], B_[3], B_[2]))   # 바깥 면
            bm.faces.new((A[3], A[1], B_[1], B_[3]))   # 윗면
            bm.faces.new((A[0], A[2], B_[2], B_[0]))   # 아랫면
        if (a1 - a0) < math.tau - 1e-6:
            for E, rev in ((vs[0], False), (vs[-1], True)):
                f = (E[0], E[1], E[3], E[2])
                bm.faces.new(f[::-1] if rev else f)

    def limb(self, p1, p2, r1, r2, seg=16):
        p1, p2 = Vector(p1), Vector(p2)
        d = p2 - p1
        rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
        M = Matrix.Translation((p1 + p2) / 2) @ rot
        self.cyl(M, r1, r2, d.length, seg)
        self.sphere(TRS(p1, scale=(r1,) * 3), seg, 10)
        self.sphere(TRS(p2, scale=(r2,) * 3), seg, 10)

    def finish(self, smooth=True):
        me = bpy.data.meshes.new(self.name)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        me.materials.append(self.mat)
        obj = bpy.data.objects.new(self.name, me)
        self.col.objects.link(obj)
        return obj


# ---------------------------------------------------------------------------
# 재질
# ---------------------------------------------------------------------------
def _nodes_material(name):
    mat = bpy.data.materials.new(name)
    try:
        mat.use_nodes = True
    except Exception:
        pass
    return mat, mat.node_tree


def stone_material(name, c1, c2, scale=6.0, bump=0.25, rough=0.8):
    mat, nt = _nodes_material(name)
    N, L = nt.nodes, nt.links
    bsdf = N.get("Principled BSDF")
    tc = N.new("ShaderNodeTexCoord")
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 10.0
    fine = N.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = scale * 12
    fine.inputs["Detail"].default_value = 4.0
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    ramp.color_ramp.elements[0].position = 0.38
    ramp.color_ramp.elements[1].position = 0.62
    bmp = N.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    bmp.inputs["Distance"].default_value = 0.006  # 기본값 1 m는 법선을 뒤집어 검게 나옴
    # 화강암 알갱이: 아주 잔 노이즈를 색과 요철 양쪽에 섞는다
    grain = N.new("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 420.0
    grain.inputs["Detail"].default_value = 2.0
    mixc = N.new("ShaderNodeMath"); mixc.operation = 'MULTIPLY_ADD'
    mixc.inputs[1].default_value = 0.45            # grain*0.45 + noise*0.55 근사
    mixh = N.new("ShaderNodeMath"); mixh.operation = 'ADD'
    half = N.new("ShaderNodeMath"); half.operation = 'MULTIPLY'; half.inputs[1].default_value = 0.55
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    L.new(tc.outputs["Object"], fine.inputs["Vector"])
    L.new(tc.outputs["Object"], grain.inputs["Vector"])
    L.new(noise.outputs["Fac"], half.inputs[0])
    L.new(grain.outputs["Fac"], mixc.inputs[0])
    L.new(half.outputs[0], mixc.inputs[2])
    L.new(mixc.outputs[0], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(fine.outputs["Fac"], mixh.inputs[0])
    L.new(grain.outputs["Fac"], mixh.inputs[1])
    L.new(mixh.outputs[0], bmp.inputs["Height"])
    L.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def flat_material(name, color, rough=0.9):
    mat, nt = _nodes_material(name)
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


# ---------------------------------------------------------------------------
# 음함수(SDF) 조각 도구 — 형태를 부드럽게 이어 붙인 뒤 메시로 추출
#   (numpy만 사용: Blender 내장 파이썬에서 그대로 동작)
# ---------------------------------------------------------------------------
def _rot3(rot):
    return np.array(Euler(rot, 'XYZ').to_matrix().inverted(), dtype=np.float32)


def sd_ellipsoid(c, r, rot=None):
    c = np.asarray(c, np.float32)
    r = np.asarray(r, np.float32)
    Rm = None if rot is None else _rot3(rot)

    def f(X, Y, Z):
        x, y, z = X - c[0], Y - c[1], Z - c[2]
        if Rm is not None:
            x, y, z = (Rm[0, 0] * x + Rm[0, 1] * y + Rm[0, 2] * z,
                       Rm[1, 0] * x + Rm[1, 1] * y + Rm[1, 2] * z,
                       Rm[2, 0] * x + Rm[2, 1] * y + Rm[2, 2] * z)
        k0 = np.sqrt((x / r[0]) ** 2 + (y / r[1]) ** 2 + (z / r[2]) ** 2)
        k1 = np.sqrt((x / r[0] ** 2) ** 2 + (y / r[1] ** 2) ** 2 + (z / r[2] ** 2) ** 2)
        return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -float(r.min()))
    m = float(r.max())
    return f, c - m, c + m


def sd_capsule(a, b, ra, rb=None, yscale=1.0):
    """끝이 둥근 원뿔대. yscale<1 이면 앞뒤로 납작한 단면."""
    a = np.asarray(a, np.float32)
    b = np.asarray(b, np.float32)
    rb = ra if rb is None else rb
    sc = np.array((1, 1 / yscale, 1), np.float32)
    ba = (b - a) * sc
    L2 = float(ba @ ba) + 1e-12

    def f(X, Y, Z):
        px, py, pz = X - a[0], (Y - a[1]) / yscale, Z - a[2]
        t = np.clip((px * ba[0] + py * ba[1] + pz * ba[2]) / L2, 0, 1)
        dx, dy, dz = px - ba[0] * t, py - ba[1] * t, pz - ba[2] * t
        return (np.sqrt(dx * dx + dy * dy + dz * dz) - (ra + (rb - ra) * t)) * min(1.0, yscale)
    m = max(ra, rb)
    return f, np.minimum(a, b) - m, np.maximum(a, b) + m


def sd_torus(c, R_, r_):
    """xz 평면에 놓인 고리."""
    c = np.asarray(c, np.float32)

    def f(X, Y, Z):
        q = np.sqrt((X - c[0]) ** 2 + (Z - c[2]) ** 2) - R_
        return np.sqrt(q * q + (Y - c[1]) ** 2) - r_
    m = R_ + r_
    return f, c - m, c + m


def sstep(a, b, t):
    t = np.clip((t - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gauss(x, z, cx, cz, sx, sz):
    return np.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2)


def pulse(q, period, sharp=3):
    """주기적인 옷주름 능선 (0..1)."""
    return (0.5 + 0.5 * np.cos(2 * np.pi * q / period)) ** sharp


class Field:
    def __init__(self, lo, hi, h):
        self.lo = np.asarray(lo, np.float32)
        self.h = float(h)
        self.n = np.ceil((np.asarray(hi, np.float32) - self.lo) / h).astype(int) + 1
        self.f = np.full(self.n, 10.0, np.float32)

    def region(self, lo=None, hi=None):
        if lo is None:
            i0, i1 = np.zeros(3, int), self.n.copy()
        else:
            i0 = np.clip(np.floor((np.asarray(lo) - self.lo) / self.h).astype(int), 0, self.n - 1)
            i1 = np.clip(np.ceil((np.asarray(hi) - self.lo) / self.h).astype(int) + 1, 1, self.n)
        sl = tuple(slice(a, b) for a, b in zip(i0, i1))
        ax = [(self.lo[d] + self.h * np.arange(i0[d], i1[d])).astype(np.float32) for d in range(3)]
        X, Y, Z = np.meshgrid(*ax, indexing='ij', sparse=True)
        return sl, X, Y, Z

    def add(self, prim, k=0.0):
        """부드러운 합집합 (k: 이음매를 뭉개는 폭)."""
        fn, lo, hi = prim
        pad = k + 3 * self.h
        sl, X, Y, Z = self.region(lo - pad, hi + pad)
        d = np.broadcast_to(fn(X, Y, Z), self.f[sl].shape).astype(np.float32)
        f = self.f[sl]
        if k > 0:
            t = np.clip(0.5 + 0.5 * (f - d) / k, 0, 1)
            self.f[sl] = f * (1 - t) + d * t - k * t * (1 - t)
        else:
            self.f[sl] = np.minimum(f, d)

    def cut(self, prim, k=0.0):
        """부드러운 차집합 (파내기)."""
        fn, lo, hi = prim
        pad = k + 3 * self.h
        sl, X, Y, Z = self.region(lo - pad, hi + pad)
        d = -np.broadcast_to(fn(X, Y, Z), self.f[sl].shape).astype(np.float32)
        f = self.f[sl]
        if k > 0:
            t = np.clip(0.5 - 0.5 * (f - d) / k, 0, 1)
            self.f[sl] = f * (1 - t) + d * t + k * t * (1 - t)
        else:
            self.f[sl] = np.maximum(f, d)

    def dist(self, prims, lo=None, hi=None):
        """여러 도형까지의 최소 거리 (영역 마스크용)."""
        sl, X, Y, Z = self.region(lo, hi)
        d = None
        for fn, _, _ in prims:
            v = fn(X, Y, Z)
            d = v if d is None else np.minimum(d, v)
        return np.broadcast_to(d, self.f[sl].shape)

    def to_mesh(self, name):
        V, Q = surface_nets(self.f, self.lo, self.h)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V))
        me.vertices.foreach_set("co", V.ravel())
        me.loops.add(Q.size)
        me.loops.foreach_set("vertex_index", Q.ravel())
        me.polygons.add(len(Q))
        me.polygons.foreach_set("loop_start", np.arange(0, Q.size, 4))
        me.polygons.foreach_set("loop_total", np.full(len(Q), 4))
        me.polygons.foreach_set("use_smooth", np.ones(len(Q), bool))
        me.update(calc_edges=True)
        return me


def surface_nets(f, lo, h):
    """Naive Surface Nets: 부호가 바뀌는 격자 모서리마다 사각형 하나."""
    shape = np.array(f.shape)
    cshape = shape - 1
    pos_all, lin_all, edges = [], [], []
    for ax in range(3):
        a = [slice(None)] * 3
        b = [slice(None)] * 3
        a[ax], b[ax] = slice(0, -1), slice(1, None)
        f0, f1 = f[tuple(a)], f[tuple(b)]
        c = (f0 < 0) != (f1 < 0)
        idx = np.argwhere(c)
        v0, v1 = f0[c], f1[c]
        pos = idx.astype(np.float32)
        pos[:, ax] += v0 / (v0 - v1)
        o1, o2 = [d for d in range(3) if d != ax]
        ok_all = np.ones(len(idx), bool)
        quad = []
        for d1, d2 in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            ci = idx.copy()
            ci[:, o1] += d1
            ci[:, o2] += d2
            ok = ((ci[:, o1] >= 0) & (ci[:, o1] < cshape[o1]) &
                  (ci[:, o2] >= 0) & (ci[:, o2] < cshape[o2]) & (ci[:, ax] < cshape[ax]))
            ok_all &= ok
            lin = np.ravel_multi_index(np.clip(ci, 0, cshape - 1).T, cshape)
            pos_all.append(pos[ok])
            lin_all.append(lin[ok])
            quad.append(lin)
        quad = np.stack(quad, 1)[ok_all]
        flip = (v0 < 0)[ok_all] ^ (ax == 1)
        quad[~flip] = quad[~flip][:, ::-1]
        edges.append(quad)
    pos_all = np.concatenate(pos_all)
    lin_all = np.concatenate(lin_all)
    uniq, inv = np.unique(lin_all, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float32)
    V = np.stack([np.bincount(inv, weights=pos_all[:, d]) / cnt for d in range(3)], 1)
    V = (V * h + lo).astype(np.float32)
    Q = np.searchsorted(uniq, np.concatenate(edges)).astype(np.int32)
    return V, Q


def _obj(name, mesh, mat, col, matrix=None):
    if not mesh.materials:
        mesh.materials.append(mat)
    ob = bpy.data.objects.new(name, mesh)
    col.objects.link(ob)
    if matrix is not None:
        ob.matrix_world = matrix
    return ob


def fib_points(n):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    r = np.sqrt(1 - z * z)
    t = np.pi * (3 - np.sqrt(5)) * i
    return np.stack([r * np.cos(t), r * np.sin(t), z], 1)


# ---------------------------------------------------------------------------
# 본존불 — 몸 (좌대 윗면 z=0, 정면 -Y, 부처의 오른쪽 -X, 단위 m)
#   비례: 무릎 폭 8.8자·어깨 폭 6.6자·가슴 폭 4.4자 (당척 1:2:3:4 비례), 좌상 높이 3.3 m
# ---------------------------------------------------------------------------
BODY_H = 3.3
CHIN_Z = 2.37
HEAD_LOCAL = Vector((0.0, 0.07, CHIN_Z + 0.39))     # 머리 중심 (몸 좌표)


def sculpt_buddha_body():
    F = Field((-1.5, -1.46, -0.06), (1.5, 0.85, 2.5), 0.0095)
    E, C = sd_ellipsoid, sd_capsule
    # 몸통: 넓고 각진 어깨, 두툼한 가슴, 잘록한 허리
    F.add(E((0, 0.15, 0.40), (0.76, 0.52, 0.42)))
    F.add(E((0, 0.10, 0.95), (0.50, 0.37, 0.50)), 0.14)
    F.add(E((0, 0.10, 1.62), (0.66, 0.39, 0.52)), 0.14)
    F.add(E((0, 0.30, 1.58), (0.60, 0.28, 0.52)), 0.12)
    F.add(E((-0.30, -0.17, 1.70), (0.29, 0.13, 0.21)), 0.12)                # 드러난 오른 가슴
    F.add(E((0.30, -0.15, 1.70), (0.27, 0.11, 0.20)), 0.16)                 # 가사에 덮인 왼 가슴
    for s in (-1, 1):
        F.add(E((s * 0.36, 0.14, 2.09), (0.42, 0.24, 0.15)), 0.10)          # 목에서 어깨로 흐르는 승모근
    F.add(C((-0.70, 0.14, 1.96), (0.70, 0.14, 1.96), 0.20), 0.12)           # 어깨선
    for s in (-1, 1):
        F.add(E((s * 0.80, 0.14, 1.90), (0.23, 0.24, 0.24)), 0.10)          # 삼각근
    F.add(C((0, 0.12, 2.0), (0, 0.08, 2.42), 0.21, 0.20), 0.10)             # 굵고 짧은 목

    # 다리 (결가부좌: 오른 정강이가 위, 오른발이 왼 허벅지 위)
    legs = []
    for s in (-1, 1):
        legs.append(C((s * 0.40, 0.15, 0.36), (s * 1.02, -0.42, 0.33), 0.35, 0.30))
    legs.append(C((1.02, -0.42, 0.28), (-0.45, -0.72, 0.25), 0.25, 0.17))   # 왼 정강이(아래)
    legs.append(C((-1.02, -0.42, 0.38), (0.45, -0.76, 0.56), 0.26, 0.17))   # 오른 정강이(위)
    for p in legs:
        F.add(p, 0.035)
    F.add(E((0, -0.15, 0.20), (0.60, 0.40, 0.17)), 0.08)                    # 무릎 사이
    for s in (-1, 1):
        F.add(E((s * 0.95, -0.45, 0.38), (0.37, 0.38, 0.36)), 0.07)         # 크고 둥근 무릎
    foot = [E((0.66, -0.74, 0.60), (0.30, 0.13, 0.085), (0.1, 0.0, 0.22))]  # 발바닥이 위로
    F.add(foot[0], 0.05)
    for i in range(5):                                                       # 발가락
        F.add(E((0.94 + 0.012 * i, -0.62 - 0.048 * i, 0.62 - 0.004 * i),
                (0.045 - 0.004 * i, 0.026, 0.03)), 0.012)

    # 오른팔 (맨살) — 항마촉지인: 손가락이 무릎 앞으로 흘러내림
    r_arm = [C((-0.84, 0.14, 1.88), (-0.99, 0.05, 1.08), 0.20, 0.165),
             C((-0.99, 0.05, 1.08), (-0.90, -0.66, 0.66), 0.16, 0.105)]
    r_hand = [E((-0.90, -0.78, 0.50), (0.125, 0.065, 0.17), (-0.45, 0, 0))]
    for i in range(4):
        x = -0.985 + 0.057 * i
        r_hand.append(C((x, -0.84, 0.42), (x + 0.004 * i, -0.88, 0.14 + 0.02 * abs(i - 1.5)),
                        0.030, 0.024))
    r_hand.append(C((-0.80, -0.78, 0.52), (-0.745, -0.85, 0.33), 0.034, 0.027))   # 엄지
    for p in r_arm:
        F.add(p, 0.07)
    F.add(r_hand[0], 0.05)
    for p in r_hand[1:]:
        F.add(p, 0.014)

    # 왼팔 (가사 소매) — 손바닥을 위로, 손가락은 오른쪽을 향함
    l_arm = [C((0.84, 0.14, 1.88), (1.00, 0.05, 1.08), 0.23, 0.21),
             C((1.00, 0.05, 1.08), (0.45, -0.66, 0.80), 0.20, 0.13)]
    l_hand = [E((0.16, -0.78, 0.785), (0.20, 0.125, 0.06), (0, 0.05, 0.1))]
    for i in range(4):
        y = -0.875 + 0.058 * i
        l_hand.append(C((0.02, y, 0.79), (-0.27 + 0.03 * abs(i - 1.3), y - 0.01, 0.80),
                        0.030, 0.023))
    l_hand.append(C((0.20, -0.90, 0.80), (0.00, -0.94, 0.81), 0.033, 0.026))      # 엄지
    for p in l_arm:
        F.add(p, 0.07)
    F.add(l_hand[0], 0.04)
    for p in l_hand[1:]:
        F.add(p, 0.014)

    # ---- 가사: 왼어깨에서 오른 허리로 흐르는 사선 (편단우견) ----
    sl, X, Y, Z = F.region()
    f = F.f
    g = (X - 0.42) * 0.667 + (Z - 2.08) * (-0.745)        # 옷깃 선에서 옷 쪽으로의 거리
    bare = np.minimum(F.dist(r_arm + r_hand + l_hand + foot), 10)
    not_bare = sstep(0.035, 0.06, bare)
    cloth = np.maximum(sstep(-0.008, 0.008, g), sstep(1.02, 0.98, Z)) * not_bare
    cloth = cloth * sstep(2.13, 2.07, Z)                   # 목은 맨살
    f -= 0.012 * cloth
    front = sstep(0.35, 0.05, Y)
    # 옷깃의 도톰한 단
    f -= 0.007 * np.exp(-((g - 0.03) / 0.025) ** 2) * sstep(0.95, 1.05, Z) * not_bare * sstep(2.1, 2.0, Z)
    # 가슴·배의 사선 주름 (옷깃과 나란히, 배 쪽으로 처지는 호)
    sag = g + 0.10 * np.cos(np.clip((X + 0.05) / 0.55, -1.5, 1.5)) - 0.1
    f -= (0.007 * pulse(sag, 0.125, 9) * sstep(0.09, 0.16, g) * sstep(1.0, 0.85, g)
          * sstep(0.74, 0.9, Z) * sstep(0.85, 0.7, X) * front * not_bare)
    # 왼 소매 주름
    d_la = F.dist(l_arm)
    along = (X - 0.84) * 0.2 + (Z - 1.88) * (-0.95) + (Y - 0.14) * (-0.3)
    f -= 0.006 * pulse(along, 0.17, 7) * sstep(0.07, 0.03, d_la) * sstep(0.60, 0.72, X) * not_bare
    # 다리를 감싼 옷주름: 정강이를 따라 흐르는 선 + 무릎에서 퍼지는 선
    legq = Z + 0.16 * np.abs(X) + 0.25 * np.clip(Y + 0.4, -0.5, 0.5)
    f -= (0.004 * pulse(legq, 0.17, 10) * sstep(0.72, 0.60, Z) * sstep(0.02, 0.06, Z)
          * sstep(-0.1, -0.3, Y) * not_bare)
    # 배 아래 띠 매듭과 목의 삼도
    # 젖꼭지 (맨살인 오른 가슴)
    F.add(E((-0.31, -0.335, 1.68), (0.017, 0.012, 0.017)), 0.008)

    # 좌대 위에 펼쳐진 부채꼴 옷자락
    for i in range(-4, 5):
        a = i * 0.21
        F.add(E((0.50 * math.sin(a), -0.74 - 0.40 * math.cos(a), 0.02),
                (0.062, 0.21, 0.045), (0, 0, -a)), 0.006)
    # 좌대 윗면 아래는 잘라냄
    F.f = np.maximum(F.f, -(Z + 0.045))
    return F


def face_relief(x, z):
    """얼굴 정면의 미세 굴곡 (m, + = 튀어나옴). 머리 중심 기준:
    머리선 +0.20 / 눈썹 +0.08 / 눈 -0.03 / 코끝 -0.15 / 입 -0.265 / 턱 -0.37"""
    ax = np.abs(x)
    d = np.zeros(np.broadcast(x, z).shape, np.float32)
    ex = ax - 0.128
    eyew = np.exp(-(ex / 0.082) ** 6)
    # 눈썹: 코뿌리에서 솟아 관자놀이로 흘러내리는 날카로운 선 — 선 아래(눈두덩)가 한 단 낮다
    zb = 0.088 - 1.7 * (ax - 0.14) ** 2 - 0.25 * np.clip(0.05 - ax, 0, 1)
    win = sstep(0.012, 0.035, ax) * sstep(0.30, 0.25, ax)
    below = sstep(zb + 0.003, zb - 0.007, z) * sstep(zb - 0.075, zb - 0.03, z)
    d -= 0.013 * below * win
    d += 0.004 * np.exp(-((z - zb - 0.006) / 0.008) ** 2) * win
    d -= 0.014 * gauss(ax, z, 0.125, 0.0, 0.085, 0.045)                # 눈확
    # 눈: 길고 가늘게 내리뜬 눈, 눈꼬리는 살짝 위로
    slit = -0.030 + 0.10 * ex + 0.5 * ex * ex
    d += 0.017 * eyew * np.exp(-((z - slit - 0.022) / 0.019) ** 2)     # 윗눈꺼풀
    d += 0.009 * eyew * np.exp(-((z - slit + 0.017) / 0.012) ** 2)     # 아랫눈꺼풀
    d -= 0.012 * eyew * np.exp(-((z - slit) / 0.0048) ** 2)            # 눈매 선
    d -= 0.006 * eyew * np.exp(-((z - slit - 0.045) / 0.006) ** 2)     # 쌍꺼풀 선
    # 코 주변
    d -= 0.012 * gauss(ax, z, 0.028, -0.178, 0.012, 0.008)             # 콧구멍
    d -= 0.004 * gauss(ax, z, 0.085, -0.175, 0.014, 0.045)             # 콧방울 옆
    d -= 0.005 * gauss(x, z, 0, -0.205, 0.010, 0.022)                  # 인중
    # 입: 작고 도톰, 입꼬리가 살짝 올라감
    ml = -0.268 + 1.6 * x * x
    mw = np.exp(-(x / 0.072) ** 4)
    d -= 0.007 * mw * np.exp(-((z - ml) / 0.004) ** 2)
    d -= 0.006 * mw * np.exp(-((z - (ml + 0.03 - 4.0 * (ax - 0.02) ** 2)) / 0.004) ** 2) * sstep(0.07, 0.05, ax)
    d -= 0.009 * gauss(ax, z, 0.08, -0.262, 0.012, 0.012)
    d -= 0.010 * gauss(x, z, 0, -0.318, 0.05, 0.012)                   # 아랫입술 밑
    d += 0.010 * gauss(ax, z, 0.17, -0.16, 0.08, 0.09)                 # 통통한 뺨
    return d


def sculpt_buddha_head():
    """머리 (머리 중심 = 턱 위 0.39 m 가 원점)."""
    F = Field((-0.46, -0.46, -0.62), (0.46, 0.44, 0.56), 0.0036)
    E, C = sd_ellipsoid, sd_capsule
    skull_r = np.array((0.31, 0.34, 0.38))
    skull_c = np.array((0, 0.02, 0.03))
    F.add(E(skull_c, skull_r))
    F.add(E((0, -0.03, -0.17), (0.255, 0.30, 0.24)), 0.10)             # 넓고 둥근 턱
    for s in (-1, 1):
        F.add(E((s * 0.13, -0.19, -0.13), (0.115, 0.095, 0.13)), 0.09) # 뺨
    F.add(E((0, -0.20, -0.33), (0.105, 0.085, 0.075)), 0.07)           # 턱끝
    F.add(C((0, 0.07, -0.25), (0, 0.05, -0.60), 0.215), 0.07)          # 목
    # 코
    F.add(C((0, -0.305, 0.045), (0, -0.350, -0.125), 0.022, 0.032), 0.03)
    F.add(E((0, -0.360, -0.145), (0.032, 0.036, 0.030)), 0.02)
    for s in (-1, 1):
        F.add(E((s * 0.044, -0.322, -0.158), (0.028, 0.032, 0.026)), 0.015)
    # 입술
    F.add(E((0, -0.296, -0.252), (0.066, 0.030, 0.018)), 0.02)
    for s in (-1, 1):
        F.add(E((s * 0.022, -0.303, -0.250), (0.026, 0.028, 0.017)), 0.012)
    F.add(E((0, -0.294, -0.284), (0.052, 0.032, 0.020)), 0.02)
    # 얼굴 굴곡
    sl, X, Y, Z = F.region()
    w = sstep(0.10, 0.22, -Y)
    F.f -= face_relief(X, Z) * w
    # 목의 삼도(三道)
    neck = sstep(0.15, 0.0, Y) * sstep(-0.40, -0.43, Z)
    for zc in (-0.47, -0.54):
        F.f += 0.006 * np.exp(-((Z - zc) / 0.011) ** 2) * neck
    # 귀: 턱선까지 길게 늘어진 귓불
    for s in (-1, 1):
        F.add(E((s * 0.300, 0.05, -0.08), (0.036, 0.085, 0.19), (0.1, 0, s * 0.08)), 0.03)
        F.add(E((s * 0.292, 0.03, -0.27), (0.034, 0.06, 0.09)), 0.03)
        F.cut(E((s * 0.337, 0.03, -0.03), (0.022, 0.045, 0.11)), 0.02)
        F.cut(E((s * 0.326, 0.02, -0.27), (0.012, 0.022, 0.05)), 0.012)
    # 백호
    F.add(E((0, -0.312, 0.138), (0.022, 0.014, 0.022)), 0.006)
    # 낮고 넓은 육계
    ush_c, ush_r = np.array((0, 0.05, 0.34)), np.array((0.20, 0.21, 0.15))
    F.add(E(ush_c, ush_r), 0.05)

    # 머리카락 영역: 이마 위는 곧은 머리선, 관자놀이에서 귀 앞으로 내려감
    def hair_line(x, y):
        t = sstep(-0.15, 0.20, y)
        zl_front = 0.205 - 0.75 * np.clip(np.abs(x) - 0.19, 0, 1)
        return zl_front * (1 - t) + (-0.24) * t
    hair = sstep(-0.006, 0.006, Z - hair_line(X, Y))
    F.f -= 0.012 * hair * sstep(0.05, 0.0, F.f)                        # 머리카락 두께
    # 나발: 소라 모양으로 말린 머리카락
    P = fib_points(900)
    for d in P:
        p = skull_c + d * (skull_r + 0.012)
        if p[2] < hair_line(p[0], p[1]) + 0.018:
            continue
        if np.linalg.norm((p - ush_c) / ush_r) < 0.97:
            continue
        F.add(E(p, (0.027, 0.027, 0.024)), 0.004)
    for d in fib_points(300):
        if d[2] < -0.15:
            continue
        p = ush_c + d * (ush_r + 0.012)
        if np.linalg.norm((p - skull_c) / (skull_r + 0.01)) < 1.0:
            continue
        F.add(E(p, (0.027, 0.027, 0.024)), 0.004)
    return F


def build_buddha(M):
    col = get_collection("본존불_Buddha")
    ped = Builder("연화대좌", M["granite"], col)
    by = BUDDHA_Y
    oct_rot = (0, 0, math.pi / 8)
    # --- 대좌: 둥근 하대(복련) + 기둥 달린 팔각 중대 + 둥근 상대(앙련), 높이 1.6 m ---
    pet = Builder("연화대좌_꽃잎", M["granite"], col)
    ped.cyl(TRS((0, by, 0.10)), 1.78, 1.78, 0.20, 72)                        # 둥근 지대석 (지름 12 TR)
    ped.cyl(TRS((0, by, 0.325)), 1.62, 1.24, 0.25, 72)                       # 하대
    ped.cyl(TRS((0, by, 0.50)), 1.18, 1.18, 0.10, 72)
    ped.cyl(TRS((0, by, 0.85), oct_rot), 0.64, 0.64, 0.60, 8)                # 팔각 중대석
    for j in range(8):
        t = (j + 0.5) / 8 * math.tau
        ped.cyl(TRS((SHAFT_R * math.cos(t), by + SHAFT_R * math.sin(t), 0.85), (0, 0, t + math.pi / 8)),
                0.085, 0.085, 0.60, 8)
    ped.cyl(TRS((0, by, 1.20)), 1.18, 1.18, 0.10, 72)
    ped.cyl(TRS((0, by, 1.375)), 1.22, 1.48, 0.25, 72)                       # 상대
    ped.cyl(TRS((0, by, 1.55)), 1.5, 1.5, 0.10, 72)                          # 좌대 윗돌
    for j in range(24):
        t = j / 24 * math.tau
        pet.sphere(TRS((1.44 * math.cos(t), by + 1.44 * math.sin(t), 0.33),
                       (0, 0.55, t), (0.24, 0.17, 0.06)), 16, 8)             # 복련(엎은 연꽃)
        t += math.pi / 24
        pet.sphere(TRS((1.37 * math.cos(t), by + 1.37 * math.sin(t), 1.38),
                       (0, -0.75, t), (0.20, 0.17, 0.06)), 16, 8)            # 앙련(받친 연꽃)
    ped.finish(smooth=False)
    pet.finish()

    # --- 몸과 머리 ---
    origin = Vector((0, by + 0.22, PED_H))          # 좌상이 좌대 중앙에 오도록
    T = Matrix.Translation(origin)
    body = _obj("본존불", sculpt_buddha_body().to_mesh("본존불"), M["buddha"], col, T)
    # 머리는 몸의 중심축에서 왼쪽으로 4.2° 돌아가 있다 [실측]
    Th = T @ Matrix.Translation(HEAD_LOCAL) @ Matrix.Rotation(HEAD_TWIST, 4, 'Z')
    head = _obj("본존_머리", sculpt_buddha_head().to_mesh("본존_머리"), M["buddha"], col, Th)
    for ob in (body, head):
        sm = ob.modifiers.new("Smooth", 'SMOOTH')
        sm.factor, sm.iterations = 0.5, 2

    # 광배 중심 높이: 전실 입구(눈높이 1.6 m)에서 백호와 광배 중심이 겹치도록
    global HALO_Z, HEAD_C
    HEAD_C = Th @ Vector((0, 0, 0))
    urna = Th @ Vector((0, -0.325, 0.138))
    eye = Vector((0, COR_Y1 - ANT_LEN * 0.5, 1.6))   # 전실 가운데 선 사람의 눈
    t = (R - eye.y) / (urna.y - eye.y)
    HALO_Z = eye.z + (urna.z - eye.z) * t
    print(f"[석굴암] 백호 높이 {urna.z:.2f} m → 광배 중심 {HALO_Z:.2f} m")


# ---------------------------------------------------------------------------
# 부조상 — 입체로 조각한 뒤 깊이를 눌러 판석 위의 돋을새김으로 만든다
# ---------------------------------------------------------------------------
_FIG_CACHE = {}
RELIEF_DEPTH = {"seated": 0.75}       # 감실 상은 환조에 가깝다


def sculpt_figure(kind, variant=0):
    """높이 약 2.2 m 의 입상 (발밑 z=0, 정면 -Y)."""
    E, C = sd_ellipsoid, sd_capsule
    if kind == "seated":
        F = Field((-0.5, -0.4, -0.02), (0.5, 0.4, 1.15), 0.009)
        F.add(E((0, -0.04, 0.13), (0.40, 0.27, 0.13)))                       # 가부좌
        F.add(E((0, 0.03, 0.45), (0.21, 0.15, 0.30)), 0.08)
        F.add(C((-0.2, 0.03, 0.66), (0.2, 0.03, 0.66), 0.075), 0.05)
        for s in (-1, 1):
            F.add(C((s * 0.23, 0.03, 0.64), (s * 0.27, -0.04, 0.38), 0.07, 0.06), 0.04)
            F.add(C((s * 0.27, -0.04, 0.38), (s * (0.05 + 0.1 * (variant % 2)), -0.2, 0.28 + 0.25 * (s > 0) * (variant % 2)),
                    0.06, 0.045), 0.03)
        F.add(C((0, 0.03, 0.70), (0, 0.02, 0.82), 0.06), 0.03)
        F.add(E((0, 0.0, 0.90), (0.105, 0.115, 0.125)), 0.03)
        F.add(E((0, 0.02, 1.03), (0.06, 0.06, 0.07)), 0.03)                  # 보관/상투
        F.add(sd_torus((0, 0.12, 0.90), 0.21, 0.014))
        return F

    H = 2.2
    F = Field((-0.62, -0.45, -0.02), (0.62, 0.40, H + 0.36), 0.0085)
    armored = kind in ("king", "guardian")
    bare = kind == "vajra"
    sway = {0: 0.0, 1: 0.03, 2: -0.03, 3: 0.015}[variant % 4] if not armored else 0.0
    sh_w = 0.25 if not (armored or bare) else 0.30
    head_c = np.array((sway * 0.5, -0.01, H - 0.135))

    # 머리·목·어깨·몸통
    F.add(E(head_c, (0.098, 0.108, 0.128)))
    F.add(E(head_c + (0, -0.02, -0.06), (0.085, 0.095, 0.09)), 0.03)
    F.add(E(head_c + (0, -0.10, -0.015), (0.016, 0.02, 0.035)), 0.012)       # 코
    for s in (-1, 1):
        F.add(E(head_c + (s * 0.1, 0.01, -0.02), (0.018, 0.03, 0.05)), 0.01)  # 귀
    F.add(C((sway, 0, H - 0.42), head_c + (0, 0, -0.1), 0.055), 0.03)
    F.add(C((-sh_w + sway, 0, H - 0.47), (sh_w + sway, 0, H - 0.47), 0.085), 0.05)
    F.add(E((sway, 0, 1.47), (0.23 if not armored else 0.29, 0.15, 0.34)), 0.08)

    if armored or bare:
        # 갑옷/근육질 몸: 벌려 선 두 다리
        F.add(E((0, 0, 1.08), (0.27, 0.16, 0.20)), 0.06)
        for s in (-1, 1):
            F.add(C((s * 0.12, 0, 1.0), (s * 0.20, -0.02, 0.55), 0.12, 0.085), 0.05)
            F.add(C((s * 0.20, -0.02, 0.55), (s * 0.22, 0.0, 0.2), 0.085, 0.065), 0.04)
            F.add(E((s * 0.24, -0.07, 0.15), (0.075, 0.14, 0.055), (0, 0, s * 0.35)), 0.03)
        if armored:
            F.add(E((0, -0.02, 0.98), (0.33, 0.17, 0.17)), 0.04)             # 갑옷 치마
            F.add(E((0, -0.03, 1.22), (0.30, 0.17, 0.05)), 0.02)             # 허리띠
            for s in (-1, 1):
                F.add(E((s * 0.33, 0, H - 0.5), (0.11, 0.11, 0.09)), 0.03)   # 견갑
            F.add(E(head_c + (0, 0.01, 0.07), (0.115, 0.12, 0.10)), 0.02)    # 투구
            F.add(E(head_c + (0, 0.0, 0.19), (0.035, 0.035, 0.06)), 0.02)
        else:
            F.add(E((0, -0.01, 0.95), (0.30, 0.15, 0.22)), 0.04)             # 짧은 치마
            for s in (-1, 1):
                F.add(E((s * 0.12, -0.11, 1.62), (0.12, 0.06, 0.09)), 0.04)  # 가슴 근육
            F.add(E(head_c + (0, 0.02, 0.15), (0.05, 0.05, 0.06)), 0.02)     # 상투
    else:
        # 가사 자락: 아래로 살짝 퍼지는 긴 옷
        F.add(C((sway, 0, 1.25), (0, 0, 0.30), 0.22, 0.27, yscale=0.58), 0.08)
        F.add(E((0, 0, 0.27), (0.31, 0.17, 0.07)), 0.03)                     # 옷단
        for s in (-1, 1):
            F.add(E((s * 0.11, -0.10, 0.11), (0.06, 0.13, 0.05), (0, 0, s * 0.3)), 0.02)   # 발

    # 팔
    def arm(s, hand, r=0.062):
        sh = np.array((s * sh_w + sway, 0, H - 0.48))
        el = np.array((s * (sh_w + 0.07) + sway, -0.01, H - 0.85))
        F.add(C(sh, el, r + 0.012, r), 0.04)
        F.add(C(el, hand, r, r * 0.75), 0.035)
        F.add(E(hand, (0.05, 0.045, 0.06)), 0.02)
        if not (armored or bare):                                            # 늘어진 소매
            F.add(C(el + (0, 0.01, 0.02), el + (-s * 0.03, 0.01, -0.42), 0.085, 0.05, yscale=0.6), 0.04)
    v = variant % 4
    if kind == "vajra":
        arm(-1, np.array((-0.42, -0.06, H - 0.30)), 0.075)                   # 치켜든 주먹
        arm(1, np.array((0.40, -0.06, 1.12)), 0.075)
        F.add(E((-0.42, -0.06, H - 0.24), (0.075, 0.07, 0.075)), 0.02)
        F.add(E((0.40, -0.06, 1.06), (0.075, 0.07, 0.075)), 0.02)
        for i in range(9):                                                   # 머리 위로 휘날리는 천의
            a0, a1 = math.pi * i / 9, math.pi * (i + 1) / 9
            F.add(C((0.42 * math.cos(a0), 0.05, H - 0.2 + 0.42 * math.sin(a0)),
                    (0.42 * math.cos(a1), 0.05, H - 0.2 + 0.42 * math.sin(a1)), 0.035, yscale=0.5), 0.02)
    elif kind == "king":
        arm(-1, np.array((-0.22, -0.13, 1.30)))
        arm(1, np.array((0.30, -0.12, 1.55)))
        F.add(C((0.30, -0.14, 1.62), (0.36 - 0.5 * (variant % 2), -0.14, 0.42), 0.028), 0.01)  # 칼
        F.add(E((0, -0.02, 0.07), (0.50, 0.20, 0.11)), 0.03)                 # 밟힌 악귀
        F.add(E((0.38, -0.05, 0.14), (0.11, 0.11, 0.10)), 0.03)
    elif kind == "guardian":
        arm(-1, np.array((-0.10, -0.15, 1.52)))
        arm(1, np.array((0.12, -0.15, 1.42 + 0.1 * (v % 2))))
        if v % 2:
            F.add(C((0.14, -0.16, 1.9), (0.2, -0.16, 0.35), 0.022), 0.01)    # 창
    elif v == 1:      # 한 손을 턱 가까이 든 제자
        arm(-1, np.array((-0.12, -0.14, 1.36)))
        arm(1, np.array((0.07, -0.13, 1.83)))
    elif v == 2:      # 발우를 든 제자
        arm(-1, np.array((-0.08, -0.15, 1.50)))
        arm(1, np.array((0.20, -0.10, 1.20)))
        F.add(E((-0.02, -0.17, 1.55), (0.085, 0.07, 0.06)), 0.015)
    else:             # 두 손을 가슴 앞에 모음
        arm(-1, np.array((-0.05, -0.15, 1.52)))
        arm(1, np.array((0.05, -0.15, 1.52)))
        if v == 3:
            F.add(C((0.0, -0.16, 1.6), (0.0, -0.16, 1.86), 0.025), 0.01)     # 향로/연꽃 줄기

    if kind in ("bodhi", "deva", "guanyin"):
        F.add(E(head_c + (0, 0.01, 0.14), (0.075, 0.08, 0.09)), 0.03)        # 보관
        F.add(E(head_c + (0, 0.0, 0.25), (0.035, 0.04, 0.06)), 0.02)
        for s in (-1, 1):                                                    # 흘러내린 천의
            F.add(C((s * 0.30, 0.02, H - 0.55), (s * 0.36, 0.02, 0.45), 0.04, 0.03, yscale=0.5), 0.03)
        F.add(C((-0.2, -0.13, 1.25), (0.2, -0.13, 1.05), 0.022, yscale=0.6), 0.015)   # 영락
        if kind == "guanyin":                                                # 십일면
            for i in range(9):
                a = math.pi * (i + 0.5) / 9
                F.add(E(head_c + (0.11 * math.cos(a), 0.0, 0.12 + 0.09 * math.sin(a)),
                        (0.032, 0.035, 0.036)), 0.008)
            F.add(E(head_c + (0, 0.0, 0.33), (0.035, 0.035, 0.04)), 0.008)
            F.add(E((0.26, -0.12, 1.12), (0.045, 0.045, 0.085)), 0.015)      # 정병

    # 옷주름
    sl, X, Y, Z = F.region()
    near = sstep(0.03, 0.0, F.f)
    if not (armored or bare):
        F.f -= 0.0075 * pulse(X + 0.10 * np.sin(2.6 * Z + variant), 0.062, 3) * sstep(1.2, 1.0, Z) * sstep(0.3, 0.4, Z) * near
        F.f -= 0.006 * pulse(Z + 0.55 * X * (1 if v % 2 else -1), 0.075, 3) * sstep(1.25, 1.35, Z) * sstep(1.72, 1.6, Z) * near
    else:
        F.f -= 0.006 * pulse(X, 0.075, 3) * sstep(1.08, 1.0, Z) * sstep(0.82, 0.9, Z) * near
        if armored:
            F.f -= 0.005 * pulse(Z, 0.06, 3) * sstep(1.25, 1.32, Z) * sstep(1.75, 1.68, Z) * near
    # 연잎 받침과 두광(가는 고리)
    if kind != "king":
        F.add(E((0, -0.02, 0.03), (0.36, 0.20, 0.05)), 0.02)
        for i in range(-3, 4):
            F.add(E((i * 0.10, -0.05, 0.035), (0.055, 0.17, 0.045)), 0.012)
    if kind != "vajra":
        F.add(sd_torus(head_c + (0, 0.02, 0.0), 0.215, 0.013))
    return F


def figure_mesh(kind, variant=0):
    key = (kind, variant)
    if key not in _FIG_CACHE:
        _FIG_CACHE[key] = sculpt_figure(kind, variant).to_mesh(f"부조_{kind}_{variant}")
    return _FIG_CACHE[key]


def place_figure(col, mat, F, kind, z0, h, variant=0, mirror=False, x=0.0, y=0.0):
    """F: 벽 국소좌표(y>0 = 방 안쪽). 높이 h 로 맞추고 깊이를 눌러 돋을새김으로 붙인다."""
    me = figure_mesh(kind, variant)
    base_h = 1.02 if kind == "seated" else 2.2
    s = h / base_h
    depth = RELIEF_DEPTH.get(kind, 0.33)
    # 조각의 정면(-Y)이 방 안쪽(+Y)을 보도록 180° 돌림
    Mloc = (Matrix.Translation((x, y, z0))
            @ Matrix.Diagonal((-s if not mirror else s, -s * depth, s, 1)))
    if mirror:   # 좌우 반전 시 면 방향이 뒤집히지 않도록 별도 메시를 반전
        key = (kind, variant, "m")
        if key not in _FIG_CACHE:
            m2 = me.copy()
            m2.flip_normals()
            _FIG_CACHE[key] = m2
        me = _FIG_CACHE[key]
    else:
        pass
    ob = _obj(f"부조_{kind}", me, mat, col, F @ Mloc)
    return ob


# ---------------------------------------------------------------------------
# 주실 벽
# ---------------------------------------------------------------------------
def build_rotunda(M):
    col = get_collection("주실_Rotunda")
    walls = Builder("주실_벽", M["granite"], col)
    relief = Builder("주실_부조", M["relief"], col)
    niche_dark = Builder("감실_안쪽", M["shadow"], col)
    ansang = Builder("안상_무늬", M["floor"], col)

    a0 = -math.pi / 2 + GAP_ANG
    span = math.tau - 2 * GAP_ANG
    n = 15
    step = span / n
    pw = 2 * R * math.sin(step / 2)     # 판석 현 길이 ≈ 1.25 m (실측 평균 1.16~1.23 m)

    def in_gap(a):
        return abs(math.atan2(math.sin(a + math.pi / 2), math.cos(a + math.pi / 2))) < GAP_ANG

    # 안상석 8개(좌우 4개씩) — 앞면에 안상(眼象) 무늬 테두리
    nb = 8
    bstep = span / nb
    for i in range(nb):
        a = a0 + (i + 0.5) * bstep
        F = wall_frame(a, R_BASE)
        bw = 2 * R_BASE * math.sin(bstep / 2) * 0.998
        walls.box(F @ TRS((0, -1.5 * TR / 2, BASE_H / 2), scale=(bw, 1.5 * TR, BASE_H)))
        for k in range(3):                       # 안상 장식: 얕게 돋을새김한 테
            cx = (k - 1) * bw / 3
            relief.box(F @ TRS((cx, 0.006, BASE_H * 0.5), scale=(bw / 3 * 0.8, 0.012, BASE_H * 0.62)))
            ansang.box(F @ TRS((cx, 0.009, BASE_H * 0.5), scale=(bw / 3 * 0.66, 0.012, BASE_H * 0.46)))

    # 불상판석 15개 (입구→뒷벽 중앙(7) 십일면관음)
    kinds = ["deva", "bodhi"] + ["disciple"] * 5 + ["guanyin"] + ["disciple"] * 5 + ["bodhi", "deva"]
    for i in range(n):
        a = a0 + (i + 0.5) * step
        F = wall_frame(a)
        walls.box(F @ TRS((0, -PANEL_T / 2, BASE_H + PANEL_H / 2), scale=(pw * 0.995, PANEL_T, PANEL_H)))
        vi = min(i, n - 1 - i)                       # 좌우 대칭 위치는 같은 조각을 거울상으로
        place_figure(col, M["relief"], F, kinds[i], BASE_H + 0.05,
                     2.18 if kinds[i] == "guanyin" else 2.25, variant=vi % 4, mirror=i > n // 2)

    # 이맛돌 (판석 위 띠, 입구 쪽은 첨차석으로 이어짐)
    seg_n = 96
    for k in range(seg_n):
        a = -math.pi / 2 + (k + 0.5) / seg_n * math.tau
        if in_gap(a):
            continue
        w = 2 * R * math.sin(math.pi / seg_n) * 1.04
        walls.box(wall_frame(a) @ TRS((0, -LINTEL_H / 2 + 0.03, PANEL_TOP + LINTEL_H / 2),
                                      scale=(w, LINTEL_H, LINTEL_H)))

    # 감실 띠: 뒷벽 광배 좌우로 5개씩 연속 배치
    unit = (NICHE_W + NICHE_POST) / R          # 감실 하나 + 기둥 하나의 각
    first = math.pi / 2 + 0.5 * unit + 0.32    # 광배 자리를 비우고 시작 (추정)
    niche_angles = []
    for s_ in (-1, 1):
        for k in range(5):
            niche_angles.append(math.pi / 2 + s_ * (first - math.pi / 2 + k * unit))
    zb, zt = LINTEL_TOP, WALL_H
    for idx, a in enumerate(niche_angles):
        F = wall_frame(a)
        depth = 0.62
        niche_dark.box(F @ TRS((0, -depth, (zb + zt) / 2), scale=(NICHE_W, 0.04, zt - zb)))
        walls.box(F @ TRS((0, -depth - 0.25, (zb + zt) / 2), scale=(NICHE_W + 0.2, 0.4, zt - zb)))
        for sd in (-1, 1):                       # 감실 기둥(벽면돌)
            walls.box(F @ TRS((sd * (NICHE_W + NICHE_POST) / 2, -depth / 2, (zb + zt) / 2 - 0.12),
                              scale=(NICHE_POST, depth + 0.05, zt - zb - 0.24)))
        # 덮개돌: 폭 5¼ TR, 앞면에 아치 양각
        walls.box(F @ TRS((0, -depth / 2, zt - 0.14), scale=(5.25 * TR, depth + 0.05, 0.28)))
        for sd in (-1, 1):                       # 감실 윗모서리를 둥글린 홍예 모양
            walls.box(F @ TRS((sd * (NICHE_W / 2 - 0.02), -depth / 2, zt - 0.3), (0, math.pi / 4, 0),
                              (0.22, depth, 0.22)))
        relief.box(F @ TRS((0, 0.02, zt - 0.14), scale=(NICHE_W * 0.9, 0.03, 0.05)))
        # 감실 좌상 (10개 중 8개만 남아 있음 — 입구 쪽 두 감실은 비움[추정 위치])
        if idx % 5 == 4:
            continue
        fz = zb + 0.02
        place_figure(col, M["relief"], F, "seated", fz, 1.0, variant=idx % 2, mirror=idx >= 5, y=-0.3)

    # 감실 사이를 채우는 상부 벽 (광배 자리와 입구 위 포함)
    for k in range(seg_n):
        a = -math.pi / 2 + (k + 0.5) / seg_n * math.tau
        if any(abs(math.atan2(math.sin(a - na), math.cos(a - na))) < (unit / 2) for na in niche_angles):
            continue
        w = 2 * R * math.sin(math.pi / seg_n) * 1.04
        z_start = COR_H if in_gap(a) else LINTEL_TOP
        walls.box(wall_frame(a) @ TRS((0, -0.3, (z_start + WALL_H) / 2), scale=(w, 0.6, WALL_H - z_start)))
    # 돔 받침 돌림띠
    for k in range(seg_n):
        a = (k + 0.5) / seg_n * math.tau
        w = 2 * R * math.sin(math.pi / seg_n) * 1.06
        walls.box(wall_frame(a) @ TRS((0, -0.05, WALL_H + 0.08), scale=(w, 0.4, 0.16)))

    # 뒷벽 연화 광배 — 민무늬 원판 둘레를 연꽃잎이 두른다 (중심 높이는 백호와 겹치도록 계산)
    F = wall_frame(math.pi / 2)
    hz, hr_ = HALO_Z, 1.0       # 감실 띠 가운데에 세운 둥근 광배석, 띠 위로 솟는다
    disc = lambda r, y, t: relief.cyl(F @ TRS((0, y, hz), (math.pi / 2, 0, 0)), r, r, t, 96)
    F = F @ Matrix.Translation((0, 0.24, 0))  # 돔 첫 단에 가리지 않게 앞으로 내어 붙임
    disc(hr_, -0.06, 0.22)                    # 바탕(광배석)
    disc(hr_ * 0.70, 0.045, 0.03)             # 안쪽 민무늬 원판
    npet = 28
    for j in range(npet):
        t = (j + 0.5) / npet * math.tau
        rr = hr_ * 0.845
        for sz, yy, th in ((1.0, 0.05, 0.020), (0.66, 0.062, 0.016)):   # 겹으로 새긴 꽃잎
            relief.sphere(F @ TRS((rr * math.cos(t), yy, hz + rr * math.sin(t)),
                                  (0, -t, 0), (hr_ * 0.135 * sz, th, hr_ * 0.088 * sz)), 16, 8)
    for rr_, tk in ((hr_ * 0.705, 0.012), (hr_ * 0.99, 0.014)):         # 테두리 선
        for j in range(120):
            t = j / 120 * math.tau
            relief.sphere(F @ TRS((rr_ * math.cos(t), 0.052, hz + rr_ * math.sin(t)),
                                  scale=(0.035, tk, 0.035)), 6, 4)

    # 벽 뒤 뒤채움 석재 — 이음매 틈으로 바깥이 보이지 않게
    back = Builder("주실_뒤채움", M["granite"], col)
    ga = -math.pi / 2 + GAP_ANG + 0.02
    back.tube(R + PANEL_T + 0.05, R + 1.6, -0.2, LINTEL_TOP + 0.05, ga, ga + math.tau - 2 * (GAP_ANG + 0.02))
    back.tube(R + 0.62 + 0.5, R + 1.6, LINTEL_TOP, WALL_H + 0.3, 0, math.tau)
    back.finish(smooth=False)

    # 바닥
    floor = Builder("주실_바닥", M["floor"], col)
    floor.cyl(TRS((0, 0, -0.1)), R + 0.6, R + 0.6, 0.2, 96)
    floor.finish(smooth=False)
    walls.finish(smooth=False)
    relief.finish()
    niche_dark.finish(smooth=False)
    ansang.finish(smooth=False)

# ---------------------------------------------------------------------------
# 돔
# ---------------------------------------------------------------------------
def build_dome(M):
    col = get_collection("돔_Dome")
    dome = Builder("돔_판석", M["granite"], col)
    tenon = Builder("돔_주먹돌", M["granite"], col)
    rings = 5
    phi_max = math.radians(80)
    c = Vector((0, 0, WALL_H))
    for k in range(rings):
        p0 = k / rings * phi_max
        p1 = (k + 1) / rings * phi_max
        pm = (p0 + p1) / 2
        rr = R * math.cos(pm)
        cnt = max(8, round(math.tau * rr / 1.15))
        h = R * (p1 - p0)
        for j in range(cnt):
            th = (j + 0.5 + 0.5 * (k % 2)) / cnt * math.tau
            radial = Vector((math.cos(th) * math.cos(pm), math.sin(th) * math.cos(pm), math.sin(pm)))
            pos = c + radial * (R + 0.18)
            y = -radial
            x = Vector((-math.sin(th), math.cos(th), 0))
            z = x.cross(y)
            F = Matrix((x, y, z)).transposed().to_4x4()
            F.translation = pos
            w = math.tau * rr / cnt
            dome.box(F @ TRS(scale=(w * 0.98, 0.36, h * 1.06)))
        # 주먹돌: 3~5단 경계에 10개씩
        if k >= 2:
            for j in range(10):
                th = (j + 0.25 * k) / 10 * math.tau
                radial = Vector((math.cos(th) * math.cos(p0), math.sin(th) * math.cos(p0), math.sin(p0)))
                # 쐐기돌: 판석 사이에 끼워 돔 바깥으로 길게 뻗는 막대, 안쪽엔 머리만 보인다
                xt = Vector((-math.sin(th), math.cos(th), 0))
                Fw = Matrix((xt, -radial, xt.cross(-radial))).transposed().to_4x4()
                Fw.translation = c + radial * (R + 0.95)
                dome.box(Fw @ TRS(scale=(0.34, 2.2, 0.30)))
                tenon.sphere(TRS(c + radial * (R - 0.16)) @ Fw.to_3x3().to_4x4()
                             @ TRS(scale=(0.21, 0.13, 0.18)), 16, 10)
    # 판석 뒤 돔 외피(틈으로 하늘이 보이지 않도록)
    dome.hemisphere(c, R + 0.37)
    # 연화 덮개돌
    top = c + Vector((0, 0, R * math.sin(phi_max)))
    cap_r = R * math.cos(phi_max) + 0.15
    dome.cyl(TRS(top + Vector((0, 0, 0.2))), cap_r, cap_r, 0.5, 48)
    for j in range(16):
        t = j / 16 * math.tau
        tenon.sphere(TRS(top + Vector((0.4 * math.cos(t), 0.4 * math.sin(t), -0.08)),
                         (0, 0, t), (0.2, 0.08, 0.04)), 12, 6)
    tenon.sphere(TRS(top + Vector((0, 0, -0.08)), scale=(0.16, 0.16, 0.06)), 16, 8)
    dome.finish(smooth=False)
    tenon.finish()


# ---------------------------------------------------------------------------
# 비도와 전실
# ---------------------------------------------------------------------------
def build_corridor_antechamber(M):
    col = get_collection("비도_전실")
    W = Builder("비도_전실_벽", M["granite"], col)
    RL = Builder("비도_전실_부조", M["relief"], col)
    wood = Builder("전실_목조", M["wood"], col)
    fl = Builder("비도_전실_바닥", M["floor"], col)

    def straight_wall(F, length, kind, n_fig, fig_h, eaves=False):
        """안상석 + 불상판석 + 처마돌로 이루어진 직선 벽 (F: 벽 중앙의 국소좌표)."""
        W.box(F @ TRS((0, -1.5 * TR / 2 + TR / 4, BASE_H / 2), scale=(length, 1.5 * TR, BASE_H)))
        W.box(F @ TRS((0, -PANEL_T / 2, BASE_H + PANEL_H / 2), scale=(length, PANEL_T, PANEL_H)))
        if eaves:   # 전실: 긴 처마돌 위로 머릿돌이 십자로 교차하며 안팎으로 내민다
            W.box(F @ TRS((0, -0.15, PANEL_TOP + LINTEL_H / 2), scale=(length, 0.78, LINTEL_H)))
        else:
            W.box(F @ TRS((0, -LINTEL_H / 2 + 0.03, PANEL_TOP + LINTEL_H / 2),
                          scale=(length, LINTEL_H, LINTEL_H)))
        pw = length / n_fig
        for k in range(n_fig):
            x = -length / 2 + (k + 0.5) * pw
            if eaves:
                W.box(F @ TRS((x, -0.2, PANEL_TOP + LINTEL_H / 2 + 0.02), scale=(0.44, 1.55, LINTEL_H + 0.1)))
            # 기단석의 안상(眼象) 무늬
            RL.box(F @ TRS((x, TR / 4 + 0.006, BASE_H * 0.5), scale=(pw * 0.84, 0.012, BASE_H * 0.62)))
            fl.box(F @ TRS((x, TR / 4 + 0.009, BASE_H * 0.5), scale=(pw * 0.70, 0.012, BASE_H * 0.46)))
            Fk = F @ Matrix.Translation((x, 0, 0))
            place_figure(col, M["relief"], Fk, kind, BASE_H + 0.05, fig_h, variant=k)
            if k:                                    # 판석 이음매
                RL.box(F @ TRS((x - pw / 2, 0.004, BASE_H + PANEL_H / 2), scale=(0.012, 0.01, PANEL_H)))

    # 비도: 사천왕 좌우 2구씩
    # 면이 겹치면 Cycles에서 검게 나오므로 비도 벽 끝은 금강역사 벽 앞면보다 5 cm 뒤에서 끝낸다
    yc = (COR_Y0 + COR_Y1) / 2
    cl = COR_LEN - 0.05
    for s_ in (-1, 1):
        F = frame((s_ * COR_HALF, yc + 0.025, 0), (-s_, 0, 0))
        straight_wall(F, cl, "king", 2, 2.35)
        W.box(TRS((s_ * (COR_HALF + 0.5), yc + 0.4, (LINTEL_TOP + WALL_H) / 2),
                  scale=(0.6, COR_LEN - 0.8, WALL_H - LINTEL_TOP)))
        # 주실 입구 양옆(접힌 천부상 판석 자리)을 막는 벽
        W.box(TRS((s_ * (COR_HALF + 0.33), ENT_Y - 0.05, COR_H / 2), scale=(0.62, 0.7, COR_H)))
    # 비도 천장 장대석
    for k in range(4):
        y = COR_Y1 + (k + 0.5) * COR_LEN / 4
        W.box(TRS((0, y, COR_H + 0.2), scale=(2 * COR_HALF + 0.3, COR_LEN / 4 * 0.97, 0.4)))
    W.box(TRS((0, yc + 0.4, (COR_H + 0.4 + WALL_H + 0.6) / 2),
              scale=(2 * COR_HALF + 1.2, COR_LEN - 0.8, WALL_H + 0.2 - COR_H)))
    # 주실 입구 팔각 돌기둥: 연꽃 받침 + 중간의 연꽃 띠 + 첨차석, 그 위에 걸친 홍예석(아치)
    xp, yp, o8 = COR_HALF - 0.18, COR_Y0 + 0.02, (0, 0, math.pi / 8)
    cap_top = 4.0
    for s_ in (-1, 1):
        x = s_ * xp
        W.cyl(TRS((x, yp, 0.06), o8), 0.36, 0.36, 0.12, 8)
        W.cyl(TRS((x, yp, 0.24)), 0.34, 0.23, 0.24, 20)                      # 연꽃 받침
        W.cyl(TRS((x, yp, 2.0), o8), 0.20, 0.20, 3.30, 8)                    # 기둥 몸
        W.cyl(TRS((x, yp, 1.78)), 0.21, 0.31, 0.14, 20)                      # 연꽃 띠
        W.cyl(TRS((x, yp, 1.92)), 0.31, 0.21, 0.14, 20)
        for j in range(8):
            t = j / 8 * math.tau
            RL.sphere(TRS((x + 0.27 * math.cos(t), yp + 0.27 * math.sin(t), 0.24), (0, 0.6, t),
                          (0.09, 0.08, 0.03)), 10, 6)
            RL.sphere(TRS((x + 0.27 * math.cos(t), yp + 0.27 * math.sin(t), 1.85), (0, 0, t),
                          (0.06, 0.09, 0.11)), 10, 6)
        W.box(TRS((x, yp, cap_top - 0.175), scale=(0.92, 0.62, 0.35)))       # 첨차석
    rise, th_ = 0.45, 0.30
    rho = (xp * xp + rise * rise) / (2 * rise)
    a_max, cz = math.asin(xp / rho), cap_top + rise - rho
    for j in range(11):
        t = -a_max + (j + 0.5) / 11 * 2 * a_max
        W.box(TRS((rho * math.sin(t), yp, cz + rho * math.cos(t) - th_ / 2), (0, t, 0),
                  (2 * rho * a_max / 11 * 1.03, 0.60, th_)))

    # 전실: 팔부신중 좌우 4구씩
    ay = (COR_Y1 + ANT_Y1) / 2
    for s_ in (-1, 1):
        F = frame((s_ * ANT_HALF, ay, 0), (-s_, 0, 0))
        straight_wall(F, ANT_LEN, "guardian", 4, 2.1, eaves=True)
        # 전실 앞끝에서 안쪽으로 꺾이는 기단석
        W.box(TRS((s_ * (ANT_HALF - 0.42), ANT_Y1 + 0.24, BASE_H / 2), scale=(0.85, 0.46, BASE_H)))
        W.box(TRS((s_ * (ANT_HALF + 0.6), ay, (LINTEL_TOP + ANT_H) / 2), scale=(0.8, ANT_LEN, ANT_H - LINTEL_TOP)))
        # 비도 입구 좌우의 금강역사 벽 (전실 쪽을 향함)
        wl = ANT_HALF - COR_HALF
        F = frame((s_ * (COR_HALF + wl / 2), COR_Y1, 0), (0, -1, 0))
        straight_wall(F, wl, "vajra", 1, 2.45, eaves=True)
    W.box(TRS((0, COR_Y1 + 0.35, (LINTEL_TOP + ANT_H) / 2), scale=(2 * ANT_HALF, 0.7, ANT_H - LINTEL_TOP)))
    # 전실 돌천장: 머릿돌 위에 얹힌 판석 (단면 뷰에서는 숨김)
    ceil = Builder("전실_천장", M["granite"], col)
    ceil.box(TRS((0, ay, LINTEL_TOP + 0.26), scale=(2 * ANT_HALF + 1.4, ANT_LEN, 0.3)))
    ceil.finish(smooth=False)
    # 목조 전실 지붕 (현대 목조 전각을 단순화)
    wood.box(TRS((0, ay - 0.5, ANT_H + 0.1), scale=(2 * ANT_HALF + 1.6, ANT_LEN + 1.2, 0.2)))
    for k in range(7):
        wood.box(TRS((0, ANT_Y1 + 0.3 + k * 0.68, ANT_H - 0.08), scale=(2 * ANT_HALF, 0.18, 0.16)))
    for s_ in (-1, 1):
        wood.cyl(TRS((s_ * (ANT_HALF - 0.1), ANT_Y1 - 0.15, ANT_H / 2)), 0.18, 0.18, ANT_H, 20)
    wood.box(TRS((0, ANT_Y1 - 0.15, ANT_H - 0.2), scale=(2 * ANT_HALF + 0.4, 0.32, 0.4)))

    # 바닥 (주실 바닥 윗면과 겹치지 않도록 살짝 낮춤) + 바깥 마당
    fl.box(TRS((0, (COR_Y0 + 0.4 + ANT_Y1) / 2, -0.104),
               scale=(2 * ANT_HALF + 1.6, COR_Y0 + 0.4 - ANT_Y1, 0.2)))
    fl.box(TRS((0, ANT_Y1 - 6, -0.15), scale=(24, 12, 0.2)))
    W.finish(smooth=False)
    RL.finish()
    wood.finish(smooth=False)
    fl.finish(smooth=False)

# ---------------------------------------------------------------------------
# 조명 · 카메라 · 렌더
# ---------------------------------------------------------------------------
def add_light(name, kind, loc, rot, energy, color=(1, 1, 1), size=1.0, col=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == 'AREA':
        ld.size = size
    elif kind in ('POINT', 'SPOT'):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    (col or bpy.context.scene.collection).objects.link(ob)
    return ob


def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def setup_lights():
    col = get_collection("조명_Lights")
    # 전실 입구로 들어오는 바깥 빛
    add_light("입구_빛", 'AREA', (0, ANT_Y1 - 1.5, 2.2), (math.radians(90), 0, 0),
              300, (1.0, 0.93, 0.82), 6.0, col)
    # 비도를 지나 본존을 비추는 빛
    add_light("본존_스포트", 'SPOT', (0, COR_Y1, 3.0), (0, 0, 0), 60,
              (1.0, 0.9, 0.75), 0.6, col)
    look_at(col.objects["본존_스포트"], (0, BUDDHA_Y, 3.4))
    col.objects["본존_스포트"].data.spot_size = math.radians(55)
    col.objects["본존_스포트"].data.spot_blend = 0.6
    # 주실 내부 은은한 반사광
    add_light("주실_반사광", 'POINT', (0, -1.5, 5.5), (0, 0, 0), 25, (1.0, 0.85, 0.7), 1.5, col)
    # 참고 사진처럼 왼쪽 아래에서 비스듬히 올려 비추는 주광
    add_light("주광_좌하", 'SPOT', (-0.9, ENT_Y - 1.3, 0.8), (0, 0, 0), 650, (1.0, 0.93, 0.84), 0.12, col)
    look_at(col.objects["주광_좌하"], (0.1, BUDDHA_Y, PED_H + 1.7))
    col.objects["주광_좌하"].data.spot_size = math.radians(75)
    col.objects["주광_좌하"].data.spot_blend = 0.5
    # 얼굴 조형이 드러나도록 비스듬한 위쪽 앞에서 부드러운 빛
    add_light("얼굴_키라이트", 'AREA', (-1.6, BUDDHA_Y - 1.6, 5.0), (0, 0, 0), 12,
              (1.0, 0.92, 0.82), 0.8, col)
    look_at(col.objects["얼굴_키라이트"], (0, BUDDHA_Y - 0.3, 4.1))
    add_light("광배_림라이트", 'POINT', (0, 2.4, 2.5), (0, 0, 0), 15, (1.0, 0.8, 0.6), 0.5, col)

    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.45, 0.55, 0.7, 1)
        bg.inputs["Strength"].default_value = 0.25


CAMERAS = {
    #  이름        위치                        바라볼 점                 렌즈
    "main":    ((0, ANT_Y1 + 0.8, 1.65), (0, BUDDHA_Y, 2.9), 28),
    "inside":  ((-1.1, -2.6, 1.3),       (0.2, BUDDHA_Y, 3.6), 14),
    "dome":    ((0, -1.2, 1.0),          (0, -0.3, 8.0), 12),
    "face":    ((0.55, BUDDHA_Y - 2.1, 3.95), (0, BUDDHA_Y - 0.1, 4.08), 75),
    "ref":     ((-0.1, BUDDHA_Y - 3.5, PED_H + 1.2), (0, BUDDHA_Y + 0.2, PED_H + 1.6), 22),
    "exterior": ((8.5, -11.0, 15.0),     (0, -1.0, 6.5), 30),
    "cutaway": ((7.5, -13.5, 13.0),      (0, -2.5, 1.2), 30),
}


def make_camera(name):
    loc, tgt, lens = CAMERAS[name]
    if name == "face":   # 실측 크기로 옮겨진 머리 중심(HEAD_C)을 따라감
        tgt = HEAD_C + Vector((0, -0.1, -0.05))
        loc = HEAD_C + Vector((0.6, -2.7, -0.2))
    cd = bpy.data.cameras.new("CAM_" + name)
    cd.lens = lens
    cd.clip_start = 0.05
    ob = bpy.data.objects.new("CAM_" + name, cd)
    ob.location = loc
    get_collection("카메라_Cameras").objects.link(ob)
    look_at(ob, tgt)
    return ob


def setup_render(samples, res):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    try:
        sc.cycles.use_denoising = True
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    try:
        sc.view_settings.view_transform = 'AgX'
    except Exception:
        sc.view_settings.view_transform = 'Filmic'
    sc.view_settings.look = 'None'
    # GPU (맥: Metal)
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for t in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                prefs.compute_device_type = t
                break
            except Exception:
                continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != 'CPU']
        for d in prefs.devices:
            d.use = True
        sc.cycles.device = 'GPU' if gpus else 'CPU'
        print("[석굴암] Cycles device:", sc.cycles.device, [d.name for d in gpus])
    except Exception as e:
        print("[석굴암] GPU 설정 생략:", e)


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------
def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
        for d in list(coll):
            coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


def build():
    clear_scene()
    M = {
        "granite": stone_material("화강암", (0.52, 0.49, 0.45), (0.70, 0.67, 0.62), 5.0, 0.3),
        "relief":  stone_material("부조_화강암", (0.60, 0.57, 0.52), (0.76, 0.73, 0.68), 7.0, 0.2),
        "buddha":  stone_material("본존_화강암", (0.50, 0.48, 0.44), (0.74, 0.71, 0.66), 3.0, 0.35, 0.72),
        "floor":   stone_material("바닥석", (0.38, 0.36, 0.33), (0.52, 0.50, 0.46), 2.0, 0.4),
        "wood":    flat_material("단청_목재", (0.32, 0.12, 0.07), 0.7),
        "shadow":  flat_material("감실_그늘", (0.05, 0.045, 0.04), 1.0),
    }
    build_buddha(M)        # 광배 높이를 계산하므로 주실보다 먼저
    build_rotunda(M)
    build_dome(M)
    build_corridor_antechamber(M)
    setup_lights()
    for name in CAMERAS:
        make_camera(name)
    bpy.context.scene.camera = bpy.data.objects["CAM_main"]


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"render": False, "views": ["main"], "samples": 128, "res": (1920, 1080),
           "out": os.path.join(os.getcwd(), "renders"), "save": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--render":
            opt["render"] = True
        elif a == "--views":
            opt["views"] = argv[i + 1].split(","); i += 1
        elif a == "--samples":
            opt["samples"] = int(argv[i + 1]); i += 1
        elif a == "--res":
            opt["res"] = (int(argv[i + 1]), int(argv[i + 2])); i += 2
        elif a == "--out":
            opt["out"] = argv[i + 1]; i += 1
        elif a == "--save":
            opt["save"] = argv[i + 1]; i += 1
        i += 1
    return opt


def render_views(opt):
    sc = bpy.context.scene
    os.makedirs(opt["out"], exist_ok=True)
    hide_for_cutaway = ["돔_판석", "돔_주먹돌", "전실_목조", "전실_천장"]
    for v in opt["views"]:
        sc.camera = bpy.data.objects["CAM_" + v]
        for n in hide_for_cutaway:
            bpy.data.objects[n].hide_render = (v == "cutaway")
        sc.render.filepath = os.path.join(opt["out"], f"seokguram_{v}.png")
        print("[석굴암] 렌더:", sc.render.filepath)
        bpy.ops.render.render(write_still=True)
    for n in hide_for_cutaway:
        bpy.data.objects[n].hide_render = False
    sc.camera = bpy.data.objects["CAM_main"]


if __name__ == "__main__":
    opt = parse_args()
    build()
    setup_render(opt["samples"], opt["res"])
    if opt["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt["save"]))
    if opt["render"]:
        render_views(opt)
    print("[석굴암] 완료")
