"""Aşama B — geometri: gizli gövdeyi sil, belden kes ve kapat, baş mesh'ini ayır, iskeleti sadeleştir.

blender -b a_<who>.blend -P build_b_geometry.py -- <male|female> <out.blend>

Sonuç nesneler (iki karakterde aynı adlar):
  Armature   — Mixamo adlı Humanoid iskelet (≤70 kemik)
  Head       — baş derisi + dişler + dil + kaş + kirpik; 28 yüz şeklinin TAMAMI yalnızca burada
  Body       — boyun dibi, eller (kıyafetin dışında kalan deri); şekil yok
  Eyes       — iki ayrı göz küresi, her biri %100 kendi göz kemiğinde
  Outfit     — kıyafet (belden kesilmiş, alt kesit kapalı)
  Hair       — (erkek) alfa kesimli saç kartları
  Headscarf  — (kadın) başörtüsü, düğüm ve uç kemikleri
  Earrings   — (kadın) gümüş küpeler
"""
import math
import os
import sys

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_utils as G  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, OUT = argv[0], argv[1]

H = bpy.data.objects["Human"]
RIG = bpy.data.objects["Armature"]
OUTFIT_ROLE = "suit" if WHO == "male" else "dress"
outfit = bpy.data.objects[OUTFIT_ROLE]
outfit.name = "Outfit"
if "hair" in bpy.data.objects:
    _hair = bpy.data.objects["hair"]
    _hair.name = "Hair"
    # saç kartlarını 2,5 mm dışarı al: kulak üstü ve kafa derisi kartların arasından görünmesin
    for _v in _hair.data.vertices:
        _v.co += _v.normal * 0.0025


def bone_head(name):
    return RIG.matrix_world @ RIG.data.bones[name].head_local


# ------------------------------------------------------------------ 1. yardımcı ve gizli geometriyi sil
delete = np.zeros(len(H.data.vertices), bool)
# Boyun derisi kıyafetin silme grubundan korunur (yaka içinde boşluk kalmasın); örtülü kısmı
# aşağıdaki ışın testi siler.
def neck_cylinder(obj):
    """Boyun silindiri: boyun kemiğinin 7 cm altından yukarısı, eksene 7,5 cm'den yakın."""
    nb = bone_head(S.BONE_PREFIX + "Neck")
    c = G.world_coords(obj)
    r = np.hypot(c[:, 0] - nb.x, c[:, 1] - nb.y)
    return (c[:, 2] > nb.z - 0.07) & (r < 0.075)


_neck_guard = neck_cylinder(H)
for mod in list(H.modifiers):
    if mod.type != 'MASK':
        continue
    w = G.weights_matrix(H, [mod.vertex_group])[:, 0] > 0.5
    if mod.vertex_group == "body":   # yardımcı geometri: her zaman sil
        delete |= ~w
    else:
        delete |= (w if mod.invert_vertex_group else ~w) & ~_neck_guard
    H.modifiers.remove(mod)
G.delete_verts(H, delete)
print("gövde köşeleri:", len(H.data.vertices))

# ------------------------------------------------------------------ 2. bacak ağırlıklarını kalçaya topla, belden kes
LEG_BONES = [S.BONE_PREFIX + s + b for s in ("Left", "Right") for b in ("UpLeg", "Leg", "Foot", "ToeBase")]
ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")
HIPS = S.BONE_PREFIX + "Hips"
CUT_Z = bone_head(HIPS).z - S.CUT_BELOW_HIPS


def is_arm(name):
    return name.startswith(S.BONE_PREFIX) and any(k in name for k in ARM_KEYS) and "Hips" not in name


