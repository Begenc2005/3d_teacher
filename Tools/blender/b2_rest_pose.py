"""Aşama B2 — doğal dinlenme pozuna yeniden bağlama (Faz 4).

blender -b b_<who>.blend -P b2_rest_pose.py -- <male|female> <out.blend>

MakeHuman karakteri A-pozunda (kollar gövdeden ~41°, ön kollar öne ~50° bükük) bağlanmıştı. Öğretmen zamanının
neredeyse tamamını kollar aşağıda geçirir; doğrusal deri (LBS) A-pozundan kolları 35–40° indirince omuz ve
üst kol balon gibi şişiyor, ceketin omuz çizgisi kalkık ve boyun kısa görünüyordu. Bu aşama:

  1. Kol zincirini dinlenme duruşuna getirir: üst kol dikeyden ~8° açık ve hafif önde, dirsek ~15° bükük,
     el ön kolun devamında; köprücük ~3° aşağı ve geride (omuzlar düşük, göğüs açık).
  2. Ağları bu pozda değerlendirir; omuz/koltuk altı/üst kol bölgesinde Corrective Smooth (dinlenme şekline göre
     uzunluk ağırlıklı yumuşatma) LBS hacim kaybını ve şişmesini giderir.
  3. Değerlendirilen şekli yeni dinlenme şekli, pozu yeni iskelet dinlenmesi yapar (yeniden bağlama).
     Baş ağının yüz şekilleri aynı farkla taşınır (şekiller kollardan bağımsızdır).
  4. Eski A-pozu iskeletini Armature verisinde saklar ("apose_rest"): jest klipleri ve Unity Humanoid
     referansı (.meta'daki humanDescription.skeleton) A-pozunda kalır; böylece kas uzayı değişmez, klipler
     iki öğretmende de aynı çalışır. Bkz. Tools/blender/anim/apose.py.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, OUT = argv[0], argv[1]
P = S.BONE_PREFIX
RIG = bpy.data.objects["Armature"]
REST = S.REST_POSE


def set_active(o):
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    for x in bpy.context.view_layer.objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


# ------------------------------------------------------------------ 0. A-pozunu sakla (edit-bone değerleri)
set_active(RIG)
bpy.ops.object.mode_set(mode='EDIT')
apose = {b.name: [list(b.head), list(b.tail), b.roll] for b in RIG.data.edit_bones}
bpy.ops.object.mode_set(mode='OBJECT')
RIG.data["apose_rest"] = json.dumps(apose)

# ------------------------------------------------------------------ 0b. Faz 6: omuz başı kol yardımcısıyla iner
# Kol A-pozundan ~33° indirilirken omuz başı köşeleri Shoulder/Spine2 ile Arm arasında doğrusal karışır (LBS): omuz
# kubbe gibi kabarıyor, üst kol omuz ucundan dışa taşıyordu. Burada c3'teki kol yardımcısı (arm_helpers: Arm
# dönüşünün yarısını alan ArmTwist, omuz başı ağırlıkları ona) geçici olarak kurulur; omuz başı iki kemik arasında
# kiriş yerine yarım açılı yayla iner. Değerlendirmeden sonra kemikler ve ağırlıklar eski haline döner (C3 aynı
# yardımcıları dinlenme pozunda yeniden kurar). Gövde şekline dokunulmaz.
HELPER = S.REST_ARM_HELPER.get(WHO)
saved_w = {}
if HELPER:
    import arm_helpers as H  # noqa: E402
    H.add_bones(RIG)
    for obj in [o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups and
                any(m.type == 'ARMATURE' for m in o.modifiers)]:
        saved_w[obj.name] = {v.index: [(g.group, g.weight) for g in v.groups] for v in obj.data.vertices}
        n = H.reweight(RIG, obj, lower=False, pad=HELPER["pad"])
        print("B2 KOL YARDIMCI %s: %d köşe" % (obj.name, n))

# ------------------------------------------------------------------ 1. kol zinciri pozu (dünya yönleriyle)
# Blender: karakter -Y'ye bakar, +X karakterin solu, Z yukarı.
bpy.ops.object.mode_set(mode='POSE')
for pb in RIG.pose.bones:
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()


def bone_dir(name):
    pb = RIG.pose.bones[name]
    return (pb.tail - pb.head).normalized()


def aim(name, want, axis_lock=None):
    """Kemiğin (armatür uzayında) Y eksenini en küçük döndürmeyle 'want' yönüne çevirir."""
    pb = RIG.pose.bones[name]
    cur = bone_dir(name)
    R = cur.rotation_difference(want.normalized()).to_matrix().to_4x4()
    m = pb.matrix.copy()
    t = m.translation.copy()
    m.translation = (0, 0, 0)
    m = R @ m
    m.translation = t
    pb.matrix = m
    bpy.context.view_layer.update()


def rotate_world(name, axis, deg):
    pb = RIG.pose.bones[name]
    m = pb.matrix.copy()
    t = m.translation.copy()
    m.translation = (0, 0, 0)
    m = Matrix.Rotation(math.radians(deg), 4, axis) @ m
    m.translation = t
    pb.matrix = m
    bpy.context.view_layer.update()


def sph(abduct, fwd):
    """Aşağı yönden: yana (dışa) 'abduct' ve öne 'fwd' derece. Sol taraf için +X dışarıdır."""
    a, f = math.radians(abduct), math.radians(fwd)
    return Vector((math.sin(a), -math.sin(f), -math.cos(a) * math.cos(f))).normalized()


for side, sx in (("Left", 1.0), ("Right", -1.0)):
    sh = P + side + "Shoulder"
    # köprücük: dış ucu aşağı (Y ekseni etrafında) ve geri (Z ekseni etrafında)
    rotate_world(sh, 'Y', sx * REST["clavicle_down"])
    rotate_world(sh, 'Z', -sx * REST["clavicle_back"])
    up = sph(REST["arm_abduct"], REST["arm_forward"])
    aim(P + side + "Arm", Vector((sx * up.x, up.y, up.z)))
    # ön kol: üst kolun devamı, dirsekten öne bükük; hafif içe
    fa = sph(REST["arm_abduct"] - REST["forearm_inward"], REST["arm_forward"] + REST["elbow_bend"])
    aim(P + side + "ForeArm", Vector((sx * fa.x, fa.y, fa.z)))
    # el: ön kolun devamı (avuç uyluğa bakar); bilek hafif içe
    hd = sph(REST["arm_abduct"] - REST["forearm_inward"] - REST["wrist_inward"],
             REST["arm_forward"] + REST["elbow_bend"] - REST["wrist_back"])
    aim(P + side + "Hand", Vector((sx * hd.x, hd.y, hd.z)))
    # avuç uyluğa bakar (başparmak önde): el kendi ekseni etrafında döner; bükümün yarısı ön kola
    # (bilekte şeker kâğıdı bükülmesi olmasın)
    pbs = RIG.pose.bones
    fwd = (pbs[P + side + "HandMiddle1"].head - pbs[P + side + "Hand"].head).normalized()
    across = (pbs[P + side + "HandIndex1"].head - pbs[P + side + "HandPinky1"].head).normalized()
    palm = across.cross(fwd) if side == "Right" else fwd.cross(across)
    want = Vector((-sx * REST["palm_in"], REST["palm_back"], 0.0))
    want = (want - fwd * want.dot(fwd)).normalized()
    cur = (palm - fwd * palm.dot(fwd)).normalized()
    ang = math.atan2(fwd.dot(cur.cross(want)), cur.dot(want))
    for name, share in ((P + side + "ForeArm", 0.5), (P + side + "Hand", 0.5)):
        ax = bone_dir(P + side + "ForeArm") if name.endswith("ForeArm") else fwd
        pb = pbs[name]
        m = pb.matrix.copy()
        t = m.translation.copy()
        m.translation = (0, 0, 0)
        m = Matrix.Rotation(ang * share, 4, ax) @ m
        m.translation = t
        pb.matrix = m
        bpy.context.view_layer.update()
        if name.endswith("ForeArm"):   # ön kol dönünce el de döndü: kalan açı yeniden hesaplanır
            fwd = (pbs[P + side + "HandMiddle1"].head - pbs[P + side + "Hand"].head).normalized()
    print("REST %s avuç dönüşü %.1f°" % (side, math.degrees(ang)))
    print("REST %s kol yönü %s ön kol %s el %s" % (side, tuple(round(v, 3) for v in bone_dir(P + side + "Arm")),
                                                 tuple(round(v, 3) for v in bone_dir(P + side + "ForeArm")),
                                                 tuple(round(v, 3) for v in bone_dir(P + side + "Hand"))))
bpy.ops.object.mode_set(mode='OBJECT')

# ------------------------------------------------------------------ 2. ağları pozda değerlendir (+ düzeltici yumuşatma)
ARM_BONES = {P + s + b for s in ("Left", "Right") for b in ("Shoulder", "Arm", "ArmTwist")}
ELBOW_BONES = {P + s + b for s in ("Left", "Right") for b in ("ForeArm", "Hand")}


def smooth_group(obj):
    """Düzeltici yumuşatma ağırlığı: omuz/üst kol ağırlığı (gövde ile kol arasındaki geçiş bandında en güçlü)."""
    gname = {g.index: g.name for g in obj.vertex_groups}
    vg = obj.vertex_groups.new(name="_cs")
    for v in obj.data.vertices:
        arm = sum(g.weight for g in v.groups if gname.get(g.group) in ARM_BONES)
        elbow = sum(g.weight for g in v.groups if gname.get(g.group) in ELBOW_BONES)
        w = min(1.0, arm) + 0.8 * min(1.0, elbow)
        if w > 1e-3:
            vg.add([v.index], min(1.0, w), 'REPLACE')
    return vg


def eval_coords(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    ev.to_mesh_clear()
    return co.reshape(-1, 3)


def coords(obj, key=None):
    co = np.empty(len(obj.data.vertices) * 3)
    if key is None:
        obj.data.vertices.foreach_get("co", co)
    else:
        obj.data.shape_keys.key_blocks[key].data.foreach_get("co", co)
    return co.reshape(-1, 3)


meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
new_co = {}
for obj in meshes:
    keys = obj.data.shape_keys
    saved = {}
    if keys:
        for kb in keys.key_blocks:
            saved[kb.name] = kb.value
            kb.value = 0.0
    cs = None
    vg = None
    if obj.name in ("Body", "Outfit"):
        vg = smooth_group(obj)
        cs = obj.modifiers.new("_cs", 'CORRECTIVE_SMOOTH')
        cs.rest_source = 'ORCO'
        cs.smooth_type = 'LENGTH_WEIGHTED'
        cs.iterations = REST["smooth_iterations"]
        cs.factor = REST["smooth_factor"]
        cs.scale = 1.0
        cs.use_pin_boundary = True
        cs.vertex_group = vg.name
    new_co[obj.name] = eval_coords(obj)
    if cs:
        obj.modifiers.remove(cs)
        obj.vertex_groups.remove(vg)
    if keys:
        for kb in keys.key_blocks:
            kb.value = saved[kb.name]
    moved = np.linalg.norm(new_co[obj.name] - coords(obj), axis=1)
    print("B2 %-10s köşe %5d  taşınan %5d  en çok %.3f m" % (obj.name, len(moved), int((moved > 1e-5).sum()),
                                                            moved.max()))

# ------------------------------------------------------------------ 3. pozu dinlenme yap, şekli yaz
set_active(RIG)
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.pose.armature_apply(selected=False)
bpy.ops.object.mode_set(mode='OBJECT')
if HELPER:
    # geçici yardımcıları kaldır: ağırlıklar (kemik başına) ve A-poz kaydı eski haline
    for name, per_v in saved_w.items():
        obj = bpy.data.objects[name]
        for n in H.helper_names():
            if n in obj.vertex_groups:
                obj.vertex_groups.remove(obj.vertex_groups[n])
        for g in obj.vertex_groups:
            g.remove(list(per_v.keys()))
        for vi, gw in per_v.items():
            for gidx, w in gw:
                obj.vertex_groups[gidx].add([vi], w, 'REPLACE')
    set_active(RIG)
    bpy.ops.object.mode_set(mode='EDIT')
    for n in H.helper_names():
        RIG.data.edit_bones.remove(RIG.data.edit_bones[n])
    bpy.ops.object.mode_set(mode='OBJECT')
    RIG.data["apose_rest"] = json.dumps(apose)
for obj in meshes:
    co = new_co[obj.name]
    keys = obj.data.shape_keys
    if keys:
        basis = coords(obj, keys.key_blocks[0].name)
        delta = co - basis
        for kb in keys.key_blocks:
            kb.data.foreach_set("co", (coords(obj, kb.name) + delta).ravel())
    obj.data.vertices.foreach_set("co", co.ravel())
    obj.data.update()

if WHO == "female" and "Outfit" in bpy.data.objects and S.FEMALE_LOOK != "ref":   # Faz 6: kapalı
    # Faz 5b: omuz hattı dinlenme pozunda (trapez hattı + akromiyon köşesi + düşen kol; bkz. shoulder.py)
    import shoulder  # noqa: E402
    shoulder.square_shoulders(bpy.data.objects["Outfit"], RIG)

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("KAYDEDILDI", OUT)
