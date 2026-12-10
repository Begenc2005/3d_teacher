"""Microsoft Rocketbox (MIT) Bip01 animasyonlarını öğretmen iskeletine (mixamorig, MPFB) aktarır.

blender -b <öğretmen>.blend -P retarget.py -- <kaynak.fbx> <çıktı.npz>

Yöntem (dünya uzayında, kemik başına):
  Kalibrasyon: her eşlenmiş kemik çifti için kaynak dinlenme yönü (birincil: kemikten çocuğuna; ikincil:
  gövdede sol->sağ, elde işaret->serçe parmak kökü) hedef dinlenme yönüne döndürülür (C). Ofset
  O = (C · Rs_dinlenme)^-1 · Rt_dinlenme. Her karede Rt = Rs(t) · O; yerel (basis) döndürme hiyerarşiden
  hesaplanır. Böylece kaynağın kollar-aşağı dinlenme pozu ile hedefin A-pozu arasındaki fark kalibrasyonda
  kalır, hareket aynen geçer.
  Pelvis (Hips) sabit tutulur (kılavuz: öğretmen yürümez); bacaklar, gözler, çene, başörtüsü kemikleri dinlenmede.

Çıktı .npz: bones (ad dizisi), quats [kare, kemik, 4] (w, x, y, z; pose_bone.rotation_quaternion), fps.
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

P = "mixamorig:"

# hedef -> (kaynak kemik, birincil yön kaynak hedef noktası, hedef noktası)
# nokta: ("bone", ad) = kemik başı, ("tail", ad) = hedef kemiğin ucu
B = "Bip01 "
MAP = {
    "Spine": (B + "Spine", B + "Spine1", P + "Spine1"),
    "Spine1": (B + "Spine1", B + "Spine2", P + "Spine2"),
    "Spine2": (B + "Spine2", B + "Neck", P + "Neck"),
    "Neck": (B + "Neck", B + "Head", P + "Head"),
    "Head": (B + "Head", B + "HeadNub", None),
}
for side, s in (("Left", "L"), ("Right", "R")):
    MAP[side + "Shoulder"] = (B + s + " Clavicle", B + s + " UpperArm", P + side + "Arm")
    MAP[side + "Arm"] = (B + s + " UpperArm", B + s + " Forearm", P + side + "ForeArm")
    MAP[side + "ForeArm"] = (B + s + " Forearm", B + s + " Hand", P + side + "Hand")
    MAP[side + "Hand"] = (B + s + " Hand", B + s + " Finger2", P + side + "HandMiddle1")
    for fi, fname in enumerate(["Thumb", "Index", "Middle", "Ring", "Pinky"]):
        for k in range(3):
            src = B + s + " Finger%d%s" % (fi, "" if k == 0 else str(k))
            nxt = B + s + " Finger%d%s" % (fi, str(k + 1) if k < 2 else "Nub")
            tgt_next = P + side + "Hand%s%d" % (fname, k + 2) if k < 2 else None
            MAP[side + "Hand%s%d" % (fname, k + 1)] = (src, nxt, tgt_next)

def retarget(SRC, T=None):
    """Kaynak FBX -> (hedef kemik sırası, quats[kare, kemik, 4]). İçe aktarılan kaynak sahneden silinir."""
    T = T or bpy.data.objects["Armature"]

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=SRC, automatic_bone_orientation=False)
    S = [o for o in set(bpy.data.objects) - before if o.type == 'ARMATURE'][0]
    act = [a for a in bpy.data.actions if a.name.startswith("Bip01|")][0]
    S.animation_data.action = act
    f0, f1 = int(act.frame_range[0]), int(act.frame_range[1])
    scene = bpy.context.scene
    scene.render.fps = 30


    def rot(m):
        return m.to_3x3().normalized()


    def src_rest_world(name):
        return S.matrix_world @ S.data.bones[name].matrix_local


    def tgt_rest_world(name):
        return T.matrix_world @ T.data.bones[name].matrix_local


    def frame_from(primary, secondary):
        """Birincil Y, ikincil X'e yakın ortonormal çerçeve (3x3, sütunlar X Y Z)."""
        y = primary.normalized()
        x = (secondary - y * secondary.dot(y)).normalized()
        z = x.cross(y)
        return Matrix((x, y, z)).transposed()


    def src_point(name):
        return (S.matrix_world @ S.data.bones[name].head_local)


    def tgt_head(name):
        return T.matrix_world @ T.data.bones[name].head_local


    def tgt_tail(name):
        return T.matrix_world @ T.data.bones[name].tail_local


    def secondary(kind, side, src):
        """İkincil eksen: gövde/baş sağdan sola (+X dünya), kol ileri, el/parmak işaret->serçe parmak kökü."""
        if kind == "hand":
            s = "L" if side == "Left" else "R"
            if src:
                return src_point(B + s + " Finger1") - src_point(B + s + " Finger4")
            return tgt_head(P + side + "HandIndex1") - tgt_head(P + side + "HandPinky1")
        if kind == "arm":   # kol/köprücük yanlara uzanır: ikincil eksen ileri (yüzün baktığı yön)
            return (S.matrix_world.to_3x3() @ Vector((1, 0, 0))) if src else Vector((0, -1, 0))
        if src:
            return (S.matrix_world.to_3x3() @ Vector((0, 1, 0)))   # Bip01: sol +Y (yerel)
        return Vector((1, 0, 0))


    CAL = {}
    for tname, (sname, snext, tnext) in MAP.items():
        side = "Left" if tname.startswith("Left") else "Right" if tname.startswith("Right") else ""
        kind = "hand" if ("Hand" in tname) else "arm" if side else "body"
        sp = src_point(snext) - src_point(sname)
        tp = (tgt_head(tnext) if tnext else tgt_tail(P + tname)) - tgt_head(P + tname)
        Fs = frame_from(sp, secondary(kind, side, True))
        Ft = frame_from(tp, secondary(kind, side, False))
        C = Ft @ Fs.transposed()
        Rs_rest = rot(src_rest_world(sname))
        Rt_rest = rot(tgt_rest_world(P + tname))
        CAL[tname] = (sname, (C @ Rs_rest).inverted() @ Rt_rest)

    # hedef kemikler hiyerarşi sırasıyla
    order = []


    def walk(b):
        if b.name.endswith("Twist"):       # kol yardımcı kemikleri (arm_helpers.py) kliplerde yok
            return
        order.append(b.name)
        for c in b.children:
            walk(c)


    for b in T.data.bones:
        if b.parent is None:
            walk(b)

    Tw = rot(T.matrix_world)
    quats = np.zeros((f1 - f0 + 1, len(order), 4), np.float32)
    for fi, f in enumerate(range(f0, f1 + 1)):
        scene.frame_set(f)
        pose_world = {}   # hedef kemik -> dünya döndürmesi
        for bi, name in enumerate(order):
            bone = T.data.bones[name]
            short = name[len(P):] if name.startswith(P) else name
            rest_w = rot(tgt_rest_world(name))
            parent = bone.parent
            prest_w = rot(tgt_rest_world(parent.name)) if parent else Tw
            ppose_w = pose_world.get(parent.name, prest_w) if parent else Tw
            if short in CAL:
                sname, O = CAL[short]
                Rs = rot(S.matrix_world @ S.pose.bones[sname].matrix)
                want = Rs @ O
            else:
                # eşlenmemiş: ebeveyne göre dinlenmede kalır
                want = ppose_w @ prest_w.inverted() @ rest_w
            # pose_w = ppose_w · (prest_w^-1 · rest_w) · basis
            local_rest = prest_w.inverted() @ rest_w
            basis = local_rest.inverted() @ ppose_w.inverted() @ want
            q = basis.to_quaternion().normalized()
            if fi > 0 and np.dot(quats[fi - 1, bi], q[:]) < 0:
                q.negate()
            quats[fi, bi] = q[:]
            pose_world[name] = ppose_w @ local_rest @ q.to_matrix()

    for o in list(set(bpy.data.objects) - before):
        bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a.name.startswith(("Bip01", "MotionExtractionHelper")):
            bpy.data.actions.remove(a)
    return order, quats


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    SRC, OUT = argv[0], argv[1]
    order, quats = retarget(SRC)
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    np.savez_compressed(OUT, bones=np.array(order), quats=quats, fps=np.array(30))
    print("RETARGET", os.path.basename(SRC), "kare", quats.shape[0], "->", OUT)

