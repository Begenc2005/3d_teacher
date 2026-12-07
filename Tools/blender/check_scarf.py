"""Başörtüsü çakışma kontrolü (sayısal): her pozda (teacher_spec.SCARF_POSES) LOD0 başörtüsünün
deriden/kıyafetten içeri giren köşelerini ve kumaşın dışına çıkan deri/kıyafet köşelerini sayar.

blender -b Art/Variants/C/<yüz>/TeacherFemale/TeacherFemale.blend -P check_scarf.py -- [--strict]

Ölçüt: kumaş köşesi, en yakın deri/kıyafet yüzeyinin 1 mm'den fazla içindeyse ve baş ekseninden dışa doğru
3 cm içinde aynı nesnenin dışa bakan yüzeyi varsa "giriyor";
deri/kıyafet köşesinden kendi normalinin tersine 2 cm içinde kumaş varsa ve baş ekseninden köşeye giden ışın
kumaşı kesiyorsa (köşe kumaşın dışında) "çıkıyor".
--strict: herhangi bir pozda sayı > 0 ise çıkış kodu 1.
"""
import math
import os
import sys

import bmesh
import bpy
import mathutils
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

STRICT = "--strict" in sys.argv
RIG = bpy.data.objects["Armature"]
TOL = 0.001


def lod0(name):
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.name.startswith(name) and not o.name.endswith("LOD1"):
            return o
    return None


def reset_pose():
    for pb in RIG.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)


def rotate_world(bone, axis, deg):
    pb = RIG.pose.bones[bone]
    rest = RIG.data.bones[bone].matrix_local.to_3x3()
    rw = mathutils.Matrix.Rotation(math.radians(deg), 3, axis)
    local = rest.inverted() @ rw @ rest
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (local @ pb.rotation_euler.to_matrix()).to_euler('XYZ')


def evaluated(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    m = e.to_mesh()
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.transform(o.matrix_world)
    bm.normal_update()
    e.to_mesh_clear()
    return bm


def check(scarf, others, head_bone):
    sb = evaluated(scarf)
    st = BVHTree.FromBMesh(sb)
    scarf_pts = [v.co.copy() for v in sb.verts]
    sb.free()
    hb = RIG.pose.bones[head_bone]
    C = RIG.matrix_world @ hb.head
    up = (RIG.matrix_world.to_3x3() @ (hb.tail - hb.head)).normalized()
    inside, outside = 0, 0
    worst = 0.0
    for o in others:
        ob = evaluated(o)
        ot = BVHTree.FromBMesh(ob)
        for p in scarf_pts:
            loc, nor, idx, dist = ot.find_nearest(p, 0.02)
            if loc is None:
                continue
            # kulak gibi ince kabuklarda en yakın yüz arka yüz olabilir (normali başa bakar): sayılmaz
            t = (p - C).dot(up)
            radial = p - (C + up * t)
            if radial.length > 1e-6 and nor.dot(radial.normalized()) < 0.2:
                continue
            h = (p - loc).dot(nor)
            # radyal doğrulama: köşenin gerçekten bir yüzeyin altında olması için baş ekseninden dışa doğru
            # 3 cm içinde aynı nesnenin dışa bakan bir yüzeyi olmalı (kumaş altında silinmiş derinin kenarındaki
            # arka yüzler, ör. kulak kalıntısı, yoksa yanlış alarm verir; yalnızca baş için)
            # açık yüzeyler (saç kartları, silinmiş deri kenarı): en yakın nokta yüzün kenarındaysa (uzaklık
            # normal yöndeki derinlikten çok büyük) köşe o yüzün altında değildir
            if h < -TOL and dist > 1.5 * abs(h) + 0.001:
                continue
            if h < -TOL and radial.length > 1e-6 and o.name.startswith("Head"):
                l2, n2, i2, d2 = ot.ray_cast(p, radial.normalized(), 0.03)
                if l2 is None or n2.dot(radial.normalized()) <= 0.0:
                    continue
            if h < -TOL:
                inside += 1
                worst = max(worst, -h)
                if os.environ.get("SCARF_DEBUG") and inside <= 12:
                    print("   içeride:", o.name, tuple(round(x, 3) for x in p), round(h * 1000, 1))
        # kumaşı delip dışarı çıkan deri/kıyafet köşesi: köşeden kendi normalinin tersine (yüzeyin içine doğru)
        # 2 cm içinde kumaş varsa köşe kumaşın dışındadır. Kumaş kenarının ötesinde kalan omuz/boyun (kumaşın
        # altında değil yanında) böylece sayılmaz.
        for v in ob.verts:
            q = v.co
            if st.find_nearest(q, 0.015)[0] is None:
                continue
            n = v.normal
            if n.length < 1e-6:
                continue
            loc, nor, idx, dist = st.ray_cast(q - n * 1e-4, -n, 0.02)
            if loc is None:
                continue
            # ikinci koşul: baş ekseninden köşeye giden ışın köşeye varmadan kumaşı kesiyor (kulak kepçesinin
            # başa bakan arka yüzü gibi ince kabuklar ilk koşulu yanlışlıkla sağlar)
            a = C + up * (q - C).dot(up)
            dq = q - a
            if dq.length > 1e-6:
                loc, nor, idx, dist = st.ray_cast(a, dq.normalized(), dq.length - 1e-4)
            if loc is not None:
                outside += 1
                if os.environ.get("SCARF_DEBUG") and outside <= 12:
                    print("   dışarıda:", o.name, tuple(round(x, 3) for x in q))
        ob.free()
    return inside, outside, worst


scarf = lod0("Headscarf")
if scarf is None:
    print("başörtüsü yok")
    sys.exit(0)
others = [o for o in (lod0("Head"), lod0("Body"), lod0("Outfit"), lod0("Hair")) if o is not None]
bad = 0
for name, rots, _, _ in [("rest", [], 0, 0)] + S.SCARF_POSES:
    reset_pose()
    for b, ax, d in rots:
        rotate_world(b, ax, d)
    bpy.context.view_layer.update()
    i, o, w = check(scarf, others, S.BONE_PREFIX + "Head")
    bad += i + o
    print("BAŞÖRTÜSÜ %-15s içeri giren kumaş köşesi %4d (en derin %.1f mm)  dışarı çıkan deri/kıyafet köşesi %4d"
          % (name, i, w * 1000, o))
reset_pose()
if STRICT and bad:
    sys.exit(1)
