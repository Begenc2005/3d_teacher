"""Faz 7c: ceket kolunun ağzına iç yüz (astar) ve bileğe oturan gömlek manşeti (erkek); elbise kol ağzına astar (kadın).

blender -b Art/Characters/TeacherMale/TeacherMale.blend -P Tools/blender/sleeve_lining.py -- male [--dry]
blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/sleeve_lining.py -- female [--dry]

Sorun (telefonda): Faz 4'te ceket kolunun altındaki gömlek yüzleri silinmişti (c3_finalize.drop_covered_shirt);
geriye kol ağzının dışında ince bir gömlek halkası kalmıştı. Kol ağzından içeri bakınca ne gömlek tüpü ne astar
var; ceket kolunun arka iç yüzü arka yüz ayıklamasıyla çizilmediği için arkadaki tahta (yeşil şerit) görünüyordu.
Gömlek halkası da ceketten ayrı ağırlıklandığı için bilek dönünce kol ağzının dışında havada kavis gibi kalıyordu.

Yöntem (her kol, iki LOD):
  1. Kol ağzındaki gömlek halkası (dokuda beyaz yüzler, ön kol/el ağırlıklı, bileğin ±6 cm'si) silinir.
  2. Ceket kol ağzı halkası (ön kol/el ağırlıklı en geniş sınır halkası) bulunur.
  3. Halkadan bilek derisine doğru içe/geriye giden iki bantlı bir huni eklenir: dışta koyu lacivert astar
     (LINING_FRAC), içte beyaz gömlek manşeti; iç halka derinin INSET kadar içinde, kol ağzından DEPTH geride.
     Kol ağzından bakan her bakış ya deriye ya huniye çarpar: arka plan görünmez. Yüzler dışarı (ele) bakar.
  4. Ağırlıklar: dış halka = ceket kol ağzı köşesinin ağırlıkları (birlikte hareket eder, ayrılmaz), iç halka =
     en yakın bilek derisi köşesinin ağırlıkları (deriyle birlikte, deride gömülü kalır), orta halka ikisinin
     ortalaması; en çok 4 kemik, toplam 1.
  5. Renkler dokunun boş bir köşesine iki düz yama olarak boyanır (BaseColor, Normal düz, MetallicSmoothness
     ceketinki); huni köşeleri yamaların ortasına eşlenir.
Üçgen bütçesi: silinen gömlek halkası eklenen huniden fazladır (LOD0 ≤ 25.000, LOD1 ≤ 10.000 korunur).

Kadın: elbise kol ağzı (r ≈ 27 mm) ile bilek derisi (r ≈ 23 mm) arasında halka biçiminde boşluk var ve kolun
derisi kol ağzının 2 cm gerisinde bitiyor (Faz 4: örtülü deri silindi); eğik bakışta boşluktan arka plan
görünüyordu. Gömlek yok: kol ağzından deriye tek bant koyu bordo astar (elbise renginin LINING_SCALE'i),
iç halka kol ağzının DEPTH_F gerisinde derinin içinde; iç halka ağırlıkları çarpılan deri üçgeninin
köşelerinden ağırlık merkezine göre (derinin içinde kalır). LOD1'de bütçe için (9.977 + 56 > 10.000) üstün
gövde kısmı (yalnız gövde kemiklerine bağlı, sınırlardan uzak) biçim korumalı ayrıştırmayla (decimate) aşım +
FREE_MARGIN üçgen azaltılır; yüzey sapması < MAX_DEV (LOD1 uzak plan, fark görünmez).
Ardından .blend kaydedilir, iki FBX shoulder_weights.py / c3_finalize.py ile aynı ayarlarla yeniden yazılır ve
<Ad>_report.json üçgen sayıları güncellenir.
"""
import json
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
DRY = "--dry" in argv
P = "mixamorig:"
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
RIG = bpy.data.objects["Armature"]
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
TEXDIR = os.path.join(ROOT, "Assets", "Characters", NAME, "Textures")

