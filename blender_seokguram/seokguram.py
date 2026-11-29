"""
석굴암(石窟庵) 절차적 모델링 스크립트 — Blender 4.x / 5.x

구성
  - 전실(前室): 팔부신중 부조 8구, 금강역사 2구, 목조 지붕
  - 비도(扉道): 사천왕 부조 4구, 팔각 돌기둥 2개
  - 주실(主室): 원형 평면(판석 원 반경 12¼ 당척 ≈ 3.64 m), 벽면 부조 15구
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
COR_H = LINTEL_TOP      # [추정] 통로 천장 = 이맛돌 윗면
ANT_H = 5.6             # [추정] 현대 목조 전실 지붕 높이
PED_H = 1.34            # [실측·위키백과] 연화대좌 높이 1.34 m
BUDDHA_H = 3.5          # [실측·위키백과] 본존 좌상 높이 3.5 m
# [실측] 주실 원의 중심은 팔각 중대석의 앞면에 접한다 → 대좌 중심은 그만큼 뒤
SHAFT_R = 0.72
BUDDHA_Y = SHAFT_R * math.cos(math.pi / 8)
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
        relief_figure(relief, F, kinds[i], z0=BASE_H + 0.06,
                      h=2.18 if kinds[i] == "guanyin" else 2.25)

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
        walls.cyl(F @ TRS((0, -depth * 0.5, zt - 0.3), (math.pi / 2, 0, 0)), NICHE_W / 2, NICHE_W / 2,
                  depth, 32)
        relief.box(F @ TRS((0, 0.02, zt - 0.14), scale=(NICHE_W * 0.9, 0.03, 0.05)))
        # 감실 좌상 (10개 중 8개만 남아 있음 — 입구 쪽 두 감실은 비움[추정 위치])
        if idx % 5 == 4:
            continue
        fz = zb + 0.02
        relief.sphere(F @ TRS((0, -0.3, fz + 0.12), scale=(0.34, 0.2, 0.12)), 16, 8)
        relief.sphere(F @ TRS((0, -0.34, fz + 0.45), scale=(0.2, 0.15, 0.26)), 16, 10)
        relief.sphere(F @ TRS((0, -0.32, fz + 0.82), scale=(0.11, 0.11, 0.13)), 14, 8)
        relief.cyl(F @ TRS((0, -0.5, fz + 0.72), (math.pi / 2, 0, 0)), 0.3, 0.3, 0.03, 32)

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

    # 뒷벽 연화 광배 — 중심 높이는 입구에서 본 백호와 겹치도록 계산
    F = wall_frame(math.pi / 2)
    hz, hr_ = HALO_Z, 1.05      # 반경은 [추정]
    relief.cyl(F @ TRS((0, 0.03, hz), (math.pi / 2, 0, 0)), hr_, hr_, 0.08, 72)
    relief.cyl(F @ TRS((0, 0.08, hz), (math.pi / 2, 0, 0)), 0.33, 0.33, 0.06, 40)
    relief.cyl(F @ TRS((0, 0.1, hz), (math.pi / 2, 0, 0)), 0.18, 0.18, 0.04, 32)
    for k, (rr, cnt, sz) in enumerate(((0.5, 12, 0.15), (0.8, 24, 0.11))):
        for j in range(cnt):
            t = j / cnt * math.tau + k * 0.13
            relief.sphere(F @ TRS((rr * math.cos(t), 0.09, hz + rr * math.sin(t)),
                                  (0, -t, 0), (sz, 0.045, sz * 0.45)), 12, 6)
    # 광배 테두리 구슬띠
    for j in range(48):
        t = j / 48 * math.tau
        relief.sphere(F @ TRS(((hr_ - 0.06) * math.cos(t), 0.08, hz + (hr_ - 0.06) * math.sin(t)),
                              scale=(0.035,) * 3), 8, 6)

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
    return F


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
    # 하체는 부처의 오른쪽으로 5.7° 돌아가 있다 [실측]
    LEG = (Matrix.Translation((0, by, 0)) @ Matrix.Rotation(LEG_TWIST, 4, 'Z')
           @ Matrix.Translation((0, -by, 0)))
    B.sphere(LEG @ TRS((0, by - 0.15, z0 + 0.3), scale=(1.25, 0.82, 0.33)), 40, 20)    # 결가부좌 다리
    for s in (-1, 1):
        B.sphere(LEG @ TRS((s * 0.42, by - 0.72, z0 + 0.52), (0, 0, s * 0.4), (0.3, 0.14, 0.09)))  # 발
    B.sphere(TRS((0, by + 0.08, z0 + 0.85), scale=(0.56, 0.42, 0.5)), 40, 20)          # 허리
    B.sphere(TRS((0, by + 0.05, z0 + 1.45), scale=(0.7, 0.42, 0.52)), 40, 20)          # 가슴
    for s in (-1, 1):
        B.sphere(TRS((s * 0.66, by + 0.08, z0 + 1.74), scale=(0.27, 0.28, 0.25)))      # 어깨
    # 왼쪽 어깨를 덮은 가사(편단우견) 주름
    for k in range(4):
        B.sphere(TRS((0.22 - k * 0.11, by - 0.36, z0 + 1.2 + k * 0.15),
                     (0, 0.75, 0), (0.03, 0.03, 0.17)), 12, 8)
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
    B.sphere(TRS((0.42, by - 0.22, z0 + 1.4), (0.1, 0.35, 0), (0.14, 0.12, 0.42)), 16, 10)
    # 목과 삼도
    B.cyl(TRS((0, by + 0.02, z0 + 2.08)), 0.21, 0.19, 0.3, 32)
    for k in range(3):
        B.cyl(TRS((0, by + 0.02, z0 + 1.98 + k * 0.08)), 0.215 - k * 0.008, 0.215 - k * 0.008, 0.015, 32)
    # 머리 — 고해상도 타원체에 얼굴 변위를 조각한 별도 오브젝트
    hc = Vector((0, by - 0.02, z0 + 2.5))
    hr = Vector((0.38, 0.4, 0.47))
    H = build_face(M, col, hc, hr)
    for s in (-1, 1):
        # 길게 늘어진 귀: 귓바퀴 + 두툼한 귓불 + 안쪽 홈
        H.sphere(TRS((s * 0.355, by + 0.04, z0 + 2.4), (0.12, 0, s * 0.06), (0.06, 0.12, 0.25)), 24, 16)
        H.limb((s * 0.39, by + 0.0, z0 + 2.58), (s * 0.4, by - 0.02, z0 + 2.3), 0.016, 0.012, 10)
        H.sphere(TRS((s * 0.37, by - 0.0, z0 + 2.2), scale=(0.05, 0.065, 0.075)), 16, 10)
    # 육계
    uc = Vector((0, by + 0.02, z0 + 2.97))
    ur = Vector((0.25, 0.25, 0.2))
    H.sphere(TRS(uc, scale=ur), 32, 16)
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
            H.sphere(TRS(p, scale=(0.025,) * 3), 8, 6)
    curls(hc, hr, 0.15, 700)
    curls(uc, ur, -0.2, 260)
    # 머리는 왼쪽으로 4.2° 돌아가 있다 [실측]
    bmesh.ops.rotate(H.bm, verts=H.bm.verts, cent=hc, matrix=Matrix.Rotation(HEAD_TWIST, 3, 'Z'))
    ped_obj = ped.finish(smooth=False)
    body = B.finish()
    head = H.finish()
    mod = head.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels, mod.render_levels = 0, 1

    # 실측 크기로 맞춤: 대좌 높이 1.34 m, 좌상 높이 3.5 m (모델링 기준 1.6 m / 3.17 m)
    k = BUDDHA_H / (2.97 + 0.2)
    ped_obj.matrix_world = Matrix.Diagonal((1, 1, PED_H / z0, 1))
    Mb = (Matrix.Translation((0, by, PED_H)) @ Matrix.Diagonal((k, k, k, 1))
          @ Matrix.Translation((0, -by, -z0)))
    body.matrix_world = Mb
    head.matrix_world = Mb

    # 광배 중심 높이: 전실 입구(눈높이 1.6 m)에서 백호와 광배 중심이 겹치도록
    global HALO_Z, HEAD_C
    rot = Matrix.Translation(hc) @ Matrix.Rotation(HEAD_TWIST, 4, 'Z') @ Matrix.Translation(-hc)
    urna = Mb @ rot @ (hc + Vector((0, -hr.y * 0.935 - 0.012, 0.16)))
    eye = Vector((0, ANT_Y1, 1.6))
    t = (R - eye.y) / (urna.y - eye.y)
    HALO_Z = eye.z + (urna.z - eye.z) * t
    HEAD_C = Mb @ hc
    print(f"[석굴암] 백호 높이 {urna.z:.2f} m → 광배 중심 {HALO_Z:.2f} m")


# ---------------------------------------------------------------------------
# 비도와 전실
# ---------------------------------------------------------------------------
def build_corridor_antechamber(M):
    col = get_collection("비도_전실")
    W = Builder("비도_전실_벽", M["granite"], col)
    RL = Builder("비도_전실_부조", M["relief"], col)
    wood = Builder("전실_목조", M["wood"], col)
    fl = Builder("비도_전실_바닥", M["floor"], col)

    def straight_wall(F, length, kind, n_fig, fig_h):
        """안상석 + 불상판석 + 이맛돌로 이루어진 직선 벽 (F: 벽 중앙의 국소좌표)."""
        W.box(F @ TRS((0, -1.5 * TR / 2 + TR / 4, BASE_H / 2), scale=(length, 1.5 * TR, BASE_H)))
        W.box(F @ TRS((0, -PANEL_T / 2, BASE_H + PANEL_H / 2), scale=(length, PANEL_T, PANEL_H)))
        W.box(F @ TRS((0, -LINTEL_H / 2 + 0.03, PANEL_TOP + LINTEL_H / 2),
                      scale=(length, LINTEL_H, LINTEL_H)))
        pw = length / n_fig
        for k in range(n_fig):
            x = -length / 2 + (k + 0.5) * pw
            Fk = F @ Matrix.Translation((x, 0, 0))
            relief_figure(RL, Fk, kind, z0=BASE_H + 0.06, h=fig_h)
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
    # 주실 입구 팔각 돌기둥 2개 + 첨차석(높이 1¾ TR)
    for s_ in (-1, 1):
        x = s_ * (COR_HALF - 0.18)
        y = COR_Y0 + 0.02
        W.cyl(TRS((x, y, BASE_H / 2), (0, 0, math.pi / 8)), 0.3, 0.3, BASE_H, 8)
        W.cyl(TRS((x, y, (BASE_H + PANEL_TOP) / 2), (0, 0, math.pi / 8)), 0.19, 0.19, PANEL_H, 8)
        W.cyl(TRS((x, y, PANEL_TOP - 0.1), (0, 0, math.pi / 8)), 0.28, 0.22, 0.2, 8)
        W.box(TRS((x * 0.92, y, LINTEL_TOP - 1.75 * TR / 2), scale=(0.8, 0.5, 1.75 * TR)))

    # 전실: 팔부신중 좌우 4구씩
    ay = (COR_Y1 + ANT_Y1) / 2
    for s_ in (-1, 1):
        F = frame((s_ * ANT_HALF, ay, 0), (-s_, 0, 0))
        straight_wall(F, ANT_LEN, "guardian", 4, 2.1)
        W.box(TRS((s_ * (ANT_HALF + 0.6), ay, (LINTEL_TOP + ANT_H) / 2), scale=(0.8, ANT_LEN, ANT_H - LINTEL_TOP)))
        # 비도 입구 좌우의 금강역사 벽 (전실 쪽을 향함)
        wl = ANT_HALF - COR_HALF
        F = frame((s_ * (COR_HALF + wl / 2), COR_Y1, 0), (0, -1, 0))
        straight_wall(F, wl, "vajra", 1, 2.45)
    W.box(TRS((0, COR_Y1 + 0.35, (LINTEL_TOP + ANT_H) / 2), scale=(2 * ANT_HALF, 0.7, ANT_H - LINTEL_TOP)))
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
        "buddha":  stone_material("본존_화강암", (0.68, 0.65, 0.60), (0.80, 0.77, 0.72), 3.0, 0.08, 0.6),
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
