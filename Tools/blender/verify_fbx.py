"""Dışa aktarılan FBX'leri boş bir sahneye geri yükleyip kılavuzla karşılaştırır (Unity testinin Blender eşi).

blender -b --factory-startup -P verify_fbx.py                       # Assets/Characters (ya da TEACHER_STYLE varyantı)
blender -b --factory-startup -P verify_fbx.py -- male_2 female_1    # C yüz varyasyonları (TEACHER_STYLE=mid)

Ayrıca göz kırpma şekillerinin aynalı olduğunu denetler: eyeBlinkRight, eyeBlinkLeft'in X'te aynası
olmalı (iki göz aynı anda ve aynı miktarda kapanır).
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

import numpy as np  # noqa: E402
from mathutils.kdtree import KDTree  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FACE_OF = {}
for fid in ARGS:
    FACE_OF[S.load_face(fid)["character"]] = fid


def model_dir(who):
    if who in FACE_OF:
        return os.path.join(S.repo_root(), "Art", "Variants", S.STYLES[S.STYLE]["code"], FACE_OF[who],
                            S.CHARACTERS[who]["unity_name"])
    if not os.environ.get("TEACHER_STYLE"):          # varsayılan: Unity'nin gördüğü set
        return os.path.join(S.repo_root(), "Assets", "Characters", S.CHARACTERS[who]["unity_name"])
    return S.model_dir(who)


def blink_mirror_error(head):
    """eyeBlinkRight ile aynalanmış eyeBlinkLeft arasındaki en büyük fark (m) ve iki şeklin toplam hareketi."""
    kb = head.data.shape_keys.key_blocks
    base = np.array([v.co for v in kb[0].data])
    dl = np.array([v.co for v in kb["eyeBlinkLeft"].data]) - base
    dr = np.array([v.co for v in kb["eyeBlinkRight"].data]) - base
    kd = KDTree(len(base))
    for i, c in enumerate(base):
        kd.insert(c, i)
    kd.balance()
    err = 0.0
    for i in np.nonzero(np.linalg.norm(dl, axis=1) > 1e-5)[0]:
        m = base[i] * np.array([-1, 1, 1])
        _, j, d = kd.find(m)
        if d > 5e-5:       # yalnızca tam ayna eşleri (LOD1 seyreltmesi topolojiyi bozabilir)
            continue
        err = max(err, float(np.linalg.norm(dr[j] - dl[i] * np.array([-1, 1, 1]))))
    nl, nr = np.linalg.norm(dl, axis=1), np.linalg.norm(dr, axis=1)
    return err, float(nl.sum()), float(nr.sum()), float(nl.max()), float(nr.max())


errors = []
bone_sets = {}
for who, cfg in S.CHARACTERS.items():
    if FACE_OF and who not in FACE_OF:
        continue
    for lod, spec in S.LODS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.join(model_dir(who), "%s_%s.fbx" % (cfg["unity_name"], lod))
        bpy.ops.import_scene.fbx(filepath=path)
        meshes = [o for o in bpy.data.objects if o.type == 'MESH']
        arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
        tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
        mats = {m.name for o in meshes for m in o.data.materials if m}
        shaped = {o.name: [k.name for k in o.data.shape_keys.key_blocks[1:]] for o in meshes if o.data.shape_keys}
        bones = [b.name for b in arms[0].data.bones] if arms else []
        bone_sets.setdefault(lod, {})[who] = set(bones)
        maxinf = max(max((sum(1 for g in v.groups if g.weight > 0) for v in o.data.vertices), default=0) for o in meshes)
        tag = "%s %s" % (cfg["unity_name"], lod)
        print("%s: nesneler=%s üçgen=%d materyal=%d kemik=%d maks.etki=%d" % (
            tag, sorted(o.name for o in meshes), tris, len(mats), len(bones), maxinf))
        if tris > spec["tris"]:
            errors.append(tag + ": üçgen %d > %d" % (tris, spec["tris"]))
        if len(mats) > spec["materials"]:
            errors.append(tag + ": materyal %d > %d" % (len(mats), spec["materials"]))
        if len(bones) > S.MAX_BONES:
            errors.append(tag + ": kemik %d" % len(bones))
        if maxinf > S.MAX_WEIGHTS:
            errors.append(tag + ": köşe başına %d ağırlık" % maxinf)
        if list(shaped) != ["Head"]:
            errors.append(tag + ": şekilli mesh'ler %s (yalnızca Head olmalı)" % list(shaped))
        elif sorted(shaped["Head"]) != sorted(S.FACE_SHAPES):
            errors.append(tag + ": şekil adları farklı: eksik %s fazla %s" % (
                sorted(set(S.FACE_SHAPES) - set(shaped["Head"])), sorted(set(shaped["Head"]) - set(S.FACE_SHAPES))))
        if "Head" in shaped and "eyeBlinkLeft" in shaped["Head"]:
            head = bpy.data.objects["Head"]
            # FBX içe aktarma ölçeği/dönüşü: köşe koordinatları nesne uzayında; X aynası nesne uzayında da geçerli
            e, sl, sr, ml, mr = blink_mirror_error(head)
            print("%s: göz kırpma aynası en büyük fark %.3f mm, toplam hareket sol %.4f sağ %.4f, en büyük %.2f/%.2f mm"
                  % (tag, e * 1000, sl, sr, ml * 1000, mr * 1000))
            if e > 0.0005 or abs(sl - sr) > 0.02 * max(sl, sr) or abs(ml - mr) > 0.02 * max(ml, mr):
                errors.append(tag + ": eyeBlinkLeft/Right aynalı değil (%.2f mm)" % (e * 1000))
        for b in ("mixamorig:LeftEye", "mixamorig:RightEye", "mixamorig:Hips", "mixamorig:Head"):
            if b not in bones:
                errors.append(tag + ": kemik yok " + b)
for lod, d in bone_sets.items():
    if len(d) < 2:
        continue
    a, b = list(d.values())
    if a != b:
        errors.append(lod + ": iki öğretmenin iskeleti farklı: %s" % sorted(a ^ b))
print("SONUÇ:", "TAMAM" if not errors else "HATALAR:\n  " + "\n  ".join(errors))
sys.exit(1 if errors else 0)
