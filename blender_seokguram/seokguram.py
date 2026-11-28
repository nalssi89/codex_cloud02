"""
석굴암(石窟庵) 절차적 모델링 스크립트 — Blender 4.x / 5.x

구성
  - 전실(前室): 팔부신중 부조 8구, 금강역사 2구, 목조 지붕
  - 비도(扉道): 사천왕 부조 4구, 팔각 돌기둥 2개
  - 주실(主室): 원형 평면(지름 약 6.8 m), 벽면 부조 15구
               (범천·제석천, 문수·보현보살, 십대제자, 십일면관음),
               감실 10개, 뒷벽 연화 광배
  - 돔 천장: 5단 판석 + 주먹돌(돌못) 30개 + 연화 덮개돌
  - 본존불: 항마촉지인 좌상, 팔각 연화대좌, 나발(螺髮)

사용법
  1) Blender GUI: Scripting 탭에서 이 파일을 열고 ▶ Run Script
     → 장면만 생성 (F12로 렌더)
  2) 터미널(맥):
     /Applications/Blender.app/Contents/MacOS/Blender -b -P seokguram.py -- \
         --render --views main,inside,dome,face,cutaway --samples 128 --res 1920 1080 \
         --out ./renders --save ./seokguram.blend
"""

import bpy
import bmesh
import math
import os
import sys
from mathutils import Matrix, Vector, Euler

# ---------------------------------------------------------------------------
# 치수 (m)
# ---------------------------------------------------------------------------
R = 3.4             # 주실 반지름
WALL_H = 5.0        # 돔이 시작되는 높이
PANEL_TOP = 2.45    # 부조 판석 상단
GAP_HALF = 1.4      # 주실 입구 반폭
COR_LEN = 3.0       # 비도 길이
COR_H = 3.4         # 비도 높이
ANT_LEN = 4.4       # 전실 길이
ANT_HALF = 3.3      # 전실 반폭
ANT_H = 4.2         # 전실 높이
BUDDHA_Y = 0.55     # 본존불은 중심보다 약간 뒤에 앉아 있음