def bisect_cut(obj, z, keep_mask_fn):
    """Düzlemle temiz kesim (yalnızca kol olmayan yüzlerde), sonra düzlemin altını sil."""
    arm_w = keep_mask_fn(obj)
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    mw = obj.matrix_world
    inv = mw.inverted()
    faces = [f for f in bm.faces if all(arm_w[v.index] < 0.5 for v in f.verts)]
    geom = list({e for f in faces for e in f.edges}) + faces + list({v for f in faces for v in f.verts})
    co_local = inv @ Vector((0, 0, z))
    no_local = (inv.to_3x3() @ Vector((0, 0, 1))).normalized()
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=co_local, plane_no=no_local)
    bm.to_mesh(me)
    bm.free()
    me.update()
    arm_w = keep_mask_fn(obj)  # yeni köşelerin ağırlıkları bisect ile enterpole edildi
    co = G.world_coords(obj)
    G.delete_verts(obj, (co[:, 2] < z - 1e-4) & (arm_w < 0.5))


if WHO == "female":
    # Faz 4: kazak kalçanın üstünde bitiyordu ve vücuda yapışıktı -> etek + dökümlü (bol) kesim
    import drape  # noqa: E402
    drape.extend_skirt(outfit, H, RIG, CUT_Z)
    if S.FEMALE_LOOK != "ref":           # Faz 6: kazak 5f1202c'deki gibi vücuda oturur (bol kesim yok)
        drape.loosen(outfit, RIG, H)

for obj in [H, outfit]:
    for lb in LEG_BONES:
        G.merge_vertex_group(obj, lb, HIPS)
    bisect_cut(obj, CUT_Z, lambda o: G.group_sum(o, is_arm))

# Kıyafetin örttüğü deri. Gövde/omuz/üst kol derisi iki kıyafette de her zaman örtülü (uzun kol,
# kapalı yaka): doğrudan silinir. Boyun ve bilek gibi sınır bölgeleri ışın testiyle belirlenir.
_kb = H.data.shape_keys.key_blocks
_base = G.coords(H, _kb[0].name)
_moved = np.zeros(len(_base), bool)
for _k in _kb[1:]:
    _moved |= np.linalg.norm(G.coords(H, _k.name) - _base, axis=1) > 1e-6
_TORSO = [S.BONE_PREFIX + b for b in ("Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder",
                                      "LeftArm", "RightArm", "LeftBreast", "RightBreast",
                                      "LeftButtock", "RightButtock")]
_torso_w = G.group_sum(H, lambda n: n in _TORSO)
_neck_w = G.group_sum(H, lambda n: n in (S.BONE_PREFIX + "Neck", S.BONE_PREFIX + "Head"))
_neckish = neck_cylinder(H)
# bilek: kol ağzının içindeki son 3,5 cm deri silinmez. Bilek bükülünce/döndüğünde kol ağzından deri
# görünür; silinmişse kesik kenarı (erkekte birleşik ellerde bilek üstünde üçgen boşluk) açığa çıkıyordu.
_wco = G.world_coords(H)
_wrist = np.zeros(len(_wco), bool)
for _sd in ("Left", "Right"):
    _e = np.array(bone_head(S.BONE_PREFIX + _sd + "ForeArm"))
    _h = np.array(bone_head(S.BONE_PREFIX + _sd + "Hand"))
    _ax = (_h - _e) / np.linalg.norm(_h - _e)
    _t = (_wco - _h) @ _ax
    _r = np.linalg.norm((_wco - _h) - np.outer(_t, _ax), axis=1)
    _wrist |= (_t > -0.035) & (_t < 0.03) & (_r < 0.06)
_hid = G.hidden_under(H, [outfit], protect=_moved | _wrist, only=~_neckish)
# boyun: yalnızca yakanın hemen altındaki (≤1,5 cm) deri, iki halka pay bırakarak
# boyun: kıyafetin yaka üst kenarı (açıya göre en yüksek sınır köşesi) bulunur; deri bu kenarın
# 1,2 cm altına kadar tutulur (boşluk kalmaz), daha aşağısı silinir (yakadan taşmaz).
_nb = bone_head(S.BONE_PREFIX + "Neck")
_bm = bmesh.new()
_bm.from_mesh(outfit.data)
_oco = G.world_coords(outfit)
_bidx = [v.index for v in _bm.verts if v.is_boundary]
_bm.free()
_bc = _oco[_bidx]
_br = np.hypot(_bc[:, 0] - _nb.x, _bc[:, 1] - _nb.y)
_bc = _bc[(_br < 0.13) & (_bc[:, 2] > _nb.z - 0.15)]
_NB = 36
_bang = np.arctan2(_bc[:, 0] - _nb.x, -(_bc[:, 1] - _nb.y))
_bins = ((_bang + np.pi) / (2 * np.pi) * _NB).astype(int) % _NB
_collar = np.full(_NB, np.nan)
for _i in range(_NB):
    _sel = _bins == _i
    if _sel.any():
        _collar[_i] = _bc[_sel][:, 2].max()
