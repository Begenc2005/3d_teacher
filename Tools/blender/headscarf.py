"""Türkmen başörtüsü (ýaglyk) ve gümüş küpeler. Prosedürel; bu depoda üretildi (CC0).

Biçim: başı ve saçı örten, ensede düğümlenen başörtüsü. Çene ve boyun AÇIK: kumaş yüzü yalnızca alında ve
yanlarda çerçeveler, kulak önünden (ya da kulak üstünden) enseye iner. Stil parametreleri
Tools/blender/scarves/<id>.json (teacher_spec.SCARF; TEACHER_SCARF=s1|s2|s3):

  boundary  kumaş kenarı, baş merkezinden (O) [azimut, yükseklik açısı, yaslanma] noktaları (0..180 yarısı;
            sağ taraf aynası). Arkadaki en alçak nokta: düğümün altında kalan sivri uç (Ş1/Ş3) ya da düğüm (Ş2).
  pole      kapak meridyenlerinin toplandığı tepe yönü (kapak bir disktir: kenar halkası -> tepe).
  hull      kumaşın "asıldığı" dışbükey zarfa giren bölgeler: baş (tüm 28 yüz şekli), ense, sırt üstü, omuz üstü.

Yüzey: her yönde yarıçap = max(deri + clear, zarf + offset) + saç hacmi; kenarda deriye yaslanır (yaslanma);
düğüm çevresinde kumaş enseye toplanır ve düğümden yayılan gerilme kıvrımları oluşur. Kalınlık THICK
(ince kumaş), kenar ince kıvrık. UV: kenar boyunca şerit (nakış) + diskin açı korumalı, gerçek ölçekli açılımı.
Motifler geometride değil dokuda.

Kemikler (iki karakterde aynı): Scarf_Knot (ebeveyn Neck), Scarf_Tail{L,R}{1,2} (ebeveyn Spine2): baş dönüp
eğilince uçlar sırtla birlikte kalır. Kapak ağırlıkları baştan enseye/sırta yumuşak geçişle en yakın
deri/kıyafet köşelerinden kopyalanır.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import geo_utils as G
import teacher_spec as S

P = S.BONE_PREFIX
CFG = S.SCARF
THICK = 0.0018          # kumaş kalınlığı (ince ipek/yün karışımı)
NB_RING = int(CFG.get("ring", 96))   # kenar halkasındaki köşe sayısı
NSIG = 17               # kenardan tepeye halka sayısı
INNER_RINGS = 4         # iç yüz (kalınlık) yalnızca kenardan bu kadar halka: içerisi zaten görünmez
ARM_KEYS = ("Shoulder", "Arm")
ARM_SCALE = 0.35        # omuz/kol kemiklerinin kumaşa etkisi (kol kalkınca kumaş gerilmesin)


def _bone_head(rig, name):
    return rig.matrix_world @ rig.data.bones[name].head_local


def _frame(rig):
    le = _bone_head(rig, P + "LeftEye")
    re = _bone_head(rig, P + "RightEye")
    hb = _bone_head(rig, P + "Head")
    eye = (le + re) / 2
    O = Vector((0.0, hb.y + 0.02, eye.z - 0.005))
    return O, eye, hb


def _smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _sph(az, el):
    """Azimut/yükseklik (derece) -> birim yön. Azimut 0 = ön (-Y), + = karakterin solu (+X)."""
    a, e = math.radians(az), math.radians(el)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def _azel(d):
    return math.degrees(math.atan2(d.x, -d.y)), math.degrees(math.asin(max(-1.0, min(1.0, d.z))))


def _slerp(a, b, t):
    om = math.acos(max(-1.0, min(1.0, a.dot(b))))
    if om < 1e-6:
        return a.copy()
    s = math.sin(om)
    return (a * (math.sin((1 - t) * om) / s) + b * (math.sin(t * om) / s)).normalized()


def _bvh_from_points_meshes(objs_with_coords, zmin=-1e9):
    """[(bpy mesh nesnesi, (n,3) dünya koordinatı)] -> BVH (topoloji nesneden, konumlar verilen).
    Yalnızca tüm köşeleri z > zmin olan yüzler alınır."""
    bm = bmesh.new()
    for obj, co in objs_with_coords:
        keep = co[:, 2] > zmin
        vs = {}
        for p in obj.data.polygons:
            idx = list(p.vertices)
            if not keep[idx].all():
                continue
            for i in idx:
                if i not in vs:
                    vs[i] = bm.verts.new(Vector(co[i]))
            try:
                bm.faces.new([vs[i] for i in idx])
            except ValueError:
                pass
    bm.normal_update()      # yeni yüzlerin normali hesaplanmadan find_nearest normali sıfır döner
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def _hull_tree(points):
    bm = bmesh.new()
    for c in points:
        bm.verts.new(Vector(c))
    bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


class _Shape:
    """O merkezli yön -> kumaş yarıçapı. hull: kumaşın asıldığı dışbükey zarf; body: deri/kıyafet (tüm şekiller)."""

    def __init__(self, O, hull, body):
        self.O, self.hull, self.body = O, hull, body

    def r_hull(self, d):
        loc, nor, idx, dist = self.hull.ray_cast(self.O, d, 2.0)
        return dist if loc is not None else None

    def r_body(self, d, far):
        """O'dan d yönünde, far içinde kalan en dıştaki deri/kıyafet noktası."""
        loc, nor, idx, dist = self.body.ray_cast(self.O + d * far, -d, far)
        return far - dist if loc is not None else 0.0


def _catmull_closed(pts, n_per):
    """Kapalı Catmull-Rom (merkezcil) eğri; pts (k,m) -> yoğun noktalar."""
    k = len(pts)
    out = []
    for i in range(k):
        p0, p1, p2, p3 = pts[(i - 1) % k], pts[i], pts[(i + 1) % k], pts[(i + 2) % k]

        def tj(ti, a, b):
            return ti + max(np.linalg.norm(b[:3] - a[:3]), 1e-6) ** 0.5
        t0 = 0.0
        t1 = tj(t0, p0, p1)
        t2 = tj(t1, p1, p2)
        t3 = tj(t2, p2, p3)
        for t in np.linspace(t1, t2, n_per, endpoint=False):
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    return np.array(out)


def _boundary(cfg):
    """Yapılandırmadaki yarım kenar -> kapalı halka kontrol noktaları [x, y, z, yaslanma]. İlk nokta arkadaki
    uç (az 180; şerit dikişi burada), sonra sağ taraf arkadan öne, ön (az 0), sol taraf önden arkaya."""
    half = sorted(cfg["boundary"], key=lambda r: r[0])
    back = half[-1] if half[-1][0] >= 180 else None
    side = [r for r in half if 0 < r[0] < 180]
    front = [r for r in half if r[0] <= 0]
    order = ([back] if back else []) + [(-a, e, h) for a, e, h in reversed(side)] + front + side
    return [np.array(list(_sph(a, e)) + [h]) for a, e, h in order]


