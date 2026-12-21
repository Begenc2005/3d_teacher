"""Faz 6a — kumaş yüzeyini pürüzsüzleştirme (hacim, siluet ve dokuyu değiştirmeden).

Kadın elbisesi (Outfit) LOD0'da ~2.500 üçgenlik bir ağ; LOD0 bütçesinde (25.000) yer kalmadığı için alt bölme
(subdivision) uygulanamıyor. Telefonda iki kusur görünüyordu:
  1. Göğüs tepesi sivri: göğüs ucundaki köşeler (değerlik 4) komşularının ortalamasından ~13 mm dışarıda; kumaşın
     üstünden meme ucu gibi bir tepe noktası belli oluyor.
  2. Gövdede küçük tepecikler/çukurlar ve köşeli gölge: köşe normalleri düşük çözünürlüklü ağın yüzlerinden
     hesaplanıyor.

Çözüm iki adımlı:
  relax(obj, rig, spec)   yalnız gövde bölgesinde (ağırlığın neredeyse tamamı Hips/Spine*: kollar, omuzlar, boyun
                          ve kenarlar hariç) normal yönünde Taubin yumuşatma (λ/μ; hacmi korur, yüksek frekanslı
                          tümsekleri giderir). Köşeler yalnız kendi normali boyunca taşınır: UV ve doku yerinde kalır.
  smooth_normals(obj, spec)  köşe normallerini komşularıyla ortalayan (alan ağırlıklı) yumuşak özel normaller;
                          geometri değişmez. Açısı 'crease_deg' üstündeki kenarlar (yaka katı, etek ucu) karışmaz.
Ayarlar: teacher_spec.SURFACE_SMOOTH.
"""
import bmesh
import numpy as np

import teacher_spec as S

P = S.BONE_PREFIX
TORSO = {P + n for n in ("Hips", "Spine", "Spine1", "Spine2")}


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _topology(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    nbrs = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    boundary = np.array([v.is_boundary for v in bm.verts])
    bm.free()
    return nbrs, boundary


def region_weights(obj, spec, rig):
    """Gövde bölgesi ağırlığı (0..1): Hips/Spine* deri ağırlıklarının toplamına göre, kalça ekleminin üstünde
    (etek kıvrımları değişmez); kenar köşeleri ve komşuları 0."""
    gname = {g.index: g.name for g in obj.vertex_groups}
    n = len(obj.data.vertices)
    torso = np.zeros(n)
    for v in obj.data.vertices:
        torso[v.index] = sum(g.weight for g in v.groups if gname.get(g.group) in TORSO)
    w = _smoothstep(spec["torso_lo"], spec["torso_hi"], torso)
    hz = (rig.matrix_world @ rig.data.bones[P + "Hips"].head_local).z
    zw = (_world(obj))[:, 2]
    w *= _smoothstep(hz + spec["hip_fade"][0], hz + spec["hip_fade"][1], zw)
    nbrs, boundary = _topology(obj)
    fixed = boundary.copy()
    for _ in range(spec["edge_rings"]):
        grow = fixed.copy()
        for i in np.nonzero(fixed)[0]:
            grow[nbrs[i]] = True
        fixed = grow
    w[fixed] = 0.0
    return w, nbrs


def _world(obj):
    co = _coords(obj)
    mw = np.array(obj.matrix_world)
    return co @ mw[:3, :3].T + mw[:3, 3]


def apex_weights(obj, w, spec):
    """Göğüs tepesi bölgesi: her yanda gövde bölgesindeki en öndeki köşe (Blender: önü -Y) çevresinde
    'apex_radius' yarıçaplı yumuşak ağırlık. Tepeler ve ağırlık döndürülür."""
    co = _world(obj)
    out = np.zeros(len(co))
    apex = []
    for sgn in (1.0, -1.0):
        cand = np.nonzero((w > 0.5) & (sgn * co[:, 0] > 0.04))[0]
        if not len(cand):
            continue
        i = cand[np.argmin(co[cand, 1])]
        apex.append(co[i])
        r = np.linalg.norm(co - co[i], axis=1)
        out = np.maximum(out, 1.0 - _smoothstep(0.5 * spec["apex_radius"], spec["apex_radius"], r))
    return np.array(apex), out * w


def _coords(obj):
    co = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def _vertex_normals(obj, co=None):
    """Alan ağırlıklı köşe normalleri (verilen koordinatlarla)."""
    me = obj.data
    if co is None:
        co = _coords(obj)
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    fn = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
    vn = np.zeros_like(co)
    for k in range(3):
        np.add.at(vn, tri[:, k], fn)
    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)