for _ in range(_NB):
    _m = np.isnan(_collar)
    if not _m.any():
        break
    _collar = np.where(_m, np.nanmean(np.stack([np.roll(_collar, 1), np.roll(_collar, -1)]), 0), _collar)
_sco = G.world_coords(H)
_sang = np.arctan2(_sco[:, 0] - _nb.x, -(_sco[:, 1] - _nb.y))
_sbin = ((_sang + np.pi) / (2 * np.pi) * _NB).astype(int) % _NB
_hid |= _neckish & (_sco[:, 2] < _collar[_sbin] - 0.012) & ~_moved
print("yaka üst kenarı (min/maks z): %.3f / %.3f" % (np.nanmin(_collar), np.nanmax(_collar)))
_low = _base[:, 2] < bone_head(S.BONE_PREFIX + "Neck").z - 0.03   # ense ve boyun dibi korunur
_hid |= (_torso_w > 0.5) & (_neck_w < 0.2) & _low & ~_moved & ~_neckish
G.delete_verts(H, _hid)
print("kıyafet altında silinen deri köşesi:", int(_hid.sum()))

# Kapak: kıyafetin alt kenarındaki gövde köşelerinin dışbükey zarfı, kesitin hemen içinde
bm = bmesh.new()
bm.from_mesh(outfit.data)
arm_w = G.group_sum(outfit, is_arm)
co = G.world_coords(outfit)
boundary = [v.index for v in bm.verts if v.is_boundary and co[v.index, 2] < CUT_Z + 0.05 and arm_w[v.index] < 0.5]
bm.free()
pts = co[boundary][:, :2]
centre = pts.mean(axis=0)
pts = centre + (pts - centre) * 0.985
cap = G.convex_cap(pts, CUT_Z + 0.004, "OutfitCap")
cap.data.uv_layers.new(name=outfit.data.uv_layers[0].name)
# Kapağın UV'si: kıyafette en alttaki yüzün UV'si (koyu kumaş rengi)
low_face = min(outfit.data.polygons, key=lambda p: co[list(p.vertices)][:, 2].mean())
uv0 = outfit.data.uv_layers[0].data[low_face.loop_start].uv.copy()
for l in cap.data.uv_layers[0].data:
    l.uv = uv0
cap.data.materials.append(outfit.data.materials[0])
vg = cap.vertex_groups.new(name=HIPS)
vg.add(list(range(len(cap.data.vertices))), 1.0, 'REPLACE')
if outfit.data.shape_keys is None:
    G.join(outfit, [cap])
print("bel kesimi z=%.3f, kapak köşe sayısı %d" % (CUT_Z, len(pts)))

# ------------------------------------------------------------------ 3. başörtüsü (kadın)
if WHO == "female":
    import headscarf
    headscarf.build(H, RIG)

# ------------------------------------------------------------------ 4. baş / gövde ayrımı
kb = H.data.shape_keys.key_blocks
base = G.coords(H, kb[0].name)
moved = np.zeros(len(base), bool)
for k in kb[1:]:
    moved |= np.linalg.norm(G.coords(H, k.name) - base, axis=1) > 1e-6
