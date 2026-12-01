"""Aşama A — MPFB ile karakteri kurar.

blender -b -P build_a_assemble.py -- <male|female> <out.blend>

- MPFB taban mesh'i (makro değerler pişirilir), Mixamo (Unity) rig'i, CC0 cilt/göz/kaş/kirpik/diş/dil,
  saç ve kıyafet.
- visemes02 (15) ve faceunits01 (13) hedefleri taban mesh'e şekil anahtarı olarak yüklenir; adlar
  TeacherNames.cs ile birebir. Diş, dil, kaş ve kirpik (MHCLO varlıkları) her şekil için taban
  mesh'e yeniden oturtulur ve aynı adlı şekil anahtarı olarak saklanır: ağız içi şekille birlikte hareket eder.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mpfb_api import (AssetService, HumanService, Mhclo, ObjectService,  # noqa: E402
                      TargetService)
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
OUT = argv[1]
CFG = S.CHARACTERS[WHO]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# ---------------------------------------------------------------- taban mesh
macro = TargetService.get_default_macro_info_dict()
macro.update({k: v for k, v in CFG["macro"].items() if k != "race"})
macro["race"] = dict(CFG["macro"]["race"])
basemesh = HumanService.create_human(macro_detail_dict=macro, feet_on_ground=True)

# Yüzü yumuşatan küçük ayrıntı hedefleri (MPFB'nin kendi hedefleri, CC0)
for rel, w in CFG.get("detail_targets", []):
    p = TargetService.target_full_path(rel)
    if p is None:
        print("UYARI: hedef yok", rel)
        continue
    TargetService.load_target(basemesh, p, weight=w)

TargetService.bake_targets(basemesh)
basemesh.name = "Human"

# ---------------------------------------------------------------- rig
rig = HumanService.add_builtin_rig(basemesh, "mixamo_unity")
rig.name = "Armature"

# ---------------------------------------------------------------- varlıklar
skin = AssetService.find_asset_absolute_path(CFG["skin"], asset_subdir="skins")
HumanService.set_character_skin(skin, basemesh, skin_type="GAMEENGINE")

assets = {}
for role, (sub, fname) in CFG["assets"].items():
    p = AssetService.find_asset_absolute_path(fname, asset_subdir=sub)
    if p is None:
        raise RuntimeError("Varlık bulunamadı: " + fname)
    atype = {"eyes": "Eyes", "eyebrows": "Eyebrows", "eyelashes": "Eyelashes", "teeth": "Teeth",
             "tongue": "Tongue", "hair": "Hair"}.get(sub, "Clothes")
    obj = HumanService.add_mhclo_asset(p, basemesh, asset_type=atype, material_type="GAMEENGINE", subdiv_levels=0)
    obj.name = role
    obj["mhclo_path"] = p
    assets[role] = (obj, p)

# ---------------------------------------------------------------- yüz şekilleri
for name, (folder, src) in S.face_shape_sources().items():
    path = os.path.join(S.mpfb_data(), "targets", folder, src + ".target")
    sk = TargetService.load_target(basemesh, path, weight=0.0, name=name)
    assert sk.name == name, (sk.name, name)

# visemes02 hedefleri otomatik üretilmiş ve hafif asimetrik: vizemler (sol/sağ ayrımı olmayan
# şekiller) MPFB'nin ayna tablosuyla simetrikleştirilir. L/R mimiklere dokunulmaz.
for name in S.VISEMES:
    TargetService.symmetrize_shape_key(basemesh, name, copy_left_to_right=S.SYMMETRIZE_LEFT_TO_RIGHT)

# ---------------------------------------------------------------- MHCLO varlıklarına şekil aktarımı


def basemesh_coords(key_name=None):
    me = basemesh.data
    kb = me.shape_keys.key_blocks
    basis = np.empty(len(me.vertices) * 3, dtype=np.float64)
    kb[0].data.foreach_get("co", basis)
    if key_name is None:
        return basis.reshape(-1, 3)
    k = np.empty_like(basis)
    kb[key_name].data.foreach_get("co", k)
    return k.reshape(-1, 3)


def fit_mhclo(mhclo, coords, n):
    """ClothesService.fit_clothes_to_human ile aynı formül, numpy ile."""
    x_size = y_size = z_size = 0.1
    if mhclo.x_scale:
        xs, ys, zs = mhclo.x_scale, mhclo.y_scale, mhclo.z_scale
        x_size = abs(coords[xs[0]][0] - coords[xs[1]][0]) / xs[2]
        y_size = abs(coords[ys[0]][2] - coords[ys[1]][2]) / ys[2]
        z_size = abs(coords[zs[0]][1] - coords[zs[1]][1]) / zs[2]
    out = np.zeros((n, 3))
    for i in range(n):
        m = mhclo.verts[i]
        a, b, c = m["verts"]
        w = m["weights"]
        off = m["offsets"]
        out[i] = w[0] * coords[a] + w[1] * coords[b] + w[2] * coords[c] + np.array(
            [off[0] * x_size, off[1] * z_size, off[2] * y_size])
    return out


shape_names = list(S.face_shape_sources().keys())
for role in S.SHAPE_FOLLOWERS:
    if role not in assets:
        continue
    obj, path = assets[role]
    mh = Mhclo()
    mh.load(path)
    n = len(obj.data.vertices)
    base_fit = fit_mhclo(mh, basemesh_coords(), n)
    cur = np.empty(n * 3)
    obj.data.vertices.foreach_get("co", cur)
    cur = cur.reshape(-1, 3)
    # MPFB'nin oturtması ile bizim formülümüz aynı olmalı
    err = np.abs(cur - base_fit).max()
    print("fit kontrol", role, "maks fark", err)
    if obj.data.shape_keys is None:
        obj.shape_key_add(name="Basis", from_mix=False)
    for name in shape_names:
        fitted = fit_mhclo(mh, basemesh_coords(name), n)
        delta = fitted - base_fit
        sk = obj.shape_key_add(name=name, from_mix=False)
        sk.data.foreach_set("co", (cur + delta).ravel())
    print("şekiller aktarıldı:", role)

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("KAYDEDILDI", OUT)