GAP_ANG = math.asin(GAP_HALF / R)
COR_Y0 = -R * math.cos(GAP_ANG)          # 비도 시작(주실 쪽)
COR_Y1 = COR_Y0 - COR_LEN                # 비도 끝(전실 쪽)
ANT_Y1 = COR_Y1 - ANT_LEN                # 전실 앞면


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
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[1].position = 0.65
    bmp = N.new("ShaderNodeBump")
    bmp.inputs["Strength"].default_value = bump
    bmp.inputs["Distance"].default_value = 0.01   # 기본값 1 m는 법선을 뒤집어 검게 나옴
    L.new(tc.outputs["Object"], noise.inputs["Vector"])
    L.new(tc.outputs["Object"], fine.inputs["Vector"])
    L.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(fine.outputs["Fac"], bmp.inputs["Height"])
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
# 부조상 (벽면 국소좌표에서)
# ---------------------------------------------------------------------------
def relief_figure(B, F, kind="disciple", z0=0.35, h=1.95):
    """F: frame 행렬. 국소 y>0 이 방 안쪽(판석 앞면은 y=0)."""
    def L(x, y, z, sx, sy, sz, rot=(0, 0, 0)):
        return F @ TRS((x, y, z), rot, (sx, sy, sz))

    w = {"disciple": 0.26, "deva": 0.30, "bodhi": 0.28, "guanyin": 0.30,
         "king": 0.36, "vajra": 0.40, "guardian": 0.32}[kind]
    if kind == "guanyin":
        h = 2.15
    head_z = z0 + h - 0.14
    # 발 받침(연꽃 / 바위)
    B.sphere(L(0, 0.03, z0 + 0.05, w * 1.3, 0.06, 0.07), 16, 8)
    # 옷자락(하체)
    B.sphere(L(0, 0.02, z0 + h * 0.33, w * 0.95, 0.07, h * 0.33), 20, 12)
    # 상체
    B.sphere(L(0, 0.03, z0 + h * 0.66, w, 0.08, h * 0.2), 20, 12)
    # 팔
    for s in (-1, 1):
        ang = 0.12 if kind in ("disciple", "bodhi", "guanyin", "deva") else 0.55
        B.sphere(L(s * w * 0.95, 0.03, z0 + h * 0.6, 0.07, 0.06, h * 0.17,
                   rot=(0, s * ang, 0)), 12, 8)
    # 손 (합장 혹은 지물)
    B.sphere(L(0, 0.09, z0 + h * 0.62, 0.07, 0.05, 0.09), 12, 8)
    # 머리
    B.sphere(L(0, 0.05, head_z, 0.13, 0.08, 0.15), 16, 10)
    # 두광
    if kind != "vajra":
        B.cyl(F @ TRS((0, 0.0, head_z), (math.pi / 2, 0, 0)), 0.27, 0.27, 0.03, 32)
    # 종류별 특징
    if kind == "guanyin":   # 십일면 보관
        for i in range(10):
            a = i / 10 * math.tau
            B.sphere(L(0.11 * math.cos(a), 0.05, head_z + 0.17 + 0.05 * math.sin(a) + 0.05,
                       0.035, 0.035, 0.035), 8, 6)
        B.sphere(L(0, 0.06, head_z + 0.3, 0.045, 0.045, 0.045), 8, 6)
        B.limb(F @ Vector((0.22, 0.08, z0 + 1.2)), F @ Vector((0.18, 0.1, z0 + 0.4)),
               0.025, 0.025, 8)  # 정병/영락
    elif kind in ("deva", "bodhi"):
        B.cyl(F @ TRS((0, 0.05, head_z + 0.18)), 0.07, 0.04, 0.12, 12)  # 보관
    elif kind == "king":   # 사천왕: 칼 / 창
        B.limb(F @ Vector((0.3, 0.1, z0 + 0.3)), F @ Vector((0.4, 0.1, z0 + 1.8)),
               0.025, 0.02, 8)
        B.sphere(L(0, 0.1, z0 + 0.04, 0.3, 0.08, 0.1), 12, 8)  # 밟고 있는 악귀
    elif kind == "vajra":  # 금강역사: 근육질, 주먹
        B.sphere(L(0, 0.08, z0 + h * 0.68, w * 0.8, 0.1, 0.25), 16, 10)
        B.sphere(L(-0.5, 0.1, z0 + h * 0.8, 0.12, 0.1, 0.12), 12, 8)
        B.sphere(L(0.42, 0.1, z0 + h * 0.4, 0.12, 0.1, 0.12), 12, 8)
        B.sphere(L(0, 0.03, z0 + h + 0.05, 0.5, 0.03, 0.06), 16, 8)  # 천의
    elif kind == "guardian":  # 팔부신중: 투구
        B.sphere(L(0, 0.05, head_z + 0.1, 0.15, 0.08, 0.1), 12, 8)