SEAM_Z = base[moved][:, 2].min() - 0.015
neck_z = bone_head(S.BONE_PREFIX + "Neck").z
SEAM_Z = max(min(SEAM_Z, neck_z - 0.02), bone_head(S.BONE_PREFIX + "LeftShoulder").z + 0.02)
face_head = np.array([base[list(p.vertices)][:, 2].mean() >= SEAM_Z for p in H.data.polygons])
# Şekillerin hareket ettirdiği her köşe baş tarafında olmalı
moved_faces = np.array([moved[list(p.vertices)].any() for p in H.data.polygons])
assert not (moved_faces & ~face_head).any(), "şekil hareketi dikişin altına taşıyor"

# Dikiş köşelerine bütün mesh'ten hesaplanan normalleri sabitle (ayrılınca gölgelendirme kesintisiz kalsın)
for p in H.data.polygons:
    p.use_smooth = True
H.data.update()
vh = np.zeros(len(base), bool)
vb = np.zeros(len(base), bool)
for p in H.data.polygons:
    (vh if face_head[p.index] else vb)[list(p.vertices)] = True
seam = vh & vb
vn = np.empty(len(base) * 3)
H.data.vertices.foreach_get("normal", vn)
vn = vn.reshape(-1, 3)
vn[~seam] = 0.0
H.data.normals_split_custom_set_from_vertices([tuple(v) for v in vn])
print("dikiş z=%.3f, dikiş köşesi %d" % (SEAM_Z, seam.sum()))

head = G.separate_faces(H, face_head, "Head")
body = H
body.name = "Body"
body.data.name = "Body"
G.set_active(body)
body.shape_key_clear()

# ------------------------------------------------------------------ seyreltme yardımcıları (LOD0 bütçesi)
def decimate_plain(obj, ratio):
    G.set_active(obj)
    m = obj.modifiers.new("dec", 'DECIMATE')
    m.ratio = ratio
    bpy.ops.object.modifier_move_to_index(modifier=m.name, index=0)
    bpy.ops.object.modifier_apply(modifier=m.name)


def decimate_static_region(obj, ratio):
    """Yalnızca şekillerin HİÇ hareket ettirmediği köşeleri seyreltir (kafa arkası, kulaklar, boyun).
    Hareketli köşeler yerinde kalır; şekiller en yakın yüzey yöntemiyle yeniden aktarılır."""
    kb = obj.data.shape_keys.key_blocks
    base = G.coords(obj, kb[0].name)
    moved = np.zeros(len(base), bool)
    for k in kb[1:]:
        moved |= np.linalg.norm(G.coords(obj, k.name) - base, axis=1) > 1e-6
    # açık kenar (boyun kesimi vb.) köşeleri de korunur: seyreltme kenarda sivri üçgen üretmesin
    _bm = bmesh.new()
    _bm.from_mesh(obj.data)
    for _v in _bm.verts:
        if _v.is_boundary:
            moved[_v.index] = True
    _bm.free()
    # kadında boyun başörtüsünün altından açıkta: önü ve yanları seyreltilmez (çökertme boyunda uzun ince
    # üçgen yelpazesi ve yandan bakınca görünen kırık bırakıyordu). Erkekte boyun yakanın altında.
    # Erkekte de baş-boyun ağırlık geçiş bandı (kulak arkası ve ense dahil) seyreltilmez: çökertme burada
    # saçtan boyna uzanan uzun üçgenler bırakıyordu; baş 30° dönünce kulak arkasında deri katlanıyor ve
    # koyu bir kama gibi görünüyordu.
    _nz = bone_head(S.BONE_PREFIX + "Neck")
    _hz = bone_head(S.BONE_PREFIX + "Head")
    if WHO == "female":
        neck = (base[:, 2] > _nz.z - 0.01) & (base[:, 2] < _hz.z + 0.01) & (base[:, 1] < _hz.y + 0.02)
    else:
        neck = (base[:, 2] > _nz.z - 0.01) & (base[:, 2] < _hz.z + 0.025)
    moved |= neck
    print("seyreltme: korunan boyun köşesi", int(neck.sum()))
    # hareketli bölgenin 1 halka komşuluğunu da koru
    grow = moved.copy()
    for e in obj.data.edges:
        a, b = e.vertices
        if moved[a] or moved[b]:
            grow[a] = grow[b] = True
    names = [k.name for k in kb[1:]]
    lo = obj.copy()
    lo.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(lo)
    G.set_active(lo)
    lo.shape_key_clear()
    for m in list(lo.modifiers):
        lo.modifiers.remove(m)
    vg = lo.vertex_groups.new(name="_dec")
    vg.add([int(i) for i in np.nonzero(~grow)[0]], 1.0, 'REPLACE')
    m = lo.modifiers.new("dec", 'DECIMATE')
    m.ratio = ratio
    m.vertex_group = "_dec"
    m.vertex_group_factor = 1.0
    bpy.ops.object.modifier_apply(modifier=m.name)
    lo.vertex_groups.remove(lo.vertex_groups["_dec"])
    # çökertme (quadric) yeni köşeyi yüzeyin dışına koyabilir (saçın içinden çıkan sivri tepe):
    # her köşe özgün yüzeye geri oturtulur
    from mathutils.bvhtree import BVHTree as _BVH
    _bm = bmesh.new()
    _bm.from_mesh(obj.data)
    _tree = _BVH.FromBMesh(_bm)
    _bm.free()
    snapped = 0
    for v in lo.data.vertices:
        loc, nor, idx, dist = _tree.find_nearest(v.co)
        if loc is not None and dist > 0.0005:
            v.co = loc
            snapped += 1
    print("seyreltme: yüzeye geri oturtulan köşe", snapped)
    G.transfer_shape_keys_nearest(obj, lo, names)
    lo.modifiers.new("Armature", 'ARMATURE').object = RIG
    name = obj.name
    bpy.data.objects.remove(obj)
    lo.name = name
    lo.data.name = name
    return lo


