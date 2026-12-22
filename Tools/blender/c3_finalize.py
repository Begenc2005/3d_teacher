"""Aşama C3 — atlas UV'leri ve materyaller, LOD1, FBX dışa aktarımı, kaynak .blend.

blender -b b_<who>.blend -P c3_finalize.py -- <male|female>

Çıktılar:
  Art/Variants/<A|B>/<Ad>/<Ad>_LOD0.fbx, <Ad>_LOD1.fbx  (aynı nesne adları: Head, Body, Eyes, Outfit, ...)
  Art/Variants/<A|B>/<Ad>/Textures/*.png
  Art/Variants/<A|B>/<Ad>/<Ad>.blend                    (iki LOD, iskelet, şekiller; dokular göreli yolla)
  Art/Variants/<A|B>/<Ad>/<Ad>_report.json              (üçgen/materyal/kemik/şekil sayıları)
Varyant TEACHER_STYLE ile seçilir (build_all.sh --style). Seçilen varyant sonra Assets/Characters'a taşınır.
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import arm_helpers as H  # noqa: E402
import geo_utils as G  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
NAME = S.CHARACTERS[WHO]["unity_name"]
RIG = bpy.data.objects["Armature"]
MESHES = [o for o in bpy.data.objects if o.type == 'MESH']
TEXDIR = S.texture_dir(WHO)
ART = S.variant_dir(WHO)  # Art/Variants/<A|B>/<Ad>
os.makedirs(ART, exist_ok=True)

# LOD1 hedef üçgen sayıları (nesne başına); toplam ≤ 10.000
LOD1_TARGET = {"Head": 4300, "Body": 800, "Eyes": 420, "Outfit": 2300, "Hair": 1300,   # kadın saç kartları: ~800
               "Headscarf": 1500, "Earrings": 160}


# ------------------------------------------------------------------ materyaller
def make_material(lod, mat):
    name = S.material_name(WHO, lod, mat)
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], out.inputs[0])

    def tex(suffix, colorspace):
        p = os.path.join(TEXDIR, name + "_" + suffix + ".png")
        img = bpy.data.images.load(p, check_existing=True)
        img.colorspace_settings.name = colorspace
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        return n

    base = tex("BaseColor", "sRGB")
    nt.links.new(base.outputs["Color"], bsdf.inputs["Base Color"])
    if mat in S.ALPHA_CLIP_MATERIALS:
        nt.links.new(base.outputs["Alpha"], bsdf.inputs["Alpha"])
        m.blend_method = 'CLIP'
        m.alpha_threshold = 0.5
        m.use_backface_culling = False
    else:
        m.use_backface_culling = True
    ms = tex("MetallicSmoothness", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(ms.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[0], bsdf.inputs["Metallic"])
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    nt.links.new(ms.outputs["Alpha"], inv.inputs[1])
    nt.links.new(inv.outputs[0], bsdf.inputs["Roughness"])
    nrm = tex("Normal", "Non-Color")
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    if mat in ("Skin", "SkinMisc"):
        # Unity URP Lit'te yüzey altı saçılma yok: C önizlemeleri Unity'deki görünüme yakın olsun diye 0
        # (A/B önizlemeleri 0.15 ile üretilmişti).
        bsdf.inputs["Subsurface Weight"].default_value = 0.15 if S.STYLE in ("realistic", "stylized") else 0.0
        bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
        bsdf.inputs["Subsurface Scale"].default_value = 0.01
    return m


def apply_atlas(obj, lod, src_layer="UVsrc"):
    """Her yüzün kaynak parçasına göre UV'yi atlas bölgesine taşır ve materyal yuvalarını kurar."""
    me = obj.data
    parts = PARTS[obj.name]  # yüz başına parça adı listesi
    if "UVMap" not in me.uv_layers:
        me.uv_layers.new(name="UVMap")
    dst = me.uv_layers["UVMap"]
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[src_layer].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    out = uv.copy()
    mats = []
    idx = []
    for p in me.polygons:
        part = parts[p.index]
        mat = S.material_for(lod, part)
        u0, v0, u1, v1 = S.ATLAS[lod][mat][part]
        ls = slice(p.loop_start, p.loop_start + p.loop_total)
        out[ls, 0] = u0 + uv[ls, 0] * (u1 - u0)
        out[ls, 1] = v0 + uv[ls, 1] * (v1 - v0)
        if mat not in mats:
            mats.append(mat)
        idx.append(mats.index(mat))
    dst.data.foreach_set("uv", out.ravel())
    me.materials.clear()
    for mat in mats:
        me.materials.append(make_material(lod, mat))
    me.polygons.foreach_set("material_index", idx)
    me.uv_layers.active = dst
    dst.active_render = True
    return mats