# ---------------------------------------------------------------------------
# 주실 벽
# ---------------------------------------------------------------------------
def build_rotunda(M):
    col = get_collection("주실_Rotunda")
    walls = Builder("주실_벽", M["granite"], col)
    relief = Builder("주실_부조", M["relief"], col)
    niche_dark = Builder("감실_안쪽", M["shadow"], col)

    a0 = -math.pi / 2 + GAP_ANG
    span = math.tau - 2 * GAP_ANG
    n = 15
    step = span / n
    pw = 2 * R * math.sin(step / 2)     # 판석 폭(현)

    # 15구 배치: 입구에서부터 → 뒷벽 중앙(7)이 십일면관음
    kinds = ["deva", "bodhi"] + ["disciple"] * 5 + ["guanyin"] + ["disciple"] * 5 + ["bodhi", "deva"]
    for i in range(n):
        a = a0 + (i + 0.5) * step
        F = wall_frame(a)
        walls.box(F @ TRS((0, -0.2, 0.15), scale=(pw * 1.02, 0.5, 0.3)))          # 기단
        walls.box(F @ TRS((0, -0.2, 1.4), scale=(pw * 0.96, 0.4, 2.1)))           # 판석
        relief_figure(relief, F, kinds[i])
        # 판석 사이 기둥(우주)
        Fe = wall_frame(a0 + i * step)
        walls.box(Fe @ TRS((0, -0.12, 1.3), scale=(0.1, 0.36, 2.3)))
    walls.box(wall_frame(a0 + span) @ TRS((0, -0.12, 1.3), scale=(0.1, 0.36, 2.3)))

    # 판석 위 돌림띠(갑석) + 상부 벽
    seg_n = 72
    for k in range(seg_n):
        a = -math.pi / 2 + (k + 0.5) / seg_n * math.tau
        F = wall_frame(a)
        w = 2 * R * math.sin(math.pi / seg_n) * 1.08
        in_gap = abs(math.atan2(math.sin(a + math.pi / 2), math.cos(a + math.pi / 2))) < GAP_ANG
        z_start = COR_H if in_gap else PANEL_TOP + 0.15
        if not in_gap:
            walls.box(F @ TRS((0, -0.05, PANEL_TOP + 0.07), scale=(w, 0.4, 0.14)))
        else:
            walls.box(F @ TRS((0, -0.25, COR_H + 0.15), scale=(w, 0.7, 0.3)))   # 입구 상인방
        zc = (z_start + WALL_H) / 2
        walls.box(F @ TRS((0, -0.3, zc), scale=(w, 0.4, WALL_H - z_start)))
    # 돔 받침 돌림띠
    for k in range(seg_n):
        a = (k + 0.5) / seg_n * math.tau
        w = 2 * R * math.sin(math.pi / seg_n) * 1.08
        walls.box(wall_frame(a) @ TRS((0, 0.02, WALL_H - 0.08), scale=(w, 0.3, 0.16)))

    # 감실 10개 (판석 2~6, 8~12 위)
    for i in list(range(2, 7)) + list(range(8, 13)):
        a = a0 + (i + 0.5) * step
        F = wall_frame(a)
        zb, zt = 2.75, 3.95
        niche_dark.box(F @ TRS((0, -0.08, (zb + zt) / 2), scale=(0.62, 0.02, zt - zb)))
        for s in (-1, 1):
            walls.box(F @ TRS((s * 0.38, 0.0, (zb + zt) / 2), scale=(0.12, 0.3, zt - zb)))
        walls.box(F @ TRS((0, 0.0, zb - 0.05), scale=(0.9, 0.34, 0.1)))
        walls.cyl(F @ TRS((0, 0.0, zt), (math.pi / 2, 0, 0)), 0.44, 0.44, 0.3, 24)
        # 감실 안 좌상
        relief.sphere(F @ TRS((0, 0.0, zb + 0.16), scale=(0.22, 0.14, 0.12)), 14, 8)
        relief.sphere(F @ TRS((0, -0.02, zb + 0.42), scale=(0.15, 0.1, 0.2)), 14, 8)
        relief.sphere(F @ TRS((0, -0.01, zb + 0.7), scale=(0.08, 0.08, 0.09)), 12, 8)
        relief.cyl(F @ TRS((0, -0.06, zb + 0.6), (math.pi / 2, 0, 0)), 0.22, 0.22, 0.02, 24)

    # 뒷벽 연화 광배 (본존 머리 뒤)
    F = wall_frame(math.pi / 2)
    hz = 4.15
    relief.cyl(F @ TRS((0, 0.02, hz), (math.pi / 2, 0, 0)), 1.0, 1.0, 0.08, 64)
    relief.cyl(F @ TRS((0, 0.07, hz), (math.pi / 2, 0, 0)), 0.35, 0.35, 0.06, 32)
    for k, (rr, cnt, sz) in enumerate(((0.55, 12, 0.14), (0.82, 20, 0.11))):
        for j in range(cnt):
            t = j / cnt * math.tau + k * 0.1
            relief.sphere(F @ TRS((rr * math.cos(t), 0.08, hz + rr * math.sin(t)),
                                  (0, -t, 0), (sz, 0.04, sz * 0.5)), 12, 6)

    # 바닥
    floor = Builder("주실_바닥", M["floor"], col)
    floor.cyl(TRS((0, 0, -0.1)), R + 0.6, R + 0.6, 0.2, 96)
    floor.finish(smooth=False)
    walls.finish(smooth=False)
    relief.finish()
    niche_dark.finish(smooth=False)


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
                p_in = c + radial * (R - 0.32)
                p_out = c + radial * (R + 0.1)
                tenon.limb(p_in, p_out, 0.13, 0.13, 12)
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
# 본존불
# ---------------------------------------------------------------------------
def _g(x, z, cx, cz, sx, sz):
    return math.exp(-((x - cx) / sx) ** 2 - ((z - cz) / sz) ** 2)