# ------------------------------------------------------------------ 5. ağız içi, kaş, kirpik -> baş mesh'i
def decimate_keep_shapes(obj, ratio):
    """Şekilli nesneyi seyrelt: kopya seyreltilir, şekiller Surface Deform ile geri aktarılır."""
    names = [k.name for k in obj.data.shape_keys.key_blocks[1:]]
    lo = obj.copy()
    lo.data = obj.data.copy()
    bpy.context.scene.collection.objects.link(lo)
    G.set_active(lo)
    lo.shape_key_clear()
    mods = [m for m in lo.modifiers]
    for m in mods:
        lo.modifiers.remove(m)
    dm = lo.modifiers.new("dec", 'DECIMATE')
    dm.ratio = ratio
    dm.use_collapse_triangulate = False
    bpy.ops.object.modifier_apply(modifier=dm.name)
    G.transfer_shape_keys_nearest(obj, lo, names)
    # köşe grupları Decimate ile korunur
    lo.modifiers.new("Armature", 'ARMATURE').object = RIG
    name = obj.name
    bpy.data.objects.remove(obj)
    lo.name = name
    return lo


B = S.CHARACTERS[WHO].get("budget", {})
head = decimate_static_region(head, B.get("head_static", 0.35))
teeth = decimate_keep_shapes(bpy.data.objects["teeth"], B.get("teeth", 0.5))
parts = [teeth] + [bpy.data.objects[n] for n in ("tongue", "eyebrows", "eyelashes")]
G.join(head, parts)
print("baş şekilleri:", [k.name for k in head.data.shape_keys.key_blocks])

# ------------------------------------------------------------------ 6. gözler: ayrı küreler, kemiğe bağlı
eyes = bpy.data.objects["eyes"]
eyes.name = "Eyes"
# MPFB göz modelindeki saydam kornea kabuğu (dokunun sağ alt köşesindeki daire) opak materyalde
# irisi örter: bu yüzleri sil. Bakış göz küresinin kendisiyle yapılır.
_uvl = eyes.data.uv_layers[0].data
_cornea = np.zeros(len(eyes.data.polygons), bool)
for p in eyes.data.polygons:
    uu = np.mean([_uvl[li].uv[0] for li in p.loop_indices])
    vv = np.mean([_uvl[li].uv[1] for li in p.loop_indices])
    _cornea[p.index] = uu > 0.8 and vv < 0.2