DEPTH = 0.03          # iç halka, kol ağzı köşesinin bu kadar gerisinde (ön kol ekseni boyunca)
# iç halka derinin bu kadar içinde. Erkek LOD1 derisi kaba: bükülünce iç halka 4 mm'de yer yer dışarı çıkıyordu
# (kol ağzında birkaç piksel boşluk); 12 mm'de kapandı.
INSET = {"male": {"LOD0": 0.004, "LOD1": 0.012}, "female": {"LOD0": 0.004, "LOD1": 0.004}}
# Erkek LOD1: güçlü bilek dönüşünde huni bandı yer yer kendi üstüne katlanıyor, katlanan üçgen arka yüz olarak
# ayıklanınca tek piksellik delik kalıyordu; bantların arka yüzleri de eklenir (bütçede yer var).
BACKFACES = {("male", "LOD1")}
LINING_FRAC = 0.5     # kol ağzından deriye yolun bu kadarı astar (koyu), kalanı gömlek manşeti (beyaz)
SHIRT_LUM = 0.5       # dokuda bu parlaklığın üstü gömlek
DEPTH_F = 0.012       # kadın: deri kol ağzının ~2 cm gerisinde bitiyor; iç halka derinin üzerinde kalsın
BUDGET = {"LOD0": 25000, "LOD1": 10000}
FREE_MARGIN = 4
MAX_DEV = 0.002       # gövde azaltmada en büyük yüzey sapması (m)
from sleeve_patches import PATCH_LINING, PATCH_SHIRT  # noqa: E402  (doku yamaları, UV birimi)


def lod_objects(lod):
    c = bpy.data.collections[NAME + "_" + lod]
    outfit = [o for o in c.objects if o.type == 'MESH' and o.name.startswith("Outfit")][0]
    body = [o for o in c.objects if o.type == 'MESH' and o.name.startswith("Body")][0]
    return outfit, body


def base_image(obj):
    for n in obj.data.materials[0].node_tree.nodes:
        if n.type == 'TEX_IMAGE' and n.image and "BaseColor" in n.image.name:
            return n.image
    raise RuntimeError("BaseColor yok: " + obj.name)


def tex_path(obj, kind):
    img = base_image(obj)
    return os.path.join(TEXDIR, os.path.basename(img.filepath).replace("BaseColor", kind))


def arm_axis(side):
    fa = RIG.data.bones[P + side + "ForeArm"]
    hd = RIG.data.bones[P + side + "Hand"]
    E = Vector(RIG.matrix_world @ fa.head_local)
    Wr = Vector(RIG.matrix_world @ hd.head_local)
    ax = (Wr - E)
    L = ax.length
    return E, Wr, ax / L, L


def arm_groups(obj, side):
    return {g.index for g in obj.vertex_groups
            if g.name.startswith(P + side + "ForeArm") or g.name.startswith(P + side + "Hand")
            or g.name == P + side + "ForeArmTwist" or g.name.endswith(side + "ForeArmTwist")}


def weights_of(v, dl, gname):
    return {gname[g]: w for g, w in v[dl].items() if w > 1e-5}


def norm4(d):
    top = sorted(((w, n) for n, w in d.items() if w > 1e-4), reverse=True)[:4]
    t = sum(w for w, _ in top)
    return {n: w / t for w, n in top}


def ordered_loop(edges):
    adj = {}
    for e in edges:
        a, b = e.verts
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    start = next(iter(adj))
    loop, prev, cur = [start], None, start
    while True:
        nxt = [v for v in adj[cur] if v is not prev]
        if not nxt or nxt[0] is start:
            break
        prev, cur = cur, nxt[0]
        loop.append(cur)
        if len(loop) > len(adj):
            break
    return loop


def boundary_loops(bm, keep):
    edges = [e for e in bm.edges if e.is_boundary and all(keep(v) for v in e.verts)]
    vs = {v for e in edges for v in e.verts}
    comps, seen = [], set()
    for v0 in vs:
        if v0 in seen:
            continue
        comp, st = set(), [v0]
        while st:
            v = st.pop()
            if v in comp:
                continue
            comp.add(v)
            st += [o for e in v.link_edges if e in edges for o in e.verts if o is not v]
        seen |= comp
        comps.append([e for e in edges if e.verts[0] in comp])
    return comps


def paint_patches(obj, lod_tag):
    """Yamalar sistem Python'unda (PIL) boyanır: sleeve_patches.py."""
    import subprocess
    args = [tex_path(obj, k) for k in ("BaseColor", "Normal", "MetallicSmoothness")]
    subprocess.run([os.environ.get("PYTHON", "python3"), os.path.join(HERE, "sleeve_patches.py")] + args + [WHO],
                   check=True)
    base_image(obj).reload()


