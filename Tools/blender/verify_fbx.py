"""Dışa aktarılan FBX'leri boş bir sahneye geri yükleyip kılavuzla karşılaştırır (Unity testinin Blender eşi).

blender -b --factory-startup -P verify_fbx.py
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

errors = []
bone_sets = {}
for who, cfg in S.CHARACTERS.items():
    for lod, spec in S.LODS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        path = os.path.join(S.model_dir(who), "%s_%s.fbx" % (cfg["unity_name"], lod))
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
        for b in ("mixamorig:LeftEye", "mixamorig:RightEye", "mixamorig:Hips", "mixamorig:Head"):
            if b not in bones:
                errors.append(tag + ": kemik yok " + b)
for lod, d in bone_sets.items():
    a, b = list(d.values())
    if a != b:
        errors.append(lod + ": iki öğretmenin iskeleti farklı: %s" % sorted(a ^ b))
print("SONUÇ:", "TAMAM" if not errors else "HATALAR:\n  " + "\n  ".join(errors))
sys.exit(1 if errors else 0)