# ------------------------------------------------------------------ Faz 4: nötr yüz ve gömlek düzeltmesi
def bake_neutral(obj, weights):
    """Verilen şekilleri nötre pişirir: kayma bütün anahtarlara eklenir, şekillerin farkları değişmez."""
    keys = obj.data.shape_keys
    if not weights or keys is None:
        return
    n = len(obj.data.vertices)
    basis = np.empty(n * 3, np.float32)
    keys.key_blocks[0].data.foreach_get("co", basis)
    off = np.zeros_like(basis)
    for name, w in weights.items():
        kb = keys.key_blocks.get(name)
        if kb is None:
            continue
        co = np.empty_like(basis)
        kb.data.foreach_get("co", co)
        off += w * (co - basis)
    for kb in keys.key_blocks:
        co = np.empty_like(basis)
        kb.data.foreach_get("co", co)
        kb.data.foreach_set("co", co + off)
    obj.data.vertices.foreach_set("co", basis + off)
    obj.data.update()
    print("NÖTR YÜZ %s: %s, en çok %.2f mm" % (obj.name, weights, 1000 * np.abs(off).max()))


def drop_covered_shirt(obj, margin):
    """Ceket kolunun altında kalan gömlek yüzlerini siler (kaynak dokuda açık mavi; yüz merkezinin rengiyle).
    Bu yüzler görünmez ama gömlekle ceketin ağırlıkları farklı olduğundan pozda ceketin dışına taşıyordu
    (kolda beyaz üçgen). Kol ucundan `margin`'den daha yakın ve dışarı çıkan manşet kalır."""
    import math
    import bmesh
    src = os.path.join(S.mpfb_data(), "clothes", "toigo_male_suit_3", "NewSuit3.png")
    img = bpy.data.images.load(src)
    w, h = img.size
    px = np.array(img.pixels[:], np.float32).reshape(h, w, 4)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv[0]
    mw = obj.matrix_world
    shirt, cen = [], []
    for f in bm.faces:
        u = sum(lp[uvl].uv[0] for lp in f.loops) / len(f.loops)
        v = sum(lp[uvl].uv[1] for lp in f.loops) / len(f.loops)
        r_, g_, b_ = px[min(h - 1, max(0, int(v * h))), min(w - 1, max(0, int(u * w))), :3]
        shirt.append(bool((r_ > 0.55) and (g_ > 0.65) and (b_ > 0.7) and (b_ - r_ < 0.35)))
        cen.append(tuple(mw @ f.calc_center_median()))
    shirt = np.array(shirt)
    C = np.array(cen)
    covered = np.zeros(len(C), bool)
    for side in ("Left", "Right"):
        fa = RIG.data.bones["mixamorig:%sForeArm" % side]
        ua = RIG.data.bones["mixamorig:%sArm" % side]
        hd = np.array(RIG.matrix_world @ fa.head_local)
        tl = np.array(RIG.matrix_world @ fa.tail_local)
        ax = tl - hd
        ln = np.linalg.norm(ax)
        ax /= ln
        d = C - hd
        s = d @ ax
        rad = d - np.outer(s, ax)
        r = np.linalg.norm(rad, axis=1)
        ref = np.cross(ax, [0.0, 0.0, 1.0])
        ref /= np.linalg.norm(ref)
        sec = ((np.arctan2(rad @ np.cross(ax, ref), rad @ ref) + math.pi) / (2 * math.pi) * 12).astype(int) % 12
        near = (r < 0.1) & (s > -0.05) & (s < ln * 1.4)
        jacket = near & ~shirt
        s_end = np.full(12, -1.0)
        for k in range(12):
            m = jacket & (sec == k)
            if m.any():
                s_end[k] = s[m].max()
        covered |= near & shirt & (s < s_end[sec] - margin)
        # üst kol: omuzdan dirseğe tamamen ceketin altında
        uh = np.array(RIG.matrix_world @ ua.head_local)
        ut = np.array(RIG.matrix_world @ ua.tail_local)
        uax = ut - uh
        t = (C - uh) @ uax / (uax @ uax)
        du = np.linalg.norm(C - (uh + np.outer(np.clip(t, 0, 1), uax)), axis=1)
        covered |= shirt & (t > 0.15) & (t <= 1.0) & (du < 0.1)
    dead = [bm.faces[i] for i in np.nonzero(covered)[0]]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    print("GÖMLEK %s: ceket kolunun altındaki %d gömlek yüzü silindi" % (obj.name, len(dead)))