def line(obj, body, lod):
    mw = obj.matrix_world
    img = base_image(obj)
    iw, ih = img.size
    px = np.array(img.pixels[:], np.float32).reshape(ih, iw, 4)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    dl = bm.verts.layers.deform.active
    gname = {g.index: g.name for g in obj.vertex_groups}
    gidx = {g.name: g.index for g in obj.vertex_groups}

    # deri: bilek çevresi (ön kol/el ağırlıklı yüzler)
    bbm = bmesh.new()
    bbm.from_mesh(body.data)
    bbm.verts.ensure_lookup_table()
    bbm.faces.ensure_lookup_table()
    bdl = bbm.verts.layers.deform.active
    bgname = {g.index: g.name for g in body.vertex_groups}
    stats = {}
    for side in ("Right", "Left"):
        E, Wr, ax, L = arm_axis(side)
        ag = arm_groups(obj, side)
        bag = arm_groups(body, side)

        def armw(v, layer=dl, groups=ag):
            return sum(w for g, w in v[layer].items() if g in groups)

        def near(p):
            d = p - E
            s = d.dot(ax)
            return (L - 0.06 < s < L + 0.08) and (d - s * ax).length < 0.07

        # 1. gömlek halkası
        dead = []
        for f in bm.faces:
            if not all(armw(v) > 0.5 for v in f.verts):
                continue
            c = mw @ f.calc_center_median()
            if not near(c):
                continue
            u = sum(lp[uvl].uv[0] for lp in f.loops) / len(f.loops)
            v = sum(lp[uvl].uv[1] for lp in f.loops) / len(f.loops)
            col = px[min(ih - 1, max(0, int(v * ih))), min(iw - 1, max(0, int(u * iw))), :3]
            if WHO == "male" and col.mean() > SHIRT_LUM:
                dead.append(f)
        tris_dead = sum(len(f.verts) - 2 for f in dead)
        bmesh.ops.delete(bm, geom=dead, context='FACES')
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bm.verts.ensure_lookup_table()

        # 2. kol ağzı: ön kol/el ağırlıklı, bileğe yakın sınır halkalarının en genişi (düğmeler küçük halkalar)
        best, best_r = None, 0.0
        for comp in boundary_loops(bm, lambda v: armw(v) > 0.5 and near(mw @ v.co)):
            loop = ordered_loop(comp)
            if len(loop) < 12:
                continue
            pts = [mw @ v.co for v in loop]
            O = sum(pts, Vector()) / len(pts)
            r = sum(((p - O) - (p - O).dot(ax) * ax).length for p in pts) / len(pts)
            if r > best_r:
                best, best_r = loop, r
        assert best is not None, (obj.name, side, "kol ağzı bulunamadı")
        loop = best
        n = len(loop)
        M = [mw @ v.co for v in loop]
        O = sum(M, Vector()) / n

        # 3. deri yüzeyi (bilek): ön kol/el ağırlıklı deri üçgenleri
        skin_faces = [f for f in bbm.faces if all(armw(v, bdl, bag) > 0.5 for v in f.verts)]
        verts = [body.matrix_world @ v.co for v in bbm.verts]
        polys = [[v.index for v in f.verts] for f in skin_faces]
        bvh = BVHTree.FromPolygons(verts, polys)

        depth = DEPTH_F if WHO == "female" else DEPTH
        C, Cw = [], []
        for m in M:
            a = (m - O).dot(ax)
            o = O + a * ax - depth * ax
            u = (m - O) - (m - O).dot(ax) * ax
            u.normalize()
            hit, nrm, fi, dist = bvh.ray_cast(o, u, 0.08)
            if hit is None:
                hit, nrm, fi, dist = bvh.find_nearest(m - depth * ax)
                assert hit is not None
            c = hit - INSET[WHO][lod] * u
            C.append(c)
            if WHO == "female":
                C_w = bary_weights(polys[fi], verts, hit, bbm, bdl, bgname)
            else:
                C_w = norm4(weights_of(bbm.verts[nearest_vertex(polys[fi], verts, hit)], bdl, bgname))
            Cw.append(C_w)
        Aw = [norm4(weights_of(v, dl, gname)) for v in loop]
        B = [M[i] + LINING_FRAC * (C[i] - M[i]) for i in range(n)]
        Bw = []
        for i in range(n):
            d = {}
            for src in (Aw[i], Cw[i]):
                for k, w in src.items():
                    d[k] = d.get(k, 0.0) + 0.5 * w
            Bw.append(norm4(d))

        inv = mw.inverted()

        def add_ring(points, wts):
            out = []
            for p, wd in zip(points, wts):
                v = bm.verts.new(inv @ p)
                for k, w in wd.items():
                    if k not in gidx:
                        g = obj.vertex_groups.new(name=k)
                        gidx[k] = g.index
                        gname[g.index] = k
                    v[dl][gidx[k]] = w
                out.append(v)
            return out

        if WHO == "female":
            bands = ((add_ring(M, Aw), add_ring(C, Cw), PATCH_LINING, False),)
        else:
            rA, rB, rC = add_ring(M, Aw), add_ring(B, Bw), add_ring(C, Cw)
            # orta halka iki bantta ortak (ayrı kopya halkalar arasında piksel çatlağı kalabilir); renkler köşe
            # başına UV ile ayrılır
            bands = [(rA, rB, PATCH_LINING, False), (rB, rC, PATCH_SHIRT, False)]
            if (WHO, lod) in BACKFACES:
                sA, sB, sC = add_ring(M, Aw), add_ring(B, Bw), add_ring(C, Cw)
                bands += [(sA, sB, PATCH_LINING, True), (sB, sC, PATCH_SHIRT, True)]
        mat = 0

        def uv_center(p):
            return ((p[0] + p[2]) / 2, (p[1] + p[3]) / 2)

        added = 0
        for (r0, r1, patch, back) in bands:
            cu = uv_center(patch)
            for i in range(n):
                j = (i + 1) % n
                quad = [r0[i], r0[j], r1[j], r1[i]]
                f = bm.faces.new(quad)
                f.material_index = mat
                f.normal_update()
                # yüz ele (dışarı, +ax) bakmalı: kol ağzından içeri bakan görür
                if ((mw.to_3x3() @ f.normal).dot(ax) < 0) != back:
                    f.normal_flip()
                for lp in f.loops:
                    lp[uvl].uv = cu   # düz renk yamasının ortası (mipmap kenarından uzak)
                f.smooth = False
                added += 2
        stats[side] = dict(mouth=n, shirt_tris_deleted=tris_dead, tris_added=added,
                           mouth_r=round(best_r, 4), depth=depth)
    bm.to_mesh(obj.data)
    bm.free()
    bbm.free()
    obj.data.update()
    return stats