def _laplacian(co, nbrs):
    lap = np.zeros_like(co)
    for i, nb in enumerate(nbrs):
        if nb:
            lap[i] = co[nb].mean(0) - co[i]
    return lap


def _taubin(obj, co, w, nbrs, spec, iterations):
    for _ in range(iterations):
        for f in (spec["lambda"], spec["mu"]):
            nrm = _vertex_normals(obj, co)
            lap = _laplacian(co, nbrs)
            co = co + (f * w)[:, None] * (lap * nrm).sum(1)[:, None] * nrm
    return co


def relax(obj, spec, rig):
    """Normal yönünde Taubin yumuşatma: önce bütün gövde bölgesinde (küçük tümsekler), sonra göğüs tepesi
    çevresinde ek adımlar (yuvarlak kubbe). Köşe başına taşıma (m), tepeler ve göğüs ağırlığı döndürülür."""
    w, nbrs = region_weights(obj, spec, rig)
    apex, wa = apex_weights(obj, w, spec)
    co0 = _coords(obj)
    co = _taubin(obj, co0.copy(), w, nbrs, spec, spec["iterations"])
    co = _taubin(obj, co, wa, nbrs, spec, spec["apex_iterations"])
    obj.data.vertices.foreach_set("co", co.ravel())
    obj.data.update()
    d = np.linalg.norm(co - co0, axis=1)
    print("YÜZEY %s: %d köşe bölgede, en çok %.1f mm, ortalama %.2f mm" %
          (obj.name, int((w > 0).sum()), 1000 * d.max(), 1000 * d[w > 0].mean()))
    print("YÜZEY %s: göğüs tepeleri %s" % (obj.name, [tuple(round(float(x), 3) for x in a) for a in apex]))
    return d, apex, wa


def smooth_normals(obj, spec, region=None):
    """Yumuşak özel normaller: köşe normali komşu normalleriyle 'normal_iterations' kez ortalanır; açısı
    'crease_deg'den büyük komşular katılmaz. Bölge dışında da uygulanır (kollar dahil; geometri değişmez),
    yalnız kenar köşelerinde kendi normali kalır. region (köşe maskesi) verilirse yalnız o köşelerin normali
    yenilenir, diğer köşelerin mevcut özel normalleri aynen kalır (Faz 8a1: yalnız taşınan bölge)."""
    nbrs, boundary = _topology(obj)
    vn = _vertex_normals(obj)
    cos_lim = np.cos(np.radians(spec["crease_deg"]))
    n = vn.copy()
    for _ in range(spec["normal_iterations"]):
        acc = n.copy()
        for i, nb in enumerate(nbrs):
            if boundary[i] or not nb:
                continue
            m = vn[nb] @ vn[i] > cos_lim
            if m.any():
                acc[i] = n[i] + spec["normal_blend"] * n[nb][m].mean(0)
        n = acc / np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
    # köşe başına sapma sınırı (yaka katı gibi tek köşeli kıvrımlarda normal fazla dönmesin)
    lim = np.radians(spec["normal_max_deg"])
    ang = np.arccos(np.clip((n * vn).sum(1), -1, 1))
    over = ang > lim
    if over.any():
        t = (lim / ang[over])[:, None]
        m = (1 - t) * vn[over] + t * n[over]
        n[over] = m / np.linalg.norm(m, axis=1, keepdims=True)
    me = obj.data
    if region is not None:
        cur = np.array([tuple(c.vector) for c in me.corner_normals])
        lv = np.empty(len(me.loops), np.int64)
        me.loops.foreach_get("vertex_index", lv)
        ln = np.where(region[lv][:, None], n[lv], cur)
        me.normals_split_custom_set([tuple(x) for x in ln])
        me.update()
        n = np.where(region[:, None], n, vn)
    else:
        for p in me.polygons:
            p.use_smooth = True
        me.normals_split_custom_set_from_vertices([tuple(x) for x in n])
        me.update()
    ang = np.degrees(np.arccos(np.clip((n * vn).sum(1), -1, 1)))
    print("NORMAL %s: yumuşak özel normaller, sapma ortalama %.1f°, en çok %.1f°" % (obj.name, ang.mean(), ang.max()))