def _build_cap(skin, rig, outfit, extra_hull, extra_body):
    cfg = CFG
    O, eye, hb = _frame(rig)
    nb = _bone_head(rig, P + "Neck")
    sh_x = abs(_bone_head(rig, P + "LeftArm").x)
    hc = cfg["hull"]
    # ---- deri koordinatları (tüm şekiller): zarf ve gövde BVH
    kb = skin.data.shape_keys.key_blocks
    mw = np.array(skin.matrix_world)
    shape_cos = [G.coords(skin, k.name) @ mw[:3, :3].T + mw[:3, 3] for k in kb]
    base = shape_cos[0]
    oco = G.world_coords(outfit)
    # zarf: baş (boyun kemiğinin 4 cm üstünden yukarısı), ense (arka yarı), sırt üstü / omuz üstü (kıyafet)
    head_reg = base[:, 2] > nb.z + 0.04
    pts = [c[head_reg] for c in shape_cos]
    if hc.get("neck_back"):
        pts.append(base[(base[:, 2] > nb.z - 0.06) & (base[:, 1] > nb.y + 0.005) & (np.abs(base[:, 0]) < 0.06)])
    if hc.get("upper_back"):
        pts.append(oco[(oco[:, 2] > nb.z - 0.20) & (oco[:, 1] > nb.y + 0.03) & (np.abs(oco[:, 0]) < 0.085)])
    if hc.get("shoulders"):
        # omuz üstü ve köprücük kemiği önü (boynun önü hariç: |x| > 6 cm)
        pts.append(oco[(oco[:, 2] > nb.z - 0.13) & (np.abs(oco[:, 0]) < sh_x * 1.0) & (oco[:, 1] > nb.y - 0.03)])
        pts.append(base[(base[:, 2] > nb.z - 0.10) & (np.abs(base[:, 0]) < sh_x * 0.85) & (base[:, 1] > nb.y - 0.01)])
    for o in extra_hull:
        pts.append(G.world_coords(o))
    hull = _hull_tree(np.concatenate(pts))
    pairs = [(skin, c) for c in shape_cos] + [(outfit, oco)] + [(o, G.world_coords(o)) for o in extra_body]
    body = _bvh_from_points_meshes(pairs, zmin=nb.z - 0.35)
    SH = _Shape(O, hull, body)
    clear, offset, eclear = cfg["clear"], cfg["offset"], cfg["edge_clear"]
    knot_d = _sph(180, cfg["knot"]["el"])
    occ_d = _sph(180, 2)

    def radius(d, edge, hug):
        rh = SH.r_hull(d)
        rb = SH.r_body(d, far=(rh + 0.02) if rh is not None else 0.6)
        if rh is None:
            rh = rb
        r = max(rb + clear, rh + offset)
        # saç hacmi: tepede ince, artkafada (örgü/topuz) biraz daha
        up = _smoothstep(-0.1, 0.7, d.z)
        ang_occ = math.acos(max(-1, min(1, d.dot(occ_d))))
        vol = cfg["vol_top"] * up + cfg["vol_back"] * math.exp(-(ang_occ / 0.75) ** 2)
        # yanlarda (kulak üstü) kumaş hafif bol: şakaktan kulak altına "çadır", yanağa yapışmaz
        az, el = _azel(d)
        vol += cfg.get("vol_side", 0.0) * math.exp(-((abs(az) - 85) / 30) ** 2) * math.exp(-((el + 5) / 30) ** 2)
        # hafif, düzensiz kumaş dalgası (kusursuz CG kubbesi görünmesin)
        vol += 0.0015 * math.sin(7.0 * d.x + 2.0 * d.z + 0.3) * math.sin(5.0 * d.y - 3.0 * d.z + 1.1)
        r += vol * (1 - edge)
        # düğüme toplanma: düğümün üstünde ve yanlarında kumaş enseye çekilir (altındaki uç serbest sarkar)
        ang_k = math.acos(max(-1, min(1, d.dot(knot_d))))
        above = _smoothstep(-0.12, 0.10, d.z - knot_d.z)
        g = cfg["gather"] * math.exp(-(ang_k / 0.45) ** 2) * above
        r = (1 - g) * r + g * max(rb + clear + 0.004, min(r, rb + 0.018))
        # kenar deriye yaslanır (yaslanma = 0: serbest sarkan kenar)
        w = hug * edge
        r = (1 - w) * r + w * max(rb + eclear, min(r, rb + eclear + 0.004))
        return r, rb

    # ---- kenar halkası: kontrol noktaları -> yoğun eğri -> 3B yay uzunluğuyla eşit örnekleme
    ctrl = _boundary(cfg)
    dense = _catmull_closed(ctrl, 40)
    D3, HG = [], []
    for row in dense:
        d = Vector(row[:3]).normalized()
        r, _ = radius(d, 1.0, float(np.clip(row[3], 0, 1)))
        D3.append(np.array(O + d * r))
        HG.append(float(np.clip(row[3], 0, 1)))
    D3 = np.array(D3)
    seg = np.linalg.norm(np.roll(D3, -1, 0) - D3, axis=1)
    L = np.concatenate([[0], np.cumsum(seg)])
    edge_len = float(L[-1])
    tgt = np.linspace(0, edge_len, NB_RING, endpoint=False)
    ring_dirs, ring_hug = [], []
    dd = np.array([row[:3] for row in dense])
    dd = np.vstack([dd, dd[:1]])
    hh = np.concatenate([HG, HG[:1]])
    for t in tgt:
        k = np.searchsorted(L, t, side="right") - 1
        f = (t - L[k]) / max(L[k + 1] - L[k], 1e-9)
        ring_dirs.append(Vector(dd[k] * (1 - f) + dd[k + 1] * f).normalized())
        ring_hug.append(hh[k] * (1 - f) + hh[k + 1] * f)
    pole = _sph(*cfg["pole"])

    # ---- meridyenler: kenardan tepeye (slerp), yay uzunluğuyla örnekleme; 1. halka şerit genişliğinde
    band_m = S.SCARF_UV["band_m"]
    fine = np.linspace(0, 0.93, 140)
    grid = np.zeros((NB_RING, NSIG, 3))
    rbody = np.zeros((NB_RING, NSIG))
    dirs = np.zeros((NB_RING, NSIG, 3))
    de = np.zeros((NB_RING, NSIG))    # meridyen boyunca kenardan uzaklık (m)
    for i, (d0, hug) in enumerate(zip(ring_dirs, ring_hug)):
        P3, RB, DD = [], [], []
        acc = 0.0
        prev = None
        for t in fine:
            d = _slerp(d0, pole, t)
            # kenardan uzaklık (m) yaklaşık: önceki noktaya göre birikimli
            edge = math.exp(-(acc / 0.012) ** 2) if prev is not None else 1.0
            r, rb = radius(d, edge, hug)
            p = np.array(O + d * r)
            if prev is not None:
                acc += float(np.linalg.norm(p - prev))
            prev = p
            P3.append(p)
            RB.append(rb)
            DD.append(np.array(d))
        P3 = np.array(P3)
        sg = np.linalg.norm(np.diff(P3, axis=0), axis=1)
        Lm = np.concatenate([[0], np.cumsum(sg)])
        tg = np.concatenate([[0.0], band_m + (Lm[-1] - band_m) * (np.linspace(0, 1, NSIG - 1) ** 1.1)])
        for k in range(3):
            grid[i, :, k] = np.interp(tg, Lm, P3[:, k])
            dirs[i, :, k] = np.interp(tg, Lm, np.array(DD)[:, k])
        rbody[i] = np.interp(tg, Lm, RB)
        de[i] = tg
    pole_r, _ = radius(_slerp(ring_dirs[0], pole, 1.0), 0.0, 0.0)
    pole_p = np.array(O + pole * pole_r)

    # ---- yumuşatma (halka + meridyen), deriden içeri girmeden; kenar halkası sabit
    Ov = np.array(O)
    dn = dirs / np.linalg.norm(dirs, axis=2, keepdims=True)
    for _ in range(8):
        nbm = (np.roll(grid, 1, 0) + np.roll(grid, -1, 0)) * 0.5
        nbs = grid.copy()
        nbs[:, 1:-1] = (grid[:, :-2] + grid[:, 2:]) * 0.5
        nbs[:, -1] = (grid[:, -2] + pole_p) * 0.5
        new = 0.5 * grid + 0.25 * nbm + 0.25 * nbs
        new[:, 0] = 0.6 * grid[:, 0] + 0.4 * nbm[:, 0]
        r = np.einsum("ijk,ijk->ij", new - Ov, dn)
        new += dn * np.maximum(0.0, rbody + cfg["clear"] * 0.8 - r)[..., None]
        grid = new
    # ---- kumaş ayrıntısı: düğümden yayılan gerilme kıvrımları + kenarda ince kıvrık (rulo) kenar
    kp = np.array(O + knot_d * radius(knot_d, 0.0, 0.0)[0])
    fc = cfg["folds"]
    dr = cfg.get("drape", {"amp": 0.0, "count": 0})
    br = cfg.get("brim")
    zref = _bone_head(rig, P + "Neck").z + 0.07
    tside = np.array([1.0, 0.0, 0.0])
    tup = np.cross(np.array(knot_d), tside)
    for i in range(NB_RING):
        for j in range(NSIG):
            p = grid[i, j]
            v = p - kp
            dist = float(np.linalg.norm(v))
            ang = math.atan2(float(v @ tup), float(v @ tside))
            fall = _smoothstep(0.015, 0.05, dist) * math.exp(-((dist - 0.07) / fc.get("reach", 0.09)) ** 2)
            fold = fc["amp"] * math.sin(fc["count"] * ang) * fall
            # tepe ve yüz kenarı gergin (kıvrım yok)
            fold *= _smoothstep(0, fc.get("edge_rings", 4), j) * (1 - _smoothstep(0.55, 0.85, float(dn[i, j] @ np.array(pole))))
            # sarkan kumaşta (kafatası tabanının altı) dikey dökümlü kıvrımlar
            hang = _smoothstep(0.0, 0.10, float(zref - p[2])) * _smoothstep(-1, 3, j)
            drape = dr["amp"] * hang * math.sin(2 * math.pi * dr["count"] * i / NB_RING + 0.9 * math.sin(3.0 * p[2]))
            rim = -0.0025 * math.exp(-(j / 0.6) ** 2)
            # alında katlanmış kenar: kenarın hemen arkasında hafif kabarık kat, onun arkasında yumuşak çukur
            brim = 0.0
            if br:
                fw = math.exp(-(abs(_azel(Vector(ring_dirs[i]))[0]) / br["az"]) ** 4)
                e = float(de[i, j])
                brim = br["amp"] * fw * (0.6 * math.exp(-((e - 0.6 * br["w"]) / (0.3 * br["w"])) ** 2)
                                         - math.exp(-((e - br["w"]) / (0.25 * br["w"])) ** 2))
            grid[i, j] += dn[i, j] * (fold + drape + rim + brim)
    # ---- son geçiş: yüzeye dik uzaklık (alında ışın teğete yakın: radyal kontrol yetmez). İtme köşe köşe
    # yapıldığından kenar kırışabilir: itme ve hafif yumuşatma dönüşümlü (gevşetme), son adım itme.
    need = THICK + 0.5 * cfg["clear"]

    def push():
        for i in range(NB_RING):
            for j in range(NSIG):
                grid[i, j] = np.array(_clear_point(Vector(grid[i, j]), body, O, need))
    for it in range(4):
        push()
        if it < 3:
            ring_avg = (np.roll(grid, 1, 0) + np.roll(grid, -1, 0)) * 0.5
            mer = grid.copy()
            mer[:, 1:-1] = (grid[:, :-2] + grid[:, 2:]) * 0.5
            mer[:, 0] = grid[:, 0]
            grid = 0.6 * grid + 0.25 * ring_avg + 0.15 * mer
    push()
    # ---- mesh (kenar halkası i, kenardan tepeye j; son halka tepe köşesine yelpaze)
    verts = [tuple(v) for v in grid.reshape(-1, 3)] + [tuple(pole_p)]
    ip = len(verts) - 1
    faces = []
    for i in range(NB_RING):
        i2 = (i + 1) % NB_RING
        for j in range(NSIG - 1):
            faces.append([i * NSIG + j, i2 * NSIG + j, i2 * NSIG + j + 1, i * NSIG + j + 1])
        faces.append([i * NSIG + NSIG - 1, i2 * NSIG + NSIG - 1, ip])
    me = bpy.data.meshes.new("Headscarf")
    me.from_pydata(verts, [], faces)
    me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - O) < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Headscarf", me)
    bpy.context.scene.collection.objects.link(obj)
    for poly in me.polygons:
        poly.use_smooth = True
    _scarf_uv(obj, grid)
    obj["edge_len"] = edge_len
    obj["knot"] = tuple(kp)
    print("başörtüsü %s: kenar %.2f m, köşe %d" % (cfg["id"], edge_len, len(verts)))
    return obj, body, Vector(kp)