def nearest_vertex(poly, verts, hit):
    return min(poly, key=lambda i: (verts[i] - hit).length)


def bary_weights(poly, verts, hit, bbm, bdl, bgname):
    """Çarpılan deri çokgeninin köşe ağırlıkları, isabet noktasının ağırlık merkezi katsayılarıyla."""
    from mathutils.interpolate import poly_3d_calc
    co = [verts[i] for i in poly]
    fac = poly_3d_calc(co, hit)
    d = {}
    for i, f in zip(poly, fac):
        for k, w in weights_of(bbm.verts[i], bdl, bgname).items():
            d[k] = d.get(k, 0.0) + f * w
    return norm4(d)


def tri_count(o):
    return sum(len(p.vertices) - 2 for p in o.data.polygons)


def lod_tris(lod):
    c = bpy.data.collections[NAME + "_" + lod]
    return sum(tri_count(o) for o in c.objects if o.type == 'MESH')


def free_torso(outfit, n):
    """Bütçe için üstün gövde kısmından n üçgen azalt: yalnız gövde kemiklerine (Hips/Spine*) bağlı, sınır kenarına
    değmeyen yüzler (kollar, yaka, kol ağzı dışarıda); biçim korumalı edge-collapse (quadric; UV ve ağırlıklar
    aradeğerlenir). En büyük yüzey sapması yazdırılır ve MAX_DEV ile sınırlanır."""
    gi = {g.index: g.name for g in outfit.vertex_groups}
    torso = {P + b for b in ("Hips", "Spine", "Spine1", "Spine2")}
    mw = outfit.matrix_world

    def torso_only(v):
        return sum(g.weight for g in v.groups if gi[g.group] in torso) > 0.99

    import bmesh as _bm
    b = _bm.new()
    b.from_mesh(outfit.data)
    edge_v = {v.index for e in b.edges if e.is_boundary for v in e.verts}
    b.free()
    orig = [mw @ v.co for v in outfit.data.vertices]
    sel = []
    for p in outfit.data.polygons:
        vs = [outfit.data.vertices[i] for i in p.vertices]
        if all(torso_only(v) and v.index not in edge_v for v in vs):
            sel.append(p.index)
    st = sum(len(outfit.data.polygons[i].vertices) - 2 for i in sel)
    assert st > 10 * n, ("gövde seçimi küçük", st, n)
    bpy.ops.object.select_all(action='DESELECT')
    outfit.select_set(True)
    bpy.context.view_layer.objects.active = outfit
    before = tri_count(outfit)
    keep = outfit.data.copy()

    def attempt(ratio):
        old = outfit.data
        outfit.data = keep.copy()
        if old is not keep:
            bpy.data.meshes.remove(old)
        for p in outfit.data.polygons:
            p.select = p.index in sel
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_mode(type='FACE')
        bpy.ops.mesh.decimate(ratio=ratio, use_symmetry=False)
        bpy.ops.object.mode_set(mode='OBJECT')
        return before - tri_count(outfit)

    lo, hi = 0.8, 1.0          # oran ↔ azalan üçgen: ikili arama, n ≤ azalan ≤ n + 6
    for _ in range(20):
        mid = 0.5 * (lo + hi)
        r = attempt(mid)
        if r < n:
            hi = mid
        elif r > n + 6:
            lo = mid
        else:
            break
    assert n <= r <= n + 6, (r, n)
    name = keep.name
    bpy.data.meshes.remove(keep)
    outfit.data.name = name
    # aradeğerlenmiş ağırlıklar: en çok 4 etki, toplam 1
    for v in outfit.data.vertices:
        gs = sorted(((g.weight, g.group) for g in v.groups if g.weight > 1e-4), reverse=True)
        if len(gs) > 4 or abs(sum(w for w, _ in gs) - 1) > 1e-3:
            top = gs[:4]
            t = sum(w for w, _ in top)
            for g in list(v.groups):
                outfit.vertex_groups[g.group].remove([v.index])
            for w, gidx in top:
                outfit.vertex_groups[gidx].add([v.index], w / t, 'REPLACE')
    verts = [mw @ v.co for v in outfit.data.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in outfit.data.polygons])
    dev = max((tree.find_nearest(p)[3] or 0.0) for p in orig)
    print("GÖVDE", outfit.name, "seçili %d üçgen, %d üçgen azaldı, en büyük sapma %.2f mm"
          % (st, before - tri_count(outfit), dev * 1000))
    assert dev < MAX_DEV, dev


