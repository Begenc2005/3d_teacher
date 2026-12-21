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
for rel, w in list(CFG.get("detail_targets", [])) + S.style_targets():
    p = TargetService.target_full_path(rel)
    if p is None:
        print("UYARI: hedef yok", rel)
        continue
    TargetService.load_target(basemesh, p, weight=w)

TargetService.bake_targets(basemesh)
basemesh.name = "Human"

# Yarı stilize (B): göz bölgesi (göz küresi yardımcısı, kapaklar, kirpik yardımcıları) göz merkezi
# etrafında yumuşak geçişle büyütülür. MPFB'nin eye-scale hedefi göz küresini yalnızca ~%3 büyütüyor.
_eye_scale = S.STYLES[S.STYLE].get("eye_region_scale", 1.0)
if _eye_scale != 1.0:
    _co = np.empty(len(basemesh.data.vertices) * 3)
    basemesh.data.vertices.foreach_get("co", _co)
    _co = _co.reshape(-1, 3)
    for _grp in ("helper-l-eye", "helper-r-eye"):
        _gi = basemesh.vertex_groups[_grp].index
        _idx = [v.index for v in basemesh.data.vertices if any(g.group == _gi and g.weight > 0.5 for g in v.groups)]
        _c = _co[_idx].mean(axis=0)
        _r_eye = np.linalg.norm(_co[_idx] - _c, axis=1).max()
        _d = np.linalg.norm(_co - _c, axis=1)
        _r0, _r1 = _r_eye * 1.25, _r_eye * 2.6
        _t = np.clip((_r1 - _d) / (_r1 - _r0), 0, 1)
        _w = _t * _t * (3 - 2 * _t)
        _co = _c + (_co - _c) * (1 + (_eye_scale - 1) * _w)[:, None]
        print("göz bölgesi büyütüldü:", _grp, "x%.2f" % _eye_scale, "göz yarıçapı %.4f" % _r_eye)
    basemesh.data.vertices.foreach_set("co", _co.ravel())
    basemesh.data.update()

# ---------------------------------------------------------------- rig
rig = HumanService.add_builtin_rig(basemesh, "mixamo_unity")
rig.name = "Armature"

# Faz 8a: kadında bel/alt karın/kalça hafifçe inceltilir (iskelet oturtulduktan sonra, kıyafetten önce: elbise yeni
# gövdeye oturur, eklemler yerinde kalır). Ayarlar: teacher_spec.BODY_SHAPE.
if WHO in S.BODY_SHAPE:
    import body_shape  # noqa: E402
    body_shape.apply(basemesh, S.BONE_PREFIX, S.BODY_SHAPE[WHO])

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
# faceunits01 ARKit birimleri geçici şekil anahtarı olarak yüklenir, tariflere göre karıştırılır,
# simetrikleştirilir ve 28 son şekle pişirilir; geçici anahtarlar silinir.
from mathutils.kdtree import KDTree  # noqa: E402

FU_DIR = os.path.join(S.mpfb_data(), "targets", "faceunits")
for fu in S.faceunit_names():
    TargetService.load_target(basemesh, os.path.join(FU_DIR, fu + ".target"), weight=0.0, name="fu_" + fu)


def key_coords(name):
    me = basemesh.data
    a = np.empty(len(me.vertices) * 3)
    me.shape_keys.key_blocks[name].data.foreach_get("co", a)
    return a.reshape(-1, 3)


BASIS = key_coords(basemesh.data.shape_keys.key_blocks[0].name)
DELTA = {fu: key_coords("fu_" + fu) - BASIS for fu in S.faceunit_names()}

# ayna eşlemesi (taban mesh simetrik): x -> -x
_kd = KDTree(len(BASIS))
for i, c in enumerate(BASIS):
    _kd.insert(c, i)
_kd.balance()
MIRROR = np.array([_kd.find((-c[0], c[1], c[2]))[1] for c in BASIS])
_err = np.abs(BASIS[MIRROR] * [-1, 1, 1] - BASIS).max()
print("ayna eşleme hatası (mm): %.3f" % (_err * 1000))


def mirror(d):
    return d[MIRROR] * np.array([-1.0, 1.0, 1.0])


def symmetric(d):
    return 0.5 * (d + mirror(d))


def tongue_up_delta():
    """Dil yardımcı geometrisini kökü etrafında yukarı döndürür (dil ucu üst diş etine)."""
    g = basemesh.vertex_groups["helper-tongue"].index
    idx = np.array([v.index for v in basemesh.data.vertices if any(x.group == g and x.weight > 0.5 for x in v.groups)])
    pts = BASIS[idx]
    root_y, tip_y = pts[:, 1].max(), pts[:, 1].min()     # karakter -Y'ye bakar: uç en küçük y
    pivot = np.array([0.0, root_y, pts[:, 2].mean()])
    t = np.clip((root_y - pts[:, 1]) / (root_y - tip_y), 0, 1) ** 1.4
    ang = np.radians(S.TONGUE_UP_DEGREES) * t
    rel = pts - pivot
    # X ekseni etrafında: ucu (-Y) yukarı (+Z) kaldır
    y = rel[:, 1] * np.cos(ang) - rel[:, 2] * np.sin(-ang)
    z = rel[:, 1] * np.sin(-ang) + rel[:, 2] * np.cos(ang)
    out = np.zeros_like(BASIS)
    out[idx] = np.stack([rel[:, 0], y, z], -1) + pivot - pts
    return out


DELTA["tongueUp"] = tongue_up_delta()


def mix(recipe):
    d = np.zeros_like(BASIS)
    for k, w in recipe.items():
        names = [k[:-1] + "Left", k[:-1] + "Right"] if k.endswith("*") else [k]
        for n in names:
            d += w * DELTA[n]
    return d


FINAL = {}
for name, recipe in S.VISEME_RECIPES.items():
    FINAL[name] = symmetric(mix(recipe))
for name, recipe in S.EXPRESSION_RECIPES.items():
    if name.endswith("Left"):
        d = mix(recipe)
        FINAL[name] = d
        FINAL[name[:-4] + "Right"] = mirror(d)
    else:
        FINAL[name] = symmetric(mix(recipe))
assert sorted(FINAL) == sorted(S.FACE_SHAPES), sorted(set(FINAL) ^ set(S.FACE_SHAPES))

for k in [k for k in basemesh.data.shape_keys.key_blocks if k.name.startswith("fu_")]:
    basemesh.shape_key_remove(k)
for name in S.FACE_SHAPES:
    sk = basemesh.shape_key_add(name=name, from_mix=False)
    sk.data.foreach_set("co", (BASIS + FINAL[name]).ravel())
    sk.value = 0.0
print("yüz şekilleri pişirildi:", len(S.FACE_SHAPES))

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


shape_names = list(S.FACE_SHAPES)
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
    if role == "teeth":
        # alt sıra: alt diş yardımcısına oturtulan köşeler
        lg = basemesh.vertex_groups["helper-lower-teeth"].index
        lower_set = {v.index for v in basemesh.data.vertices if any(g.group == lg and g.weight > 0.5 for g in v.groups)}
        lower = np.array([mh.verts[i]["verts"][0] in lower_set for i in range(n)])
        cur[lower] += np.array(S.LOWER_TEETH_OFFSET)
        obj.data.vertices.foreach_set("co", cur.ravel())
        print("alt diş köşeleri kaydırıldı:", int(lower.sum()))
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