def _smooth(a, b, t):
    t = min(1.0, max(0.0, (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def face_relief(x, z):
    """얼굴 정면 변위(m, +면 앞으로 튀어나옴). x: 좌우, z: 머리 중심 기준 높이.
    비례: 눈썹 +0.11 / 눈 +0.035 / 코끝 -0.045 / 입 -0.14 / 턱 -0.27"""
    ax = abs(x)
    d = 0.0
    # 넓고 둥근 이마, 통통한 뺨, 둥근 턱
    d += 0.012 * _g(x, z, 0, 0.17, 0.2, 0.08)
    d += 0.024 * _g(ax, z, 0.19, -0.08, 0.085, 0.1)
    d += 0.03 * _g(x, z, 0, -0.265, 0.075, 0.045)
    d -= 0.04 * _smooth(-0.29, -0.345, z)                      # 턱 밑 → 목으로 들어감
    d -= 0.022 * _g(ax, z, 0.29, -0.24, 0.07, 0.1)           # 갸름한 턱선
    d -= 0.012 * _g(ax, z, 0.25, 0.06, 0.05, 0.06)           # 관자놀이
    # 초승달 눈썹 능선 (바깥쪽으로 처지는 활 모양)
    arc = 0.112 - 0.9 * (ax - 0.13) ** 2
    d += 0.034 * math.exp(-((z - arc) / 0.02) ** 2) * _smooth(0.015, 0.05, ax) * (1 - _smooth(0.24, 0.3, ax))
    # 눈두덩 아래 오목한 눈확
    d -= 0.04 * _g(ax, z, 0.135, 0.06, 0.08, 0.035)
    # 반쯤 감은 눈: 볼록한 윗눈꺼풀 + 아래로 향한 가는 눈매 선 (눈꼬리 살짝 올라감)
    ex = ax - 0.135
    eye_w = math.exp(-(ex / 0.075) ** 6)
    slit = 0.034 + 0.12 * ex + 0.9 * ex * ex
    d += 0.042 * eye_w * math.exp(-((z - (slit + 0.018)) / 0.02) ** 2)   # 윗눈꺼풀
    d += 0.014 * eye_w * math.exp(-((z - (slit - 0.016)) / 0.014) ** 2)  # 아랫눈꺼풀
    d -= 0.024 * eye_w * math.exp(-((z - slit) / 0.006) ** 2)           # 눈매 선
    # 곧고 높은 콧대 (아래로 갈수록 넓고 높아짐)
    t = _smooth(0.13, -0.04, z)
    sx = 0.022 + 0.022 * t
    d += (0.02 + 0.07 * t) * math.exp(-(x / sx) ** 2) * _smooth(-0.075, -0.035, z) * (1 - _smooth(0.1, 0.15, z))
    d += 0.035 * _g(x, z, 0, -0.045, 0.03, 0.026)            # 코끝
    d += 0.045 * _g(ax, z, 0.04, -0.058, 0.02, 0.018)        # 콧방울
    d -= 0.008 * _g(ax, z, 0.022, -0.072, 0.009, 0.006)      # 콧구멍
    d -= 0.014 * _g(ax, z, 0.07, -0.075, 0.01, 0.035)        # 콧방울 옆 주름
    # 인중
    d -= 0.006 * _g(x, z, 0, -0.1, 0.009, 0.018)
    d += 0.004 * _g(ax, z, 0.014, -0.1, 0.005, 0.018)
    # 입술: 작고 도톰, 입꼬리가 살짝 올라간 미소
    mouth = -0.14 + 2.2 * x * x
    mw = math.exp(-(x / 0.068) ** 4)
    d += 0.034 * mw * math.exp(-((z - (mouth + 0.014)) / 0.013) ** 2) * (1 + 0.3 * _g(ax, 0, 0.022, 0, 0.012, 1))
    d += 0.04 * mw * math.exp(-((z - (mouth - 0.018)) / 0.015) ** 2)
    d -= 0.022 * mw * math.exp(-((z - mouth) / 0.0045) ** 2)            # 입술 사이
    d -= 0.01 * _g(ax, z, 0.075, -0.13, 0.012, 0.012)                    # 보조개 같은 입꼬리
    d -= 0.018 * _g(x, z, 0, -0.197, 0.045, 0.012)                       # 아랫입술 밑 홈
    return d


def build_face(M, col, hc, hr):
    F = Builder("본존_머리", M["buddha"], col)
    res = bmesh.ops.create_uvsphere(F.bm, u_segments=320, v_segments=192, radius=1.0,
                                    matrix=TRS(hc, scale=hr))
    for v in res["verts"]:
        p = v.co - hc
        front = -p.y / hr.y
        if p.z < -0.15:                       # 아래턱을 짧게: 입~턱 비례를 맞춤
            v.co.z = hc.z - 0.15 + (p.z + 0.15) * 0.6
            p = v.co - hc
        if front <= 0.2:
            continue
        w = _smooth(0.2, 0.65, front)
        v.co.y -= face_relief(p.x, p.z) * w
    # 백호(미간의 흰 털)
    F.sphere(TRS(hc + Vector((0, -hr.y * 0.935 - 0.012, 0.16)), scale=(0.026, 0.02, 0.026)), 16, 10)
    obj = F.finish()
    mod = obj.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels, mod.render_levels = 0, 1
    return obj


def build_buddha(M):
    col = get_collection("본존불_Buddha")
    ped = Builder("연화대좌", M["granite"], col)
    B = Builder("본존불", M["buddha"], col)
    by = BUDDHA_Y
    oct_rot = (0, 0, math.pi / 8)

    # --- 대좌 ---
    ped.cyl(TRS((0, by, 0.125), oct_rot), 1.5, 1.5, 0.25, 8)                 # 지대석
    ped.cyl(TRS((0, by, 0.425), oct_rot), 1.4, 1.05, 0.35, 8)                # 하대(복련)
    for j in range(16):
        t = j / 16 * math.tau
        ped.sphere(TRS((1.22 * math.cos(t), by + 1.22 * math.sin(t), 0.45),
                       (0, -0.6, t), (0.12, 0.27, 0.07)), 14, 8)
    ped.cyl(TRS((0, by, 0.875), oct_rot), 0.72, 0.72, 0.55, 8)               # 중대석
    for j in range(8):
        t = j / 8 * math.tau
        ped.cyl(TRS((0.72 * math.cos(t), by + 0.72 * math.sin(t), 0.875)), 0.08, 0.08, 0.55, 12)
    ped.cyl(TRS((0, by, 1.325), oct_rot), 0.9, 1.45, 0.35, 8)                # 상대(앙련)
    for j in range(16):
        t = (j + 0.5) / 16 * math.tau
        ped.sphere(TRS((1.2 * math.cos(t), by + 1.2 * math.sin(t), 1.36),
                       (0, 0.7, t), (0.12, 0.28, 0.08)), 14, 8)
    ped.cyl(TRS((0, by, 1.55)), 1.48, 1.48, 0.1, 48)                         # 상대 갑석
    z0 = 1.6

    # --- 몸 (정면 = -Y, 부처의 오른쪽 = -X) ---
    B.sphere(TRS((0, by - 0.15, z0 + 0.3), scale=(1.25, 0.82, 0.33)), 40, 20)          # 결가부좌 다리
    for s in (-1, 1):
        B.sphere(TRS((s * 0.42, by - 0.72, z0 + 0.52), (0, 0, s * 0.4), (0.3, 0.14, 0.09)))  # 발
    B.sphere(TRS((0, by + 0.08, z0 + 0.85), scale=(0.56, 0.42, 0.5)), 40, 20)          # 허리
    B.sphere(TRS((0, by + 0.05, z0 + 1.45), scale=(0.7, 0.42, 0.52)), 40, 20)          # 가슴
    for s in (-1, 1):
        B.sphere(TRS((s * 0.66, by + 0.08, z0 + 1.74), scale=(0.27, 0.28, 0.25)))      # 어깨
    # 왼쪽 어깨를 덮은 가사(편단우견) 주름
    for k in range(4):
        B.sphere(TRS((0.25 - k * 0.12, by - 0.3 + k * 0.01, z0 + 1.15 + k * 0.18),
                     (0, 0.75, 0), (0.06, 0.05, 0.42)), 12, 8)
    # 오른팔 — 항마촉지인: 손끝이 오른 무릎 앞을 가리킴
    sh_r = (-0.68, by + 0.05, z0 + 1.66)
    el_r = (-0.9, by - 0.12, z0 + 1.0)
    hd_r = (-0.82, by - 0.78, z0 + 0.62)
    B.limb(sh_r, el_r, 0.21, 0.17)
    B.limb(el_r, hd_r, 0.16, 0.1)
    B.sphere(TRS((-0.8, by - 0.9, z0 + 0.5), (0.5, 0, 0), (0.1, 0.07, 0.17)))
    # 왼팔 — 손바닥을 위로 무릎 위에
    sh_l = (0.68, by + 0.05, z0 + 1.66)
    el_l = (0.86, by - 0.05, z0 + 1.0)
    hd_l = (0.2, by - 0.5, z0 + 0.7)
    B.limb(sh_l, el_l, 0.21, 0.17)
    B.limb(el_l, hd_l, 0.16, 0.1)
    B.sphere(TRS((0.12, by - 0.55, z0 + 0.68), (0, 0, 0.3), (0.18, 0.13, 0.06)))
    # 가사 자락 (왼어깨에서 흘러내림)
    B.sphere(TRS((0.35, by - 0.35, z0 + 1.35), (0.2, 0.5, 0), (0.12, 0.08, 0.6)), 16, 10)
    # 목과 삼도
    B.cyl(TRS((0, by + 0.02, z0 + 2.08)), 0.21, 0.19, 0.3, 32)
    for k in range(3):
        B.cyl(TRS((0, by + 0.02, z0 + 1.98 + k * 0.08)), 0.215 - k * 0.008, 0.215 - k * 0.008, 0.015, 32)
    # 머리 — 고해상도 타원체에 얼굴 변위를 조각한 별도 오브젝트
    hc = Vector((0, by - 0.02, z0 + 2.5))
    hr = Vector((0.38, 0.4, 0.47))
    build_face(M, col, hc, hr)
    for s in (-1, 1):
        # 길게 늘어진 귀: 귓바퀴 + 두툼한 귓불 + 안쪽 홈
        B.sphere(TRS((s * 0.355, by + 0.04, z0 + 2.4), (0.12, 0, s * 0.06), (0.06, 0.12, 0.25)), 24, 16)
        B.limb((s * 0.39, by + 0.0, z0 + 2.58), (s * 0.4, by - 0.02, z0 + 2.3), 0.016, 0.012, 10)
        B.sphere(TRS((s * 0.37, by - 0.0, z0 + 2.2), scale=(0.05, 0.065, 0.075)), 16, 10)
    # 육계
    uc = Vector((0, by + 0.02, z0 + 2.97))
    ur = Vector((0.25, 0.25, 0.2))
    B.sphere(TRS(uc, scale=ur), 32, 16)
    # 나발(소라 모양 머리카락)
    def curls(center, radii, zmin, n):
        g = math.pi * (3 - math.sqrt(5))
        for i in range(n):
            zz = 1 - 2 * (i + 0.5) / n
            r = math.sqrt(1 - zz * zz)
            t = g * i
            d = Vector((r * math.cos(t), r * math.sin(t), zz))
            if zz < zmin:
                continue
            if d.y < -0.55 and zz < 0.45:      # 얼굴 쪽 제외
                continue
            p = center + Vector((d.x * radii.x, d.y * radii.y, d.z * radii.z)) * 1.0
            B.sphere(TRS(p, scale=(0.025,) * 3), 8, 6)
    curls(hc, hr, 0.15, 700)
    curls(uc, ur, -0.2, 260)
    ped.finish(smooth=False)
    B.finish()


# ---------------------------------------------------------------------------
# 비도와 전실
# ---------------------------------------------------------------------------
def build_corridor_antechamber(M):
    col = get_collection("비도_전실")
    W = Builder("비도_전실_벽", M["granite"], col)
    RL = Builder("비도_전실_부조", M["relief"], col)
    wood = Builder("전실_목조", M["wood"], col)
    fl = Builder("비도_전실_바닥", M["floor"], col)

    # 비도 양 벽 + 천장
    # 비도 벽은 금강역사 벽(두께 0.5) 뒤에서 시작 — 면이 겹치면 Cycles에서 검게 나온다
    cy0, cy1 = COR_Y1 + 0.5, COR_Y0 + 0.6
    yc, cl = (cy0 + cy1) / 2, cy1 - cy0
    for s in (-1, 1):
        W.box(TRS((s * (GAP_HALF + 0.25), yc, COR_H / 2), scale=(0.5, cl, COR_H)))
    W.box(TRS((0, yc, COR_H + 0.2), scale=(2 * GAP_HALF + 1.0, cl, 0.4)))
    for k in range(4):  # 천장 장대석
        W.box(TRS((0, COR_Y1 + 0.4 + k * 0.75, COR_H - 0.05), scale=(2 * GAP_HALF, 0.5, 0.12)))
    # 사천왕 (비도 양쪽 2구씩)
    for s in (-1, 1):
        for k in range(2):
            y = COR_Y1 + 0.85 + k * 1.35
            F = frame((s * GAP_HALF, y, 0), (-s, 0, 0))
            W.box(F @ TRS((0, -0.02, 1.35), scale=(1.15, 0.06, 2.5)))
            relief_figure(RL, F, "king", z0=0.25, h=2.2)
    # 주실 입구 팔각 돌기둥 2개
    for s in (-1, 1):
        x = s * (GAP_HALF - 0.2)
        y = COR_Y0 + 0.05
        W.cyl(TRS((x, y, 0.15), (0, 0, math.pi / 8)), 0.3, 0.3, 0.3, 8)
        W.cyl(TRS((x, y, COR_H / 2), (0, 0, math.pi / 8)), 0.18, 0.18, COR_H, 8)
        W.cyl(TRS((x, y, COR_H - 0.15), (0, 0, math.pi / 8)), 0.3, 0.24, 0.3, 8)

    # 전실
    ay = (COR_Y1 + ANT_Y1) / 2
    for s in (-1, 1):
        W.box(TRS((s * (ANT_HALF + 0.25), ay, ANT_H / 2), scale=(0.5, ANT_LEN, ANT_H)))
        # 비도 입구 좌우 벽 (금강역사가 새겨진 벽)
        xm = s * (GAP_HALF + ANT_HALF) / 2
        W.box(TRS((xm, COR_Y1 + 0.25, ANT_H / 2), scale=(ANT_HALF - GAP_HALF, 0.5, ANT_H)))
        F = frame((xm, COR_Y1, 0), (0, -1, 0))
        relief_figure(RL, F, "vajra", z0=0.3, h=2.3)
        # 팔부신중 (양쪽 4구씩)
        for k in range(4):
            y = ANT_Y1 + 0.6 + k * 1.05
            F = frame((s * ANT_HALF, y, 0), (-s, 0, 0))
            W.box(F @ TRS((0, -0.02, 1.2), scale=(0.95, 0.06, 2.2)))
            relief_figure(RL, F, "guardian", z0=0.25, h=1.85)
    W.box(TRS((0, COR_Y1 + 0.25, (COR_H + ANT_H) / 2 + 0.2),
              scale=(2 * GAP_HALF, 0.5, ANT_H - COR_H)))
    # 목조 전실 지붕 (현대 목조 전각을 단순화)
    wood.box(TRS((0, ay - 0.5, ANT_H + 0.1), scale=(2 * ANT_HALF + 1.2, ANT_LEN + 1.2, 0.2)))
    for k in range(7):
        wood.box(TRS((0, ANT_Y1 + 0.2 + k * 0.7, ANT_H - 0.08), scale=(2 * ANT_HALF, 0.18, 0.16)))
    for s in (-1, 1):
        wood.cyl(TRS((s * (ANT_HALF - 0.1), ANT_Y1 - 0.1, ANT_H / 2)), 0.17, 0.17, ANT_H, 20)
    wood.box(TRS((0, ANT_Y1 - 0.1, ANT_H - 0.2), scale=(2 * ANT_HALF + 0.4, 0.3, 0.4)))

    # 바닥 + 바깥 마당
    fl.box(TRS((0, (COR_Y0 + ANT_Y1) / 2, -0.104), scale=(2 * ANT_HALF + 1, COR_Y0 - ANT_Y1, 0.2)))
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
              900, (1.0, 0.93, 0.82), 6.0, col)
    # 비도를 지나 본존을 비추는 빛
    add_light("본존_스포트", 'SPOT', (0, COR_Y1, 3.0), (0, 0, 0), 1000,
              (1.0, 0.9, 0.75), 0.6, col)
    look_at(col.objects["본존_스포트"], (0, BUDDHA_Y, 3.4))
    col.objects["본존_스포트"].data.spot_size = math.radians(55)
    col.objects["본존_스포트"].data.spot_blend = 0.6
    # 주실 내부 은은한 반사광
    add_light("주실_반사광", 'POINT', (0, -1.5, 5.5), (0, 0, 0), 250, (1.0, 0.85, 0.7), 1.5, col)
    # 얼굴 조형이 드러나도록 비스듬한 위쪽 앞에서 부드러운 빛
    add_light("얼굴_키라이트", 'AREA', (-1.6, BUDDHA_Y - 1.6, 5.0), (0, 0, 0), 220,
              (1.0, 0.92, 0.82), 0.8, col)
    look_at(col.objects["얼굴_키라이트"], (0, BUDDHA_Y - 0.3, 4.1))
    add_light("광배_림라이트", 'POINT', (0, 2.4, 2.5), (0, 0, 0), 120, (1.0, 0.8, 0.6), 0.5, col)

    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.45, 0.55, 0.7, 1)
        bg.inputs["Strength"].default_value = 0.6


CAMERAS = {
    #  이름        위치                        바라볼 점                 렌즈
    "main":    ((0, ANT_Y1 + 0.8, 1.65), (0, BUDDHA_Y, 2.9), 28),
    "inside":  ((-1.1, -2.6, 1.3),       (0.2, BUDDHA_Y, 3.6), 14),
    "dome":    ((0, -1.2, 1.0),          (0, -0.3, 8.0), 12),
    "face":    ((0.55, BUDDHA_Y - 2.1, 3.95), (0, BUDDHA_Y - 0.1, 4.08), 75),
    "cutaway": ((7.5, -13.5, 13.0),      (0, -2.5, 1.2), 30),
}


def make_camera(name):
    loc, tgt, lens = CAMERAS[name]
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
        "buddha":  stone_material("본존_화강암", (0.68, 0.65, 0.60), (0.80, 0.77, 0.72), 3.0, 0.08, 0.6),
        "floor":   stone_material("바닥석", (0.38, 0.36, 0.33), (0.52, 0.50, 0.46), 2.0, 0.4),
        "wood":    flat_material("단청_목재", (0.32, 0.12, 0.07), 0.7),
        "shadow":  flat_material("감실_그늘", (0.05, 0.045, 0.04), 1.0),
    }
    build_rotunda(M)
    build_dome(M)
    build_buddha(M)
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
    hide_for_cutaway = ["돔_판석", "돔_주먹돌", "전실_목조"]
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