for lod in ("LOD0", "LOD1"):
    outfit, body = lod_objects(lod)
    before = tri_count(outfit)
    st = line(outfit, body, lod)
    print("ASTAR", lod, outfit.name, "üçgen %d -> %d" % (before, tri_count(outfit)), st)
    over = lod_tris(lod) - BUDGET[lod]
    if over > 0:
        free_torso(outfit, over + FREE_MARGIN)
    if not DRY:
        paint_patches(outfit, lod)

# en çok 4 etki
for lod in ("LOD0", "LOD1"):
    o, _ = lod_objects(lod)
    nmax = max(sum(1 for g in v.groups if g.weight > 1e-4) for v in o.data.vertices)
    assert nmax <= 4, (o.name, nmax)

totals = {}
for lod in ("LOD0", "LOD1"):
    c = bpy.data.collections[NAME + "_" + lod]
    totals[lod] = sum(tri_count(o) for o in c.objects if o.type == 'MESH')
print("TOPLAM ÜÇGEN", totals)
assert totals["LOD0"] <= 25000 and totals["LOD1"] <= 10000, totals

if DRY:
    out = os.environ.get("ASTAR_BLEND")
    if out:
        bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, copy=True)
        print("KOPYA", out)
    sys.exit(0)

bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath, compress=True, relative_remap=True)

rp = os.path.join(os.path.dirname(bpy.data.filepath), NAME + "_report.json")
if os.path.exists(rp):
    rep = json.load(open(rp))
    for lod in ("LOD0", "LOD1"):
        c = bpy.data.collections[NAME + "_" + lod]
        rep["lods"][lod]["tris"] = totals[lod]
        for o in c.objects:
            key = o.name[:-5] if o.name.endswith("_LOD1") else o.name
            if o.type == 'MESH' and key in rep["lods"][lod]["meshes"]:
                rep["lods"][lod]["meshes"][key]["tris"] = tri_count(o)
    with open(rp, "w") as f:
        json.dump(rep, f, indent=1, ensure_ascii=False)


def export(lod, objs):
    """c3_finalize.export / shoulder_weights.export ile aynı: iki LOD dosyasında da aynı nesne adları."""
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
    path = os.path.join(ROOT, "Assets", "Characters", NAME, "%s_%s.fbx" % (NAME, lod))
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


def lod_meshes(lod):
    c = bpy.data.collections[NAME + "_" + lod]
    return [o for o in c.objects if o.type == 'MESH' and o.vertex_groups]


export("LOD0", lod_meshes("LOD0"))
export("LOD1", lod_meshes("LOD1"))