G.delete_faces(eyes, _cornea)
print("kornea yüzü silindi:", int(_cornea.sum()))
# Silinen saydam kabuğun yerine iris bölgesi geometride hafifçe öne çıkarılır (kornea kubbesi):
# ışık yansıması bakışla doğru kayar; ek materyal/saydamlık gerekmez.
_T = S  # IRIS_UV, IRIS_R
_uvl = eyes.data.uv_layers[0].data
_vuv = {}
for _l in eyes.data.loops:
    _vuv.setdefault(_l.vertex_index, tuple(_uvl[_l.index].uv))
_co = G.coords(eyes)
_cent = {}
for _side, _m in (("L", _co[:, 0] > 0), ("R", _co[:, 0] <= 0)):
    _pts = _co[_m]
    _A = np.c_[2 * _pts, np.ones(len(_pts))]
    _cent[_side] = np.linalg.lstsq(_A, (_pts ** 2).sum(1), rcond=None)[0][:3]
_bulged = 0
for _v in eyes.data.vertices:
    _uv = _vuv.get(_v.index)
    if _uv is None:
        continue
    _r = min(np.hypot(_uv[0] - cu, _uv[1] - cv) for cu, cv in _T.IRIS_UV) / (_T.IRIS_R * S.STYLES[S.STYLE].get("iris_scale", 1.0) * 1.05)
    if _r < 1.0:
        _c = _cent["L" if _v.co.x > 0 else "R"]
        _d = np.array(_v.co) - _c
        _d /= np.linalg.norm(_d)
        _v.co += Vector(_d * S.CORNEA_BULGE * (1 - _r ** 2))
        _bulged += 1
print("kornea kubbesi köşe sayısı:", _bulged)
eyes = decimate_keep_shapes(eyes, 0.5) if eyes.data.shape_keys else eyes
eyes.vertex_groups.clear()
co = G.coords(eyes)
gl = eyes.vertex_groups.new(name=S.BONE_PREFIX + "LeftEye")
gr = eyes.vertex_groups.new(name=S.BONE_PREFIX + "RightEye")
gl.add([i for i in range(len(co)) if co[i, 0] > 0], 1.0, 'REPLACE')
gr.add([i for i in range(len(co)) if co[i, 0] <= 0], 1.0, 'REPLACE')
EYE_CENTRES = {}
for side, grp in (("Left", co[:, 0] > 0), ("Right", co[:, 0] <= 0)):
    # en küçük kareler küre uydurma: göz küresinin dönme merkezi
    pts = co[grp]
    A = np.c_[2 * pts, np.ones(len(pts))]
    b = (pts ** 2).sum(1)
    sol = np.linalg.lstsq(A, b, rcond=None)[0]
    c = sol[:3]
    rad = math.sqrt(sol[3] + (c ** 2).sum())
    bh = np.array(bone_head(S.BONE_PREFIX + side + "Eye"))
    EYE_CENTRES[side] = Vector(c)
    print("göz küresi merkezi - eski kemik başı (m):", side, np.round(c - bh, 4), "yarıçap %.4f" % rad)
G.set_active(eyes)
dm = eyes.modifiers.new("dec", 'DECIMATE')
dm.ratio = 0.5
bpy.ops.object.modifier_move_to_index(modifier=dm.name, index=0)
bpy.ops.object.modifier_apply(modifier=dm.name)

decimate_plain(body, B.get("hands", 0.4))
decimate_plain(outfit, B.get("outfit", 0.55))
if WHO == "female":
    # Faz 5a: elbise UV adaları aynı doku yoğunluğuna getirilip 2:1 atlas bölgesine yeniden yerleştirilir
    # (etek üst gövdenin adasının devamı: belde dikiş/kesik yok)
    drape.repack_uv(outfit, CUT_Z)