def _scarf_uv(obj, grid):
    """Kenar şeridi (halka 0 -> 1): u = kenar boyunca yay uzunluğu (0..1), v şerit içinde (1 -> band_v0).
    Geri kalan disk (halka 1 -> tepe): dikişsiz açı korumalı açılım + gerilme en aza, gerçek ölçek
    (S.SCARF_UV): desen her yerde eşit ölçekli."""
    cfg = S.SCARF_UV
    me = obj.data
    nr, ns = grid.shape[0], grid.shape[1]

    def ij(v):
        return divmod(v, ns) if v < nr * ns else (None, ns)    # tepe köşesi: j = ns
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        (ia, ja), (ib, jb) = ij(e.verts[0].index), ij(e.verts[1].index)
        if ja == jb == 1:
            e.seam = True                                   # şerit / gövde ayrımı
        if ia is not None and ib is not None and ia == ib == 0 and min(ja, jb) == 0 and max(ja, jb) == 1:
            e.seam = True                                   # şerit halkasının dikişi (arka uç)
    for f in bm.faces:
        f.select = min(ij(v.index)[1] for v in f.verts) >= 1
    bm.to_mesh(me)
    bm.free()
    G.set_active(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.uv.unwrap(method='CONFORMAL', margin=0.0)
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.minimize_stretch(iterations=400)
    bpy.ops.object.mode_set(mode='OBJECT')
    uvl = me.uv_layers.active.data
    body = [p for p in me.polygons if min(ij(v)[1] for v in p.vertices) >= 1]
    a3 = sum(p.area for p in body)
    a2 = 0.0
    for p in body:
        uv = np.array([uvl[li].uv for li in p.loop_indices])
        x, y = uv[:, 0], uv[:, 1]
        a2 += 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
    m_per_uv = math.sqrt(a3 / max(a2, 1e-12))
    loops = [li for p in body for li in p.loop_indices]
    pts = np.array([uvl[li].uv for li in loops]) * m_per_uv
    best = None
    for ang in np.radians(np.arange(0, 180, 3)):
        c, s_ = math.cos(ang), math.sin(ang)
        r = pts @ np.array([[c, -s_], [s_, c]]).T
        ext = r.max(0) - r.min(0)
        sc = min(0.98 / (ext[0] * cfg["u_per_m"]), (cfg["band_v0"] - 0.02) / (ext[1] * cfg["v_per_m"]))
        if best is None or sc > best[0]:
            best = (sc, ang, ext)
    c, s_ = math.cos(best[1]), math.sin(best[1])
    r = pts @ np.array([[c, -s_], [s_, c]]).T
    r -= r.min(0)
    su, sv = cfg["u_per_m"], cfg["v_per_m"]
    fit = min(1.0, best[0])
    if fit < 1.0:
        print("başörtüsü UV: ada sığmadı, desen %%%.0f büyük" % ((1 / fit - 1) * 100))
    uvn = np.stack([0.01 + r[:, 0] * su * fit, 0.01 + r[:, 1] * sv * fit], 1)
    for li, uv in zip(loops, uvn):
        uvl[li].uv = tuple(uv)
    ring = {}
    for j in (0, 1):
        pj = grid[:, j]
        sgl = np.linalg.norm(np.roll(pj, -1, axis=0) - pj, axis=1)
        ring[j] = np.concatenate([[0.0], np.cumsum(sgl)]) / sgl.sum()
    for p in me.polygons:
        if min(ij(v)[1] for v in p.vertices) >= 1:
            continue
        iv = [ij(v)[0] for v in p.vertices]
        wrap = max(iv) - min(iv) > 1
        for li, v in zip(p.loop_indices, p.vertices):
            i, j = ij(v)
            k = i + nr if (wrap and i == 0) else i
            uvl[li].uv = (float(ring[j][k]), 1.0 - (1.0 - cfg["band_v0"]) * j - 0.001)
    print("başörtüsü UV: ada %.2f x %.2f m, ölçek %.2f" % (best[2][0], best[2][1], fit))


def _knot_mesh(knot, scale):
    """Ensedeki düğüm (iki ucun bağı): ortada sıkı sarılmış boğum + iki yana-aşağı açılan kumaş lopları.
    Üç elips kabuk tek nesnede (birbirine gömülü; ince kumaş düğümünün siluetini verir)."""
    bm = bmesh.new()

    def blob(c, size, tilt, seg=(14, 9), squeeze=0.0):
        g = bmesh.ops.create_uvsphere(bm, u_segments=seg[0], v_segments=seg[1], radius=1.0)
        R = Matrix.Rotation(tilt, 3, 'Y')
        for v in g["verts"]:
            n = v.co.normalized()
            # kumaş kıvrımı: lopun ucunda hafif basıklık ve çizgi
            k = 1.0 - squeeze * math.exp(-(n.z / 0.35) ** 2) * abs(n.x)
            p = Vector((n.x * size[0], n.y * size[1] * k, n.z * size[2] * k))
            v.co = R @ p + c
    blob(Vector((0, 0.003, 0)), (0.011, 0.010, 0.012), 0.0)                      # boğum
    for sx in (1, -1):
        blob(Vector((sx * 0.017, 0.0, -0.004)), (0.016, 0.0085, 0.010), sx * 0.45, squeeze=0.25)
    for v in bm.verts:
        v.co *= scale
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new("ScarfKnot")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("ScarfKnot", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = knot
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = (0.5 + c.x * S.SCARF_UV["u_per_m"], 0.5 + c.z * S.SCARF_UV["v_per_m"])
    return obj


def _back_profile(objs):
    pts = np.concatenate([G.world_coords(o) for o in objs])
    pts = pts[np.abs(pts[:, 0]) < 0.08]

    def back_y(z, x=0.0):
        s = (np.abs(pts[:, 2] - z) < 0.012) & (np.abs(pts[:, 0] - x) < 0.03)
        return pts[s][:, 1].max() if s.any() else None
    return back_y


def _tail(start, side, back_y, length, w0, w1, seg=14, across=7):
    """Kumaş ucu: hafif U kesitli şerit, sırt yüzeyinin dışında, ucu çapraz kesik, hafif burulmuş."""
    sx = 1 if side == "L" else -1
    verts, faces, uv = [], [], []
    for k in range(seg + 1):
        t = k / seg
        cut = 0.0
        z0 = start.z - length * t
        xc = start.x + sx * (0.006 + 0.045 * t)          # uçlar aşağı doğru ayrışır
        by = back_y(z0, xc)
        yc = max(start.y + 0.006 * t, (by if by is not None else start.y) + 0.012)
        # başörtüsünün köşesi: önce genişler, sonra sivri uca daralır (kurdele değil)
        w = (w0 + (w1 - w0) * _smoothstep(0.0, 0.55, t)) * (1.0 - 0.9 * _smoothstep(0.55, 1.0, t))
        xc += sx * 0.35 * (w1 - w) * _smoothstep(0.55, 1.0, t)     # uç dış kenara kayar
        twist = sx * 0.30 * t
        for j in range(across):
            s = j / (across - 1) - 0.5
            x = s * w
            depth = 0.16 * w * (1 - (2 * s) ** 2)
            ripple = 0.003 * math.sin(2 * math.pi * (s * 1.5 + t * 0.8)) * t
            xr = x * math.cos(twist)
            yr = -depth * 0.5 + x * math.sin(twist) * 0.4 + ripple
            z = z0 - (cut * (s + 0.5) * sx if k == seg else 0)
            verts.append((xc + xr, yc + yr, z))
            uv.append((j / (across - 1), t))
        if k:
            a = (k - 1) * across
            for j in range(across - 1):
                faces.append([a + j, a + j + 1, a + across + j + 1, a + across + j])
    me = bpy.data.meshes.new("ScarfTail" + side)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        for li in p.loop_indices:
            a, b = uv[me.loops[li].vertex_index]
            # uçlar desen alanını paylaşır (UV örtüşmesi serbest: pişirme yok), gerçek ölçek
            uvl.data[li].uv = (0.10 + w1 * S.SCARF_UV["u_per_m"] * a + (0.30 if side == "R" else 0.0),
                               0.12 + length * S.SCARF_UV["v_per_m"] * b)
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.normal_update()
        if f.normal.y < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("ScarfTail" + side, me)
    bpy.context.scene.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True
    return obj, seg, across


def _tail_start(knot, side):
    """Uçlar düğümün altından/arkasından çıkar (düğüm en dışta kalır)."""
    sx = 1 if side == "L" else -1
    return knot + Vector((sx * 0.010, -0.006, -0.014))


def add_scarf_bones(rig, head_obj):
    """EDIT modunda çağrılır. İki karakterde aynı kemik adları ve hiyerarşi. Kadında konumlar
    başörtüsü nesnesine yazılan düğüm noktasından, erkekte (ağırlıksız) baş geometrisinden."""
    eb = rig.data.edit_bones
    nb = _bone_head(rig, P + "Neck")
    scarf = bpy.data.objects.get("Headscarf")
    if scarf is not None and "knot" in scarf:
        knot = Vector(scarf["knot"])
        length = float(scarf.get("tail_len", 0.24))
    else:
        co = G.world_coords(head_obj)
        sel = (np.abs(co[:, 0]) < 0.02) & (np.abs(co[:, 2] - (nb.z + 0.06)) < 0.015)
        yb = co[sel][:, 1].max() if sel.any() else nb.y + 0.07
        knot = Vector((0.0, yb + 0.02, nb.z + 0.06))
        length = 0.24
    inv = rig.matrix_world.inverted()

    def mk(name, h, t, parent):
        b = eb.get(name) or eb.new(name)
        b.head = inv @ h
        b.tail = inv @ t
        b.roll = 0
        b.parent = eb[parent]
        b.use_connect = False
        b.use_deform = True
        return b

    mk("Scarf_Knot", knot, knot + Vector((0, 0.03, 0)), P + "Neck")
    for side, sx in (("L", 1), ("R", -1)):
        a = _tail_start(knot, side)
        b = a + Vector((sx * 0.011, 0.004, -length * 0.5))
        c = b + Vector((sx * 0.011, 0.002, -length * 0.5))
        mk("Scarf_Tail%s1" % side, a, b, P + "Spine2")
        mk("Scarf_Tail%s2" % side, b, c, "Scarf_Tail%s1" % side)


def _bulge_over_protrusions(cap, skin, O, need=THICK + 0.0015, R=0.015, iters=6):
    """Kumaş ızgarası seyrek (kenar halkası ~1 cm): kulak kepçesi gibi sivri çıkıntılar köşeler arasından kumaş
    yüzeyine taşabilir (Ş2'de kulak memesinin üstü kumaş kenarına değiyordu). Kumaşın altında kalan her deri
    köşesi (tüm yüz şekillerinde) için baş merkezinden köşeye giden ışın kumaşı köşenin need ötesinden önce
    kesiyorsa, çevredeki kumaş köşeleri radyal olarak yumuşak bir düşüşle (R) dışa itilir."""
    from mathutils.kdtree import KDTree
    kb = skin.data.shape_keys.key_blocks
    mw = np.array(skin.matrix_world)
    pts = np.concatenate([G.coords(skin, k.name) @ mw[:3, :3].T + mw[:3, 3] for k in kb])
    pts = pts[pts[:, 2] > O.z - 0.09]
    cmw, cinv = cap.matrix_world, cap.matrix_world.inverted()
    total = 0
    for _ in range(iters):
        cw = G.world_coords(cap)
        tree = _bvh_from_points_meshes([(cap, cw)])
        push = np.zeros(len(cw))
        kd = KDTree(len(cw))
        for i, c in enumerate(cw):
            kd.insert(Vector(c), i)
        kd.balance()
        hits = 0
        for p in pts:
            pv = Vector(p)
            dvec = pv - O
            L = dvec.length
            if tree.find_nearest(pv, need + 0.01)[0] is None:
                continue
            loc, nor, idx, dist = tree.ray_cast(O, dvec / L, L + need)
            if loc is None:
                continue
            delta = L + need - dist
            if delta <= 0:
                continue
            hits += 1
            near = kd.find_range(loc, R)
            fs = [(1.0 - (dd / R) ** 2) ** 2 for (_, _, dd) in near]
            fmax = max(fs, default=1.0)
            for (co, i, dd), f in zip(near, fs):          # en yakın köşe tam delta: yüz ortası da kalkar
                push[i] = max(push[i], delta * f / max(fmax, 0.3))
        if not hits:
            break
        for i in np.nonzero(push > 1e-6)[0]:
            v = cap.data.vertices[int(i)]
            pw = cmw @ v.co
            v.co = cinv @ (pw + (pw - O).normalized() * float(push[i]))
        total += hits
    print("başörtüsü: çıkıntı üstünde dışa itilen kumaş (deri köşesi sayısı, toplam):", total)


def _radial(p, O):
    """Baş merkezinden (boyun/omuz hizasında yatay) dışa doğru birim yön."""
    r = p - O
    if p.z < O.z - 0.06:
        r.z = 0.0
    return r.normalized() if r.length > 1e-6 else Vector((0, 0, 1))


def _clear_point(p, tree, O, need):
    """p'yi deri/kıyafet yüzeyinin en az need dışına taşır. İki ölçüt:
    1) en yakın yüzün normali yönünde (alında ışın teğete yakın olduğunda gerekli); yalnızca normali dışa bakan
       yüzler: kulak gibi ince kabuklarda en yakın yüz başa bakan arka yüz olabilir, ona göre itmek noktayı
       kulağın İÇİNE çekerdi (Ş2'de kulak memesinin üstü kumaştan taşıyordu);
    2) radyal: aynı radyal doğrultudaki en dış yüzeyin (kulak kepçesi dahil) en az need dışında."""
    rad = _radial(p, O)
    loc, nor, idx, dist = tree.find_nearest(p, need + 0.03)
    if loc is not None and nor.dot(rad) >= 0.2:
        h = (p - loc).dot(nor)
        if h < need:
            p = p + nor * (need - h)
    far = 0.03
    loc, nor, idx, dist = tree.ray_cast(p + rad * far, -rad, far + need)
    if loc is not None and nor.dot(rad) > 0.0:
        h = dist - far                                   # p'nin en dış yüzeyden radyal yüksekliği
        if h < need:
            p = loc + rad * need
    return p


def _push_out(obj, tree, need):
    """Nesnenin köşelerini en yakın gövde yüzeyinden en az need uzaklığa iter (normal yönünde)."""
    mw = obj.matrix_world
    inv = mw.inverted()
    for v in obj.data.vertices:
        p = mw @ v.co
        loc, nor, idx, dist = tree.find_nearest(p, need + 0.01)
        if loc is None:
            continue
        h = (p - loc).dot(nor)
        if h < need:
            v.co = inv @ (p + nor * (need - h))


def _nearest_weights(sources, co):
    """En yakın 8 kaynak köşesinin ters kare uzaklıkla ağırlıklı kemik ağırlıkları -> (W, kemik adları).
    Omuz/kol kemikleri ARM_SCALE ile zayıflatılır, ön kol ve el hariç."""
    from mathutils.kdtree import KDTree
    allco, allw = [], []
    for src in sources:
        sco = G.world_coords(src)
        names = {g.index: g.name for g in src.vertex_groups
                 if g.name.startswith(P) and not any(k in g.name for k in ("ForeArm", "Hand"))}
        for v in src.data.vertices:
            w = {names[g.group]: g.weight * (ARM_SCALE if any(k in names[g.group] for k in ARM_KEYS) else 1.0)
                 for g in v.groups if g.group in names and g.weight > 0}
            if w:
                allco.append(sco[v.index])
                allw.append(w)
    kd = KDTree(len(allco))
    for i, c in enumerate(allco):
        kd.insert(Vector(c), i)
    kd.balance()
    bones = sorted({n for w in allw for n in w})
    bi = {n: i for i, n in enumerate(bones)}
    W = np.zeros((len(co), len(bones)))
    for vi, c in enumerate(co):
        tot = 0.0
        for _, j, d in kd.find_n(Vector(c), 8):
            k = 1.0 / max(d, 1e-4) ** 2
            tot += k
            for n, w in allw[j].items():
                W[vi, bi[n]] += w * k
        W[vi] /= max(tot, 1e-9)
    return W, bones


def _copy_weights(obj, sources, grid_shape=None, below=None):
    """En yakın deri/kıyafet köşelerinin ağırlıkları. below=(z, kaynaklar): z'nin altındaki kumaş (sırta
    sarkan uç, omuza inen şal) yalnızca bu kaynaklardan (kıyafet) alır: yaka hangi kemikle gidiyorsa kumaş
    da onunla gider. grid_shape verilirse (halka, meridyen) ızgarasında ağırlıklar yumuşatılır."""
    co = G.world_coords(obj)
    W, bones = _nearest_weights(sources, co)
    if below is not None:
        z0, src2 = below
        W2, b2 = _nearest_weights(src2, co)
        allb = sorted(set(bones) | set(b2))
        Wa = np.zeros((len(co), len(allb)))
        Wb = np.zeros((len(co), len(allb)))
        for j, n in enumerate(bones):
            Wa[:, allb.index(n)] = W[:, j]
        for j, n in enumerate(b2):
            Wb[:, allb.index(n)] = W2[:, j]
        f = np.clip((z0 + 0.01 - co[:, 2]) / 0.05, 0, 1)
        f = (f * f * (3 - 2 * f))[:, None]
        W, bones = (1 - f) * Wa + f * Wb, allb
    bi = {n: i for i, n in enumerate(bones)}
    if grid_shape is not None:
        nr, ns = grid_shape
        g = W[:nr * ns].reshape(nr, ns, -1)
        for _ in range(12):
            a = (np.roll(g, 1, 0) + np.roll(g, -1, 0)) * 0.5
            b = g.copy()
            b[:, 1:-1] = (g[:, :-2] + g[:, 2:]) * 0.5
            g = 0.4 * g + 0.3 * a + 0.3 * b
        W[:nr * ns] = g.reshape(nr * ns, -1)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for n, j in bi.items():
        vg = obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)
        for vi in np.nonzero(W[:, j] > 1e-4)[0]:
            vg.add([int(vi)], float(W[vi, j]), 'REPLACE')


# Alın/şakak saç çizgisi (baş merkezinden azimut, yükseklik açısı; sağ taraf aynası): ortada göz merkezinin
# ~6,5 cm üstü, şakakta geriye-aşağı, favoride kulak önünde biter; kulak üstü ve arkası (başörtüsü altında).
HAIRLINE = [(0, 29.0), (22, 28.0), (36, 24.0), (44, 16.0), (48.5, 4.0), (50.5, -9.0), (54, -6.0),
            (60, 22.0), (80, 24.0), (100, 14.0), (115, -12.0), (135, -40.0), (180, -50.0)]


def _hairline_el(az):
    a = np.abs(np.asarray(az, float))
    h = np.array(HAIRLINE)
    return np.interp(a, h[:, 0], h[:, 1])


def _hair_cap(skin, rig, scarf, O):
    """Başörtüsünün açık bıraktığı ön saç (ör. Ş2): saç çizgisinin (HAIRLINE) üstündeki deri (kulaklar hariç),
    başörtüsü kenarından görünen kısmı + kenarın 2 halka altı, deriden 1,5-2,5 mm dışarı alınmış ince kabuk ("Hair").
    Dokusu prosedürel (textures.haircap_part): ortadan ayrılmış, geriye taranmış koyu saç; saç çizgisi alfa
    kesimli yumuşak kenar. UV: u = azimut (ön orta 0,5), v = HAIR_V_OFF + saç çizgisinden geriye (m) * HAIR_V_PER_M.
    Üstüne _hair_cards tutam kartları eklenir (aynı nesne ve materyal)."""
    ge = skin.vertex_groups["ears"].index
    n = len(skin.data.vertices)
    we = np.zeros(n)
    for v in skin.data.vertices:
        for g in v.groups:
            if g.group == ge:
                we[v.index] = g.weight
    co = G.world_coords(skin)
    dv = co - np.array(O)
    vaz = np.degrees(np.arctan2(dv[:, 0], -dv[:, 1]))
    vel = np.degrees(np.arcsin(dv[:, 2] / np.linalg.norm(dv, axis=1)))
    hl_v = _hairline_el(vaz)
    # geometri saç çizgisinin ~1,4 cm altına kadar uzanır; görünen saç çizgisini dokunun alfa kenarı çizer
    mask = (vel > hl_v - 8.0) & (we < 0.5) & (co[:, 1] < O.y + 0.03) & (co[:, 2] > O.z - 0.06)
    faces = np.array([mask[list(p.vertices)].all() for p in skin.data.polygons])
    if not faces.any():
        return None
    G.set_active(skin)
    cap = skin.copy()
    cap.data = skin.data.copy()
    bpy.context.scene.collection.objects.link(cap)
    G.set_active(cap)
    cap.shape_key_clear()
    for m in list(cap.modifiers):
        cap.modifiers.remove(m)
    G.delete_faces(cap, ~faces)
    loose = np.ones(len(cap.data.vertices), bool)
    for p in cap.data.polygons:
        loose[list(p.vertices)] = False
    G.delete_verts(cap, loose)
    # başörtüsünün 2 halkadan daha derin altında kalan kısım silinir
    hid = G.hidden_under(cap, [scarf], max_dist=0.08, inner_dist=0.0, erode=2)
    G.delete_verts(cap, hid)
    if len(cap.data.polygons) == 0:
        bpy.data.objects.remove(cap)
        return None
    cap.name = "Hair"
    cap.data.name = "Hair"
    cco = G.world_coords(cap)
    d = cco - np.array(O)
    az = np.degrees(np.arctan2(d[:, 0], -d[:, 1]))
    el = np.degrees(np.arcsin(d[:, 2] / np.linalg.norm(d, axis=1)))
    hl_at = _hairline_el(az)
    rr = np.linalg.norm(d, axis=1)
    # saç çizgisinden uzaklık (m; altı negatif); UV'de saç çizgisinin 12 mm altına kadar yer var (yumuşak geçiş)
    back_m = np.clip(np.radians(el - hl_at) * rr, -0.0125, (S.HAIR_CARD_V0 - 0.01 - S.HAIR_V_OFF) / S.HAIR_V_PER_M)
    # kabuk: normal yönünde 1,5 mm + geriye doğru 1 mm hacim (başörtüsü kenarı ≥ 5,5 mm dışarıda)
    stree = _bvh_from_points_meshes([(scarf, G.world_coords(scarf))])
    for v in cap.data.vertices:
        p = Vector(cco[v.index])
        loc, nor, idx, dist = stree.ray_cast(p, (p - O).normalized(), 0.05)
        under = loc is not None                     # kumaşın altında kalan şerit: deriye yakın (kumaşı delmesin)
        v.co += v.normal * (0.0006 if under else 0.0015 + 0.001 * min(1.0, max(0.0, back_m[v.index]) / 0.03))
    uvl = cap.data.uv_layers[0].data
    for p in cap.data.polygons:
        for li in p.loop_indices:
            vi = cap.data.loops[li].vertex_index
            uvl[li].uv = (0.5 + az[vi] / 240.0, S.HAIR_V_OFF + back_m[vi] * S.HAIR_V_PER_M)
    mat = bpy.data.materials.new("HairCap")
    mat.use_nodes = True
    cap.data.materials.clear()
    cap.data.materials.append(mat)
    for p in cap.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    cap.vertex_groups.clear()
    cap.vertex_groups.new(name=P + "Head").add(list(range(len(cap.data.vertices))), 1.0, 'REPLACE')
    cap.modifiers.new("Armature", 'ARMATURE').object = rig
    cap.parent = rig
    print("saç kabuğu: %d yüz, saç çizgisinden en derin %.3f m" % (len(cap.data.polygons), back_m.max()))
    cards = _hair_cards(skin, scarf, O, rig, mat, cap.data.uv_layers[0].name)
    if cards is not None:
        cap = G.join(cap, [cards])
        cap.name = "Hair"
        cap.data.name = "Hair"
    return cap


def _hair_flow(az):
    """Taranma yönü (derece; 0 = saç çizgisinden dik geriye, + = ayrımdan uzağa), S.HAIR_FLOW."""
    f = np.array(S.HAIR_FLOW)
    return float(np.interp(abs(az), f[:, 0], f[:, 1]))


def _hairline_roots(spacing_m, r_head, az_max=50.5, phase=0.0):
    """Saç çizgisi (HAIRLINE, ön kısım: azimut 0..az_max) boyunca eşit yay aralıklı kök noktaları (az, el), iki yan."""
    h = [p for p in HAIRLINE if p[0] <= az_max + 1e-6]
    pts = np.array(h, float)
    seg = np.hypot(np.diff(pts[:, 0]) * np.cos(np.radians(0.5 * (pts[1:, 1] + pts[:-1, 1]))), np.diff(pts[:, 1]))
    L = np.concatenate([[0], np.cumsum(seg)])
    step = math.degrees(spacing_m / r_head)
    out = []
    t = step * (0.5 + phase)
    while t < L[-1]:
        k = min(len(seg) - 1, np.searchsorted(L, t, side="right") - 1)
        f = (t - L[k]) / max(seg[k], 1e-9)
        a, e = pts[k] + (pts[k + 1] - pts[k]) * f
        out += [(a, e), (-a, e)]
        t += step
    return out


def _hair_cards(skin, scarf, O, rig, mat, uv_name):
    """Ön saç tutam kartları (alfa kesimli, kılavuz: saç = kartlar). Kökler saç çizgisi boyunca, kartlar taranma
    yönünde (S.HAIR_FLOW: ortada ayrımdan hafif yana, şakakta geriye) başa yaslanarak ilerler ve başörtüsü
    kenarının ~9 mm altında biter. İki kat: alt kat (geniş, deriye yakın; LOD0 + LOD1) ve üst kat (dar, kökü
    saç çizgisinin biraz gerisinde, daha kabarık; yalnızca LOD0: yüz özniteliği lod0_only = 1).
    Kart: 3 köşe enine (orta sırt hafif kabarık) x 5 sıra boyuna = 16 üçgen. Kumaşın iç yüzeyinin en az
    1 mm altında kalır. UV: tutam karosu (textures.haircap_part, v >= HAIR_CARD_V0)."""
    co = G.world_coords(skin)
    stree = _bvh_from_points_meshes([(skin, co)], zmin=O.z - 0.10)
    ctree = _bvh_from_points_meshes([(scarf, G.world_coords(scarf))])
    rng = np.random.default_rng(31)

    def r_skin(d):
        loc, nor, idx, dist = stree.ray_cast(O + d * 0.25, -d, 0.25)
        return 0.25 - dist if loc is not None else None

    def r_cloth(d):
        loc, nor, idx, dist = ctree.ray_cast(O, d, 0.25)
        return dist if loc is not None else None

    r_head = 0.095
    n_t = S.HAIR_CARD_TILES
    v0, v1 = S.HAIR_CARD_V0 + 0.02, 0.98
    rows_t = (0.0, 0.18, 0.42, 0.70, 1.0)
    bm = bmesh.new()
    lod_layer = bm.faces.layers.int.new("lod0_only")
    uvl = bm.loops.layers.uv.new(uv_name)
    made = [0, 0]
    for layer, (spacing, wmin, wmax, lift_max, drop) in enumerate(((0.0055, 0.010, 0.013, 0.0012, (0.3, 1.0)),
                                                                     (0.0060, 0.006, 0.009, 0.0020, (-1.6, -0.4)))):
        for (a0, e0) in _hairline_roots(spacing, r_head, phase=0.5 * layer):
            a0 += rng.normal(0, 0.6)
            e = e0 - rng.uniform(*drop)                     # kök: saç çizgisinin biraz altı (alt kat) / gerisi (üst kat)
            a = a0
            sgn = 1.0 if a0 >= 0 else -1.0
            # yol: taranma yönünde adım adım; kumaşın altına girince ~9 mm daha
            path = [(a, e)]
            under_len, total = 0.0, 0.0
            step = 1.2
            jitter = rng.normal(0, 4.0)
            while total < 40.0 and under_len < 5.5:
                phi = math.radians(_hair_flow(a) + jitter)
                e2 = e + math.cos(phi) * step
                a2 = a + sgn * math.sin(phi) * step / max(0.2, math.cos(math.radians(e)))
                a, e = a2, e2
                path.append((a, e))
                total += step
                if r_cloth(_sph(a, e)) is not None:
                    under_len += step
            if len(path) < 4 or under_len == 0.0:
                continue
            PP = np.array(path)
            cum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(PP[:, 0]) * np.cos(np.radians(PP[1:, 1])),
                                                           np.diff(PP[:, 1])))])
            w0 = rng.uniform(wmin, wmax)
            tile = int(rng.integers(0, n_t))
            flip = rng.random() < 0.5
            verts = []
            ok = True
            for t in rows_t:
                tt = t * cum[-1]
                k = min(len(cum) - 2, np.searchsorted(cum, tt, side="right") - 1)
                f = (tt - cum[k]) / max(cum[k + 1] - cum[k], 1e-9)
                ca, ce = PP[k] + (PP[k + 1] - PP[k]) * f
                k2 = min(k + 1, len(PP) - 1)
                d = _sph(ca, ce)
                fwd = (_sph(*PP[k2]) - _sph(*PP[k])).normalized()
                side = d.cross(fwd).normalized()
                w = w0 * (0.75 + 0.5 * math.sin(math.pi * min(1.0, t * 1.4))) * (1.0 - 0.3 * t)
                lift = 0.0002 + lift_max * _smoothstep(0.0, 0.55, t)
                row = []
                for s_ in (0.0, 0.5, 1.0):
                    c = O + d * r_head
                    dd = (c + side * ((s_ - 0.5) * w) - O).normalized()
                    rs = r_skin(dd)
                    if rs is None:
                        ok = False
                        break
                    rr = rs + 0.0016 + lift + (0.0005 * t if s_ == 0.5 else 0.0)
                    rc = r_cloth(dd)
                    if rc is not None:
                        rr = min(rr, rc - THICK - 0.001)
                    rr = max(rr, rs + 0.0009)
                    su = (1.0 - s_) if flip else s_
                    row.append((bm.verts.new(O + dd * rr), ((tile + 0.02 + 0.96 * su) / n_t, v0 + t * (v1 - v0))))
                if not ok:
                    break
                verts.append(row)
            if not ok:
                continue
            for i in range(len(rows_t) - 1):
                for j in range(2):
                    quad = [verts[i][j], verts[i][j + 1], verts[i + 1][j + 1], verts[i + 1][j]]
                    f = bm.faces.new([q[0] for q in quad])
                    # normal dışarı (baş merkezinden uzağa)
                    cen = sum((q[0].co for q in quad), Vector()) / 4
                    f.normal_update()
                    if f.normal.dot(cen - O) < 0:
                        f.normal_flip()
                    for lp in f.loops:
                        lp[uvl].uv = next(q[1] for q in quad if q[0] is lp.vert)
                    f[lod_layer] = layer
                    f.smooth = True
            made[layer] += 1
    if not bm.faces:
        bm.free()
        return None
    me = bpy.data.meshes.new("HairCards")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("HairCards", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    ob.vertex_groups.new(name=P + "Head").add(list(range(len(me.vertices))), 1.0, 'REPLACE')
    ob.modifiers.new("Armature", 'ARMATURE').object = rig
    ob.parent = rig
    print("saç kartları: alt kat %d, üst kat %d (%d üçgen)" % (made[0], made[1], 2 * len(me.polygons)))
    return ob


def build(skin, rig):
    """Kadın öğretmen: başörtüsü + küpeler. skin = taban mesh (henüz ayrılmamış)."""
    cfg = CFG
    O, eye, hb = _frame(rig)
    outfit = bpy.data.objects["Outfit"]
    for name in ("hair", "Hair"):           # kadında MakeHuman saçı kullanılmaz (saç kabuğu üretilir)
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name])
    ear = _earrings(skin, rig, eye)
    cap, body_tree, knot = _build_cap(skin, rig, outfit, [ear] if cfg.get("earring_hull") else [], [ear])
    _bulge_over_protrusions(cap, skin, O)
    nbz = _bone_head(rig, P + "Neck").z
    _copy_weights(cap, [skin, outfit], grid_shape=(NB_RING, NSIG), below=(nbz - 0.02, [outfit]))

    sc = cfg["knot"]["scale"]
    knot = knot + Vector((0, 0.013 * sc, 0))
    knot_obj = _knot_mesh(knot, sc)
    knot_obj.vertex_groups.new(name="Scarf_Knot").add(list(range(len(knot_obj.data.vertices))), 1.0, 'REPLACE')
    G.set_active(knot_obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # düğüm çevresindeki kumaş da düğümle birlikte (yumuşak geçiş)
    kg = cap.vertex_groups.new(name="Scarf_Knot")
    for i, c in enumerate(G.world_coords(cap)):
        w = max(0.0, 1.0 - (Vector(c) - knot).length / 0.05) * 0.5
        if w > 0:
            kg.add([i], w, 'REPLACE')

    back_y = _back_profile([outfit, cap, knot_obj])
    tc = cfg["tails"]
    tails = []
    for side in ("L", "R"):
        ln = tc["length"] * (1.0 if side == "L" else tc.get("r_ratio", 0.85))     # uçlar eşit boyda değil
        t, seg, across = _tail(_tail_start(knot, side), side, back_y, ln, tc["w0"], tc["w1"])
        g0 = t.vertex_groups.new(name="Scarf_Knot")
        g1 = t.vertex_groups.new(name="Scarf_Tail%s1" % side)
        g2 = t.vertex_groups.new(name="Scarf_Tail%s2" % side)
        for v in t.data.vertices:
            s = (v.index // across) / seg
            wk = max(0.0, 1.0 - s / 0.15)
            w2 = max(0.0, (s - 0.45) / 0.55)
            w1 = max(0.0, 1.0 - wk - w2)
            for g, w in ((g0, wk), (g1, w1), (g2, w2)):
                if w > 0:
                    g.add([v.index], w, 'REPLACE')
        tails.append(t)
    for o in [knot_obj] + tails:
        _push_out(o, body_tree, THICK + 0.008)

    # kumaşın örttüğü deri (şekillerin hareket ettirmediği köşeler) silinir
    kb = skin.data.shape_keys.key_blocks
    base = G.coords(skin, kb[0].name)
    moved = np.zeros(len(base), bool)
    for k in kb[1:]:
        moved |= np.linalg.norm(G.coords(skin, k.name) - base, axis=1) > 1e-6
    if cfg.get("hair_visible", False):
        _hair_cap(skin, rig, cap, O)
    hid = G.hidden_under(skin, [cap], max_dist=0.035, protect=moved, inner_dist=0.0, erode=2)
    # kumaş deriden 3,5 cm'den uzaksa (serbest sarkan kenarın altı) deri kalır: aradan boyun görünür, delik
    # kenarı yarık gibi görünmesin. Kenarda 2 halka pay;
    # yalnızca baş merkezinden bakınca kumaşın ALTINDA kalan deri silinir (kenarın dışında kalan boyun/kulak
    # arkası derisi, normali kumaşa dönük olsa da görünür: delik kalmasın)
    ctree = _bvh_from_points_meshes([(cap, G.world_coords(cap))])
    sco = G.world_coords(skin)
    # kumaş kenarına 2,5 cm'den yakın deri her zaman kalır: kenar serbest sarktığında altından görünür
    from mathutils.kdtree import KDTree
    cw = G.world_coords(cap)
    kd = KDTree(NB_RING)
    for i in range(NB_RING):
        kd.insert(Vector(cw[i * NSIG]), i)
    kd.balance()
    for i in np.nonzero(hid)[0]:
        if kd.find(Vector(sco[i]))[2] < 0.025:
            hid[i] = False
    for i in np.nonzero(hid)[0]:
        p = Vector(sco[i])
        dd = p - O
        loc, nor, idx, dist = ctree.ray_cast(p, dd.normalized(), 0.035)
        if loc is None:
            hid[i] = False
    # kumaşı delip dışarı taşan deri (ör. kulak kepçesinin ucu): baş merkezinden köşeye giden ışın köşeye
    # varmadan kumaşı kesiyorsa köşe kumaşın dışındadır; altı kumaşla örtülü olduğundan silinir
    for i in np.nonzero(~hid & ~moved)[0]:
        p = Vector(sco[i])
        if ctree.find_nearest(p, 0.02)[0] is None:
            continue
        dd = p - O
        loc, nor, idx, dist = ctree.ray_cast(O, dd.normalized(), dd.length)
        if loc is not None:
            hid[i] = True
    G.delete_verts(skin, hid)
    print("başörtüsü altında silinen deri köşesi:", int(hid.sum()))

    n_cap = len(cap.data.vertices)
    for o in [cap] + tails:
        G.set_active(o)
        m = o.modifiers.new("solid", 'SOLIDIFY')
        m.thickness = THICK
        m.offset = -1.0
        m.use_rim = True
        bpy.ops.object.modifier_apply(modifier=m.name)
    # kapağın iç kabuğu yalnızca kenar şeridinde kalır (kalınlık kenardan görünür; içi baş/saçla dolu)
    assert len(cap.data.vertices) == 2 * n_cap, "solidify köşe düzeni beklenmedik"
    shell = np.zeros(2 * n_cap, bool)
    for v in range(n_cap):
        j = v % NSIG if v < NB_RING * NSIG else NSIG
        shell[n_cap + v] = j >= INNER_RINGS
    G.delete_verts(cap, shell)

    edge_len = cap["edge_len"]
    scarf = G.join(cap, [knot_obj] + tails)
    scarf.name = "Headscarf"
    scarf.data.name = "Headscarf"
    scarf["knot"] = tuple(knot)
    scarf["edge_len"] = edge_len
    scarf["tail_len"] = tc["length"]
    scarf["scarf_id"] = cfg["id"]
    scarf.modifiers.new("Armature", 'ARMATURE').object = rig
    scarf.parent = rig
    return scarf


def final_clearance(min_gap=0.0015):
    """B aşamasının sonunda (kıyafet/gövde seyreltildikten sonra) çağrılır: başörtüsü ve saç kabuğu köşelerini
    seyreltilmiş Outfit/Body/Head yüzeyinin en az min_gap dışına iter (seyreltme yüzeyi birkaç mm kaydırabilir)."""
    scarf = bpy.data.objects.get("Headscarf")
    if scarf is None:
        return
    srcs = [o for o in (bpy.data.objects.get(n) for n in ("Outfit", "Body", "Head")) if o is not None]
    trees = [_bvh_from_points_meshes([(o, G.world_coords(o))]) for o in srcs]
    moved = 0
    mw = scarf.matrix_world
    inv = mw.inverted()
    O = _frame(bpy.data.objects["Armature"])[0]
    for _ in range(2):
        for tree in trees:                      # nesne başına: yaka ile boyun arasına düşen köşe de yakalanır
            for v in scarf.data.vertices:
                p = mw @ v.co
                q = _clear_point(p, tree, O, min_gap)
                if (q - p).length > 1e-7:
                    v.co = inv @ q
                    moved += 1
    print("başörtüsü son açıklık geçişi: itilen köşe", moved)
    hair = bpy.data.objects.get("Hair")
    if hair is not None:
        _clamp_under_scarf(hair, scarf, O, trees)


def _clamp_under_scarf(hair, scarf, O, skin_trees, gap=0.0012, min_skin=0.0008):
    """Saç (kabuk + kartlar) kumaşın iç yüzeyinin en az gap altında kalır: baş merkezinden saç köşesine giden
    ışın kumaşı köşeden önce (gap payıyla) kesiyorsa köşe içeri çekilir (deriden en az min_skin dışarıda)."""
    st = _bvh_from_points_meshes([(scarf, G.world_coords(scarf))])
    mw, inv = hair.matrix_world, hair.matrix_world.inverted()
    n = 0
    for v in hair.data.vertices:
        p = mw @ v.co
        d = p - O
        L = d.length
        loc, nor, idx, dist = st.ray_cast(O, d / L, L + gap)
        if loc is None:
            continue
        target = dist - gap
        if target >= L:
            continue
        # deriye göre alt sınır (radyal en dış deri)
        floor = 0.0
        for t in skin_trees:
            l2, n2, i2, d2 = t.ray_cast(O + d / L * (L + 0.03), -d / L, 0.06)
            if l2 is not None:
                floor = max(floor, (L + 0.03 - d2) + min_skin)
        v.co = inv @ (O + d / L * max(target, floor))
        n += 1
    # kumaş kenarı (kıvrık iç yüz) saç kartının yüzünün altında kalabilir: kenar köşesinin üstündeki saç
    # köşeleri içeri çekilir (en yakın yüzey ölçütü, check_scarf ile aynı)
    from mathutils.kdtree import KDTree
    sw = G.world_coords(scarf)
    for _ in range(3):
        hw = G.world_coords(hair)
        ht = _bvh_from_points_meshes([(hair, hw)])
        kd = KDTree(len(hw))
        for i, c in enumerate(hw):
            kd.insert(Vector(c), i)
        kd.balance()
        pull = np.zeros(len(hw))
        for c in sw:
            p = Vector(c)
            loc, nor, idx, dist = ht.find_nearest(p, 0.004)
            if loc is None or nor.dot(_radial(p, O)) < 0.2:
                continue
            h = (p - loc).dot(nor)
            if h >= 0.0004:
                continue
            for (_, i, dd) in kd.find_range(loc, 0.006):
                pull[i] = max(pull[i], (0.0004 - h + 0.0004) * (1.0 - dd / 0.006))
        if not pull.any():
            break
        for i in np.nonzero(pull > 0)[0]:
            v = hair.data.vertices[int(i)]
            p = mw @ v.co
            d = (p - O)
            L = d.length
            floor = 0.0
            for t in skin_trees:
                l2, n2, i2, d2 = t.ray_cast(O + d / L * (L + 0.03), -d / L, 0.06)
                if l2 is not None:
                    floor = max(floor, (L + 0.03 - d2) + min_skin)
            v.co = inv @ (O + d / L * max(L - float(pull[i]), floor))
            n += 1
    print("saç: kumaşın altına çekilen köşe", n)
    # deriye en yakın sınırda (saç deriden en az min_skin) kalan saçın üstündeki kumaş kenarı dışa itilir
    ht = _bvh_from_points_meshes([(hair, G.world_coords(hair))])
    smw, sinv = scarf.matrix_world, scarf.matrix_world.inverted()
    m = 0
    for v in scarf.data.vertices:
        p = smw @ v.co
        loc, nor, idx, dist = ht.find_nearest(p, 0.004)
        if loc is None or nor.dot(_radial(p, O)) < 0.2:
            continue
        h = (p - loc).dot(nor)
        if h < 0.0004:
            v.co = sinv @ (p + nor * (0.0004 - h))
            m += 1
    print("başörtüsü: saçın dışına itilen kenar köşesi", m)


def _torus(bm, major, minor, center, seg=14, ring=6):
    """YZ düzleminde torus (normal = X ekseni)."""
    grid = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(ring):
            b = 2 * math.pi * j / ring
            rr = major + minor * math.cos(b)
            row.append(bm.verts.new(center + Vector((minor * math.sin(b), rr * math.cos(a), rr * math.sin(a)))))
        grid.append(row)
    for i in range(seg):
        for j in range(ring):
            bm.faces.new([grid[i][j], grid[(i + 1) % seg][j], grid[(i + 1) % seg][(j + 1) % ring], grid[i][(j + 1) % ring]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def _earrings(skin, rig, eye):
    co = G.world_coords(skin)
    objs = []
    for sx in (1, -1):
        side = (co[:, 0] * sx > 0.06) & (co[:, 2] < eye.z + 0.0) & (co[:, 2] > eye.z - 0.08) & (co[:, 1] > eye.y + 0.05)
        if not side.any():
            print("UYARI: kulak memesi bulunamadı")
            continue
        cand = co[side]
        # memenin en alt noktası
        lobe = Vector(cand[np.argmin(cand[:, 2])])
        bm = bmesh.new()
        # halka (YZ düzleminde küçük torus: memeden geçer)
        _torus(bm, major=0.0032, minor=0.0006, center=Vector((0, 0, -0.0025)))
        # damla
        drop = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=1.0)
        for v in drop["verts"]:
            v.co = Vector((v.co.x * 0.0028, v.co.y * 0.0028, v.co.z * 0.0050 - 0.0125))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.0014, radius2=0.0,
                              depth=0.006, matrix=Matrix.Translation((0, 0, -0.0070)))
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new("Earring")
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new("Earring", me)
        bpy.context.scene.collection.objects.link(o)
        o.location = lobe + Vector((sx * 0.001, 0, -0.001))
        G.set_active(o)
        bpy.ops.object.transform_apply(location=True)
        objs.append(o)
    ear = G.join(objs[0], objs[1:])
    ear.name = "Earrings"
    ear.data.name = "Earrings"
    uvl = ear.data.uv_layers.new(name="UVMap")
    for l in uvl.data:
        l.uv = (0.5, 0.5)
    g = ear.vertex_groups.new(name=P + "Head")
    g.add(list(range(len(ear.data.vertices))), 1.0, 'REPLACE')
    ear.modifiers.new("Armature", 'ARMATURE').object = rig
    ear.parent = rig
    return ear