def lift_brow_inner(obj, h):
    """Kaş kartlarının iç ucunu h (m) kaldırır; dış uca doğru yumuşakça sıfırlanır (bütün anahtarlara)."""
    me = obj.data
    vs = set()
    for p in me.polygons:
        if me.materials and S.part_of(me.materials[p.material_index].name, obj.name) == "eyebrows":
            vs.update(p.vertices)
    if not vs or not h:
        return
    idx = np.array(sorted(vs))
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    ax = np.abs(co.reshape(-1, 3)[idx, 0])
    xi, xo = ax.min(), ax.max()
    u = np.clip((xi + 0.66 * (xo - xi) - ax) / (0.66 * (xo - xi)), 0.0, 1.0)   # iç uç 1, dış üçte bir 0
    lift = h * u * u * (3 - 2 * u)
    off = np.zeros((n, 3), np.float32)
    off[idx, 2] = lift
    off = off.ravel()
    keys = me.shape_keys
    if keys is not None:
        for kb in keys.key_blocks:
            c = np.empty_like(co)
            kb.data.foreach_get("co", c)
            kb.data.foreach_set("co", c + off)
    me.vertices.foreach_set("co", co + off)
    me.update()
    print("KAŞ İÇ UCU %s: %d köşe, en çok %.1f mm" % (obj.name, len(idx), 1000 * lift.max()))


for o in MESHES:
    if o.name == "Head":
        bake_neutral(o, S.NEUTRAL_BAKE.get(WHO, {}))
        lift_brow_inner(o, S.BROW_INNER_LIFT.get(WHO, 0.0))
    if o.name == "Outfit" and WHO in S.COVERED_SHIRT:
        drop_covered_shirt(o, **S.COVERED_SHIRT[WHO])

# Faz 4b: kol yardımcı (twist) kemikleri ve ağırlıkları (ceket omzu/kol ağzı bozulmasın; arm_helpers.py)
H.apply(RIG, MESHES)
for o in MESHES:
    if o.vertex_groups:
        G.clean_weights(o, {b.name for b in RIG.data.bones}, S.MAX_WEIGHTS)

# yüz başına kaynak parçayı kaydet ve kaynak UV'yi sakla
PARTS = {}
for o in MESHES:
    me = o.data
    PARTS[o.name] = [S.part_of(me.materials[p.material_index].name if me.materials else "", o.name) for p in me.polygons]
    me.uv_layers[0].name = "UVsrc"

# ------------------------------------------------------------------ LOD1 kopyaları
lod1 = {}
for o in MESHES:
    c = o.copy()
    c.data = o.data.copy()
    c.name = o.name + "_LOD1"
    bpy.context.scene.collection.objects.link(c)
    PARTS[c.name] = list(PARTS[o.name])
    lod1[o.name] = c


