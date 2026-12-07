"""Geometri yardımcıları: köşe silme (şekil anahtarlarını koruyarak), ağırlık işlemleri, şekil aktarımı."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector


def coords(obj, key=None):
    me = obj.data
    n = len(me.vertices)
    a = np.empty(n * 3)
    if key is None:
        me.vertices.foreach_get("co", a)
    else:
        me.shape_keys.key_blocks[key].data.foreach_get("co", a)
    return a.reshape(-1, 3)


def world_coords(obj):
    c = coords(obj)
    m = np.array(obj.matrix_world)
    return c @ m[:3, :3].T + m[:3, 3]


def weights_matrix(obj, group_names):
    """(n_verts, len(group_names)) ağırlık matrisi."""
    idx = {obj.vertex_groups[g].index: i for i, g in enumerate(group_names) if g in obj.vertex_groups}
    W = np.zeros((len(obj.data.vertices), len(group_names)))
    for v in obj.data.vertices:
        for g in v.groups:
            j = idx.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return W


def group_sum(obj, predicate):
    """İsmi predicate'e uyan tüm köşe gruplarının ağırlık toplamı (köşe başına)."""
    ids = {g.index for g in obj.vertex_groups if predicate(g.name)}
    s = np.zeros(len(obj.data.vertices))
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in ids:
                s[v.index] += g.weight
    return s


def delete_verts(obj, mask):
    """mask=True olan köşeleri sil (şekil anahtarları korunur)."""
    if not mask.any():
        return
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.nonzero(mask)[0]], context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()


def delete_faces(obj, face_mask):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(face_mask)[0]], context='FACES_ONLY')
    # yalnız kalan köşe/kenarları temizle
    loose_v = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()


def set_active(obj):
    bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def separate_faces(obj, face_mask, new_name):
    """face_mask=True olan yüzleri yeni nesneye ayırır (şekil anahtarları ve gruplar korunur)."""
    set_active(obj)
    for p in obj.data.polygons:
        p.select = bool(face_mask[p.index])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.object.mode_set(mode='OBJECT')
    for p in obj.data.polygons:
        p.select = bool(face_mask[p.index])
    before = set(bpy.data.objects)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    new = [o for o in bpy.data.objects if o not in before][0]
    new.name = new_name
    new.data.name = new_name
    return new


def join(target, others):
    set_active(target)
    for o in others:
        o.select_set(True)
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.join()
    return target


def merge_vertex_group(obj, src, dst):
    if src not in obj.vertex_groups:
        return
    gs = obj.vertex_groups[src]
    gd = obj.vertex_groups.get(dst) or obj.vertex_groups.new(name=dst)
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group == gs.index and g.weight > 0:
                gd.add([v.index], g.weight, 'ADD')
    obj.vertex_groups.remove(gs)


def clean_weights(obj, bone_names, limit=4):
    """Kemik olmayan grupları sil, en fazla `limit` ağırlık, normalize."""
    for name in [g.name for g in obj.vertex_groups if g.name not in bone_names]:
        obj.vertex_groups.remove(obj.vertex_groups[name])
    set_active(obj)
    if not obj.vertex_groups:
        return
    bpy.ops.object.vertex_group_clean(group_select_mode='ALL', limit=0.001, keep_single=True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=limit)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    # boş kalan grupları kaldır
    used = set()
    for v in obj.data.vertices:
        for g in v.groups:
            if g.weight > 0:
                used.add(g.group)
    for name in [g.name for g in obj.vertex_groups if g.index not in used]:
        obj.vertex_groups.remove(obj.vertex_groups[name])


def max_influences(obj):
    return max((sum(1 for g in v.groups if g.weight > 0) for v in obj.data.vertices), default=0)


def unweighted_count(obj):
    return sum(1 for v in obj.data.vertices if not any(g.weight > 0 for g in v.groups))


def tri_count(obj):
    return sum(len(p.vertices) - 2 for p in obj.data.polygons)


def transfer_shape_keys(src, dst, names, falloff=4.0):
    """src'deki şekil anahtarlarını Surface Deform ile dst'ye aktarır (topolojiler farklı olabilir)."""
    set_active(dst)
    if dst.data.shape_keys is None:
        dst.shape_key_add(name="Basis", from_mix=False)
    for k in src.data.shape_keys.key_blocks:
        k.value = 0.0
    src_mods = [(m, m.show_viewport) for m in src.modifiers]
    for m, _ in src_mods:
        m.show_viewport = False
    dst_mods = [(m, m.show_viewport) for m in dst.modifiers]
    for m, _ in dst_mods:
        m.show_viewport = False
    mod = dst.modifiers.new("SDtmp", 'SURFACE_DEFORM')
    mod.target = src
    mod.falloff = falloff
    with bpy.context.temp_override(object=dst, active_object=dst):
        bpy.ops.object.surfacedeform_bind(modifier=mod.name)
    if not mod.is_bound:
        raise RuntimeError("Surface Deform bağlanamadı: %s -> %s" % (src.name, dst.name))
    base = coords(dst)
    dg = bpy.context.evaluated_depsgraph_get()
    for name in names:
        for k in src.data.shape_keys.key_blocks:
            k.value = 1.0 if k.name == name else 0.0
        dg.update()
        ev = dst.evaluated_get(dg)
        n = len(ev.data.vertices)
        c = np.empty(n * 3)
        ev.data.vertices.foreach_get("co", c)
        sk = dst.data.shape_keys.key_blocks.get(name) or dst.shape_key_add(name=name, from_mix=False)
        c = c.reshape(-1, 3)
        # Surface Deform çok küçük gürültü üretebilir; 0.05 mm altını sıfırla
        d = c - base
        d[np.linalg.norm(d, axis=1) < 5e-5] = 0
        sk.data.foreach_set("co", (base + d).ravel())
    for k in src.data.shape_keys.key_blocks:
        k.value = 0.0
    dst.modifiers.remove(mod)
    for m, s in src_mods:
        m.show_viewport = s
    for m, s in dst_mods:
        m.show_viewport = s