def smooth_collar_notch(obj, radius=0.04, iters=14):
    """Erkek takımı: arka yaka ile klapanın birleştiği çentikte (omuz-boyun arası) ince kumaş kanadı yukarı
    kalkıp gövdeden taşıyordu (yandan/arkadan ince koyu çizgi). Çentik çevresi (boyun kemiğine göre, omuz
    genişliğiyle ölçekli) sınır köşeleri dahil Laplace ile düzleştirilir; merkezden uzaklaştıkça etki azalır."""
    neck = Vector(bone_head(S.BONE_PREFIX + "Neck"))
    sh = RIG.matrix_world @ RIG.data.bones[S.BONE_PREFIX + "LeftShoulder"].tail_local
    half = abs(sh.x - neck.x)
    bm_ = bmesh.new()
    bm_.from_mesh(obj.data)
    mw = obj.matrix_world
    inv = mw.inverted()
    for side in (1, -1):
        c = inv @ (neck + Vector((side * 0.68 * half, -0.035, -0.025)))
        sel = [v for v in bm_.verts if (v.co - c).length < radius]
        for _ in range(iters):
            new = {}
            for v in sel:
                nb = [e.other_vert(v).co for e in v.link_edges]
                avg = sum(nb, Vector()) / len(nb)
                w = 1.0 - ((v.co - c).length / radius) ** 2
                new[v] = v.co.lerp(avg, 0.6 * w)
            for v, p in new.items():
                v.co = p
        print("yaka çentiği düzleştirildi:", "sol" if side > 0 else "sağ", len(sel), "köşe")
    bm_.to_mesh(obj.data)
    obj.data.update()
    bm_.free()


if WHO == "male":
    smooth_collar_notch(outfit)
if "Hair" in bpy.data.objects:
    decimate_plain(bpy.data.objects["Hair"], B.get("hair", 1.0)) if B.get("hair", 1.0) < 1.0 else None

if WHO == "female":
    import headscarf  # noqa: E402
    headscarf.final_clearance()

# ------------------------------------------------------------------ 7. iskelet: gereksiz kemikleri çıkar, başörtüsü kemiklerini ekle
skinned = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
for obj in skinned:
    for src, dst in S.REMOVE_BONES.items():
        G.merge_vertex_group(obj, src, dst)

G.set_active(RIG)
bpy.ops.object.mode_set(mode='EDIT')
eb = RIG.data.edit_bones
for name in S.REMOVE_BONES:
    if name in eb:
        eb.remove(eb[name])
# göz kemiklerini göz küresinin merkezine taşı (bakış dönerken göz yerinde kalsın)
_inv = RIG.matrix_world.inverted()
for side, c in EYE_CENTRES.items():
    b = eb[S.BONE_PREFIX + side + "Eye"]
    d = (b.tail - b.head)
    b.head = _inv @ c
    b.tail = b.head + d
import headscarf  # noqa: E402  (kemik konumları baş geometrisinden)
headscarf.add_scarf_bones(RIG, head)
bpy.ops.object.mode_set(mode='OBJECT')

bone_names = {b.name for b in RIG.data.bones}
for obj in skinned:
    if obj.name in bpy.data.objects:
        G.clean_weights(obj, bone_names, S.MAX_WEIGHTS)

# ------------------------------------------------------------------ 8. temizlik ve rapor
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.parent is None:
        o.parent = RIG
for o in bpy.data.objects:
    if o.type == 'MESH':
        for m in o.modifiers:
            if m.type == 'ARMATURE':
                m.object = RIG
        print("NESNE %-10s üçgen %6d  köşe %6d  maks. etki %d  ağırlıksız %d  şekil %d  materyal %s" % (
            o.name, G.tri_count(o), len(o.data.vertices), G.max_influences(o), G.unweighted_count(o),
            len(o.data.shape_keys.key_blocks) - 1 if o.data.shape_keys else 0, [m.name for m in o.data.materials]))
print("KEMIK", len(RIG.data.bones))
print("TOPLAM ÜÇGEN", sum(G.tri_count(o) for o in bpy.data.objects if o.type == 'MESH'))
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("KAYDEDILDI", OUT)