def decimate_lod1(src, dst, target):
    """dst'yi hedef üçgen sayısına seyreltir. Kart (saç/kaş/kirpik) yüzleri korunur.
    Şekil anahtarları LOD0'dan en yakın yüzey yöntemiyle yeniden aktarılır; parça etiketleri
    en yakın LOD0 yüzünden alınır."""
    tri = G.tri_count(dst)
    if tri <= target:
        return
    names = [k.name for k in dst.data.shape_keys.key_blocks[1:]] if dst.data.shape_keys else []
    G.set_active(dst)
    if names:
        dst.shape_key_clear()
    for m in list(dst.modifiers):
        dst.modifiers.remove(m)
    parts = PARTS[dst.name]
    keep = {"eyebrows", "eyelashes"}
    card_tris = sum(len(p.vertices) - 2 for p in dst.data.polygons if parts[p.index] in keep)
    vg = dst.vertex_groups.new(name="_dec")
    vs = set()
    for p in dst.data.polygons:
        if parts[p.index] not in keep:
            vs.update(p.vertices)
    vg.add(list(vs), 1.0, 'REPLACE')
    m = dst.modifiers.new("dec", 'DECIMATE')
    m.ratio = max(0.05, (target - card_tris) / max(1, tri - card_tris))
    m.vertex_group = "_dec"
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=m.name)
    dst.vertex_groups.remove(dst.vertex_groups["_dec"])
    # parça etiketleri: en yakın kaynak yüzün etiketi
    from mathutils.bvhtree import BVHTree
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    sp = PARTS[src.name]
    newparts = []
    for p in dst.data.polygons:
        loc, nor, fi, d = tree.find_nearest(p.center)
        newparts.append(sp[bm.faces[fi].index])
    bm.free()
    PARTS[dst.name] = newparts
    if names:
        G.transfer_shape_keys_nearest(src, dst, names)
    dst.modifiers.new("Armature", 'ARMATURE').object = RIG


def drop_lod0_only(obj):
    """Yalnızca LOD0'da olan yüzler (saç kartlarının üst katı; yüz özniteliği lod0_only = 1) LOD1'den silinir."""
    a = obj.data.attributes.get("lod0_only")
    if a is None:
        return
    vals = np.zeros(len(obj.data.polygons), np.int32)
    a.data.foreach_get("value", vals)
    if vals.any():
        G.delete_faces(obj, vals.astype(bool))
        PARTS[obj.name] = [p for p, k in zip(PARTS[obj.name], vals) if not k]
        print("LOD1: yalnızca LOD0 yüzleri silindi:", obj.name, int(vals.sum()))


for name, c in lod1.items():
    drop_lod0_only(c)
    decimate_lod1(bpy.data.objects[name], c, LOD1_TARGET.get(name, 1000))
    G.clean_weights(c, {b.name for b in RIG.data.bones}, S.MAX_WEIGHTS)
# Faz 6a: kadın elbisesinde yüzey pürüzsüzleştirme (göğüs tepesi, gövde tümsekleri; surface_smooth.py). LOD1
# değişmemiş LOD0'dan seyreltildikten sonra iki LOD ayrı ayrı: seyreltme Faz 6'daki gibi kalır, yalnız gövde bölgesi
# değişir. Ardından yumuşak özel normaller (FBX'e yazılır, Unity normalleri içe aktarır).
SURF = S.SURFACE_SMOOTH.get(WHO)
if SURF:
    import surface_smooth as SS  # noqa: E402
    HIP = S.HIP_FAIR.get(WHO)
    for name in SURF["objects"]:
        tgt = None
        for o, spec in ((bpy.data.objects[name], SURF), (lod1[name], dict(SURF, iterations=SURF["iterations_lod1"]))):
            SS.relax(o, spec, RIG)
            # Faz 8a1: belin altında kalça/etek silueti (hip_fair + sil_fair); LOD1 LOD0'ın hedef yüzeyine oturur
            if HIP and name == "Outfit":
                import hip_fair as HF  # noqa: E402
                tgt = HF.apply_object(o, RIG, S.BONE_PREFIX, HIP, target=tgt)
                # Faz 8a2: kalça inceltme (çözümsel alan; LOD1 aynı alanla)
                if S.HIP_SLIM.get(WHO):
                    import hip_slim as HS  # noqa: E402
                    HS.apply_object(o, RIG, S.BONE_PREFIX, S.HIP_SLIM[WHO])
            SS.smooth_normals(o, spec)