def convex_cap(points_xy, z, name, flip_down=True):
    """XY düzleminde dışbükey zarf poligonu (aşağı bakan kapak)."""
    from mathutils.geometry import convex_hull_2d
    pts = [Vector((p[0], p[1])) for p in points_xy]
    hull = convex_hull_2d(pts)
    verts = [(pts[i].x, pts[i].y, z) for i in hull]
    me = bpy.data.meshes.new(name)
    face = list(range(len(verts)))
    if flip_down:
        face = face[::-1]
    me.from_pydata(verts, [], [face])
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def transfer_shape_keys_nearest(src, dst, names):
    """dst köşelerini src yüzeyindeki en yakın noktaya (barisentrik) bağlar ve src şekillerini taşır.

    dst, src'nin seyreltilmiş bir kopyası olduğunda (köşeler src yüzeyinde) Surface Deform'dan
    güvenilirdir: kapalı dudak / üst-alt diş gibi birbirine çok yakın yüzeyler karışmaz.
    """
    from mathutils.bvhtree import BVHTree
    from mathutils.interpolate import poly_3d_calc
    sme = src.data
    bm = bmesh.new()
    bm.from_mesh(sme)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    tris = [[v.index for v in f.verts] for f in bm.faces]
    bvh = BVHTree.FromBMesh(bm)
    base_src = coords(src, sme.shape_keys.key_blocks[0].name)
    dco = coords(dst)
    idx = np.zeros((len(dco), 3), int)
    wts = np.zeros((len(dco), 3))
    for i, p in enumerate(dco):
        loc, nor, fi, dist = bvh.find_nearest(Vector(p))
        t = tris[fi]
        w = poly_3d_calc([Vector(base_src[j]) for j in t], loc)
        idx[i] = t
        wts[i] = w
    bm.free()
    if dst.data.shape_keys is None:
        dst.shape_key_add(name="Basis", from_mix=False)
    for name in names:
        delta_src = coords(src, name) - base_src
        d = (delta_src[idx] * wts[:, :, None]).sum(axis=1)
        sk = dst.data.shape_keys.key_blocks.get(name) or dst.shape_key_add(name=name, from_mix=False)
        sk.data.foreach_set("co", (dco + d).ravel())


def hidden_under(skin, covers, max_dist=0.06, protect=None, inner_dist=0.012, erode=1, only=None):
    """Kıyafetin altında kalan deri köşeleri: normal yönünde atılan ışın bir örtüye çarpıyorsa gizli.
    Kenarlarda boşluk kalmasın diye maske bir halka aşındırılır."""
    from mathutils.bvhtree import BVHTree
    bms = []
    for o in covers:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.transform(o.matrix_world)
        bms.append(bm)
    trees = [BVHTree.FromBMesh(b) for b in bms]
    me = skin.data
    mw = skin.matrix_world
    n = len(me.vertices)
    hit = np.zeros(n, bool)      # normal yönünde örtü var (örtülü)
    poke = np.zeros(n, bool)     # deri örtünün dışına taşmış (örtü hemen arkada)
    for v in me.vertices:
        if only is not None and not only[v.index]:
            continue
        p = mw @ v.co
        d = (mw.to_3x3() @ v.normal).normalized()
        for t in trees:
            loc, nor, idx, dist = t.ray_cast(p + d * 0.0005, d, max_dist)
            if loc is not None:
                hit[v.index] = True
            if inner_dist > 0:
                loc, nor, idx, dist = t.ray_cast(p - d * 0.0005, -d, inner_dist)
                if loc is not None:
                    poke[v.index] = True
    for b in bms:
        b.free()
    # aşındır: örtülü bölgenin kenarında `erode` halka pay bırak (kenarda boşluk görünmesin)
    cur = hit.copy()
    for _ in range(erode):
        keep_nb = np.zeros(n, bool)
        for e in me.edges:
            a, b = e.vertices
            if not cur[a]:
                keep_nb[b] = True
            if not cur[b]:
                keep_nb[a] = True
        cur = cur & ~keep_nb
    # taşan deri payla korunmaz
    out = cur | poke
    if protect is not None:
        out &= ~protect
    return out