# ------------------------------------------------------------------ atlas UV + materyaller
report = {"name": NAME, "bones": len(RIG.data.bones), "lods": {}}
for lod, objs in (("LOD0", MESHES), ("LOD1", list(lod1.values()))):
    mats = set()
    tris = 0
    per = {}
    for o in objs:
        mats.update(apply_atlas(o, lod))
        t = G.tri_count(o)
        tris += t
        per[o.name.replace("_LOD1", "")] = {
            "tris": t, "materials": [m.name for m in o.data.materials],
            "shapes": [k.name for k in o.data.shape_keys.key_blocks[1:]] if o.data.shape_keys else [],
            "max_influences": G.max_influences(o)}
    report["lods"][lod] = {"tris": tris, "materials": sorted(S.material_name(WHO, lod, m) for m in mats),
                           "meshes": per}
    print("%s: üçgen %d, materyal %d %s" % (lod, tris, len(mats), sorted(mats)))
    assert tris <= S.LODS[lod]["tris"], (lod, tris)
    assert len(mats) <= S.LODS[lod]["materials"], (lod, mats)

# kaynak UV katmanını kaldır
for o in MESHES + list(lod1.values()):
    o.data.uv_layers.remove(o.data.uv_layers["UVsrc"])

# ------------------------------------------------------------------ koleksiyonlar ve kaydet
def coll(name):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    return c


for lod, objs in (("LOD0", MESHES), ("LOD1", list(lod1.values()))):
    c = coll(NAME + "_" + lod)
    for o in objs:
        for uc in list(o.users_collection):
            uc.objects.unlink(o)
        c.objects.link(o)
        o.parent = RIG
RIG.name = "Armature"

# yardımcı/önizleme nesnelerini temizle
for o in list(bpy.data.objects):
    if o.name.startswith("PV_"):
        bpy.data.objects.remove(o)
bpy.ops.outliner.orphans_purge(do_recursive=True)
blend_path = os.path.join(ART, NAME + ".blend")
bpy.ops.file.make_paths_relative()
bpy.ops.wm.save_as_mainfile(filepath=blend_path, compress=True, relative_remap=True)


# ------------------------------------------------------------------ FBX
def export(lod, objs):
    # iki LOD dosyasında da aynı nesne adları
    renamed = []
    for o in objs:
        if o.name.endswith("_LOD1"):
            base = o.name[:-5]
            other = bpy.data.objects.get(base)
            if other:
                other.name = base + "_tmp"
                renamed.append((other, base))
            o.name = base
    bpy.ops.object.select_all(action='DESELECT')
    RIG.select_set(True)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = RIG
    path = os.path.join(S.model_dir(WHO), "%s_%s.fbx" % (NAME, lod))
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={'ARMATURE', 'MESH'},
        global_scale=1.0, apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z', axis_up='Y', bake_space_transform=True,
        use_mesh_modifiers=False, mesh_smooth_type='FACE', use_tspace=False,
        add_leaf_bones=False, primary_bone_axis='Y', secondary_bone_axis='X',
        use_armature_deform_only=False, armature_nodetype='NULL',
        bake_anim=False, path_mode='STRIP', embed_textures=False)
    for o in objs:
        if not o.name.endswith("_LOD1") and lod == "LOD1":
            o.name = o.name + "_LOD1"
    for other, base in renamed:
        other.name = base
    print("FBX", path, os.path.getsize(path))


export("LOD0", MESHES)
export("LOD1", list(lod1.values()))

with open(os.path.join(ART, NAME + "_report.json"), "w") as f:
    json.dump(report, f, indent=1, ensure_ascii=False)
print("RAPOR", json.dumps({k: v["tris"] for k, v in report["lods"].items()}))
