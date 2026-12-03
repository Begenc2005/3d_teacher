"""Türkmen başörtüsü (boynu ve çeneyi saran, omuzlara dökülen, arkadan bağlı) ve gümüş küpeler.
Prosedürel; bu depoda üretildi (CC0).

Kumaş yüzeyi: baş, boyun ve omuz üstünün dışbükey zarfı kumaşın "asılış" yüzeyidir (kumaş
çeneden göğse, başın yanından omuza gergin iner; boyun girintisine yapışmaz). Zarf, 28 yüz
şeklinin hepsi uygulanmış baş köşelerinden hesaplanır: çene "aa"da bile kumaşa değmez.
Yüzey yüz açıklığından (alında saç çizgisi, yanakta kulak önü, çenenin altı) omuzlardaki etek
kenarına uzanan bir tüptür. Parametre: baş merkezinden yönler, yüz yönünü kutup alan stereografik
izdüşüm ve etek merkezinin izdüşümü etrafında kutupsal koordinatlar (çember demeti: her "meridyen"
yüz kenarından etek kenarına giden bir yay). UV: yüz kenarında sabit genişlikte şerit (nakış) +
ensedeki meridyenden kesilmiş, gerilmesi en aza indirilmiş gerçek ölçekli açılım (bkz. _scarf_uv).

Deriden en az CLEAR uzakta, kalınlık THICK. Tepede ve ensede saç hacmi, etekte yumuşak kıvrımlar.
Arkada ensede düğüm (Scarf_Knot, ebeveyn Neck) ve iki uç (Scarf_TailX1 ebeveyn Spine2, X2):
baş dönüp eğilince uçlar sırtla birlikte kalır, omuza/sırta girmez. Kumaşın ağırlıkları en yakın
deri/kıyafet köşelerinden kopyalanır; kol kemikleri zayıflatılmış (kol kalkınca omuzdaki etek
biraz izler ama gerilmez), ön kol ve el hariç.
Motifler geometride değil dokuda.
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
CLEAR = 0.008           # deriden/kıyafetten en az uzaklık (m)
OFFSET = 0.006          # zarfın dışına ek pay
THICK = 0.0022          # kumaş kalınlığı
NPHI, NSIG = 52, 22     # çevre x (yüz kenarı -> etek)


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


class _Drape:
    """Baş merkezinden (O) yöne göre kumaş yarıçapı R(d)."""

    def __init__(self, O, hull_pts, body):
        self.O = O
        bm = bmesh.new()
        for c in hull_pts:
            bm.verts.new(Vector(c))
        bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
        for v in [v for v in bm.verts if not v.link_faces]:
            bm.verts.remove(v)
        self.hull = BVHTree.FromBMesh(bm)
        bm.free()
        self.body = body

    def r_hull(self, d):
        loc, nor, idx, dist = self.hull.ray_cast(self.O, d, 2.0)
        return dist if loc is not None else None

    def r_body(self, d, far=0.9):
        """O'dan d yönündeki ışın boyunca, far içinde kalan en dıştaki deri/kıyafet noktası
        (zarfın ötesindeki kol vb. sayılmaz)."""
        loc, nor, idx, dist = self.body.ray_cast(self.O + d * far, -d, far)
        return far - dist if loc is not None else 0.0


def _tangent_basis(f):
    up = Vector((0, 0, 1))
    up = (up - up.dot(f) * f).normalized()
    side = f.cross(up).normalized()
    return side, up


def _to_plane(d, f, side, up):
    k = 1.0 - d.dot(f)
    return np.array([d.dot(side) / k, d.dot(up) / k])


def _from_plane(p, f, side, up):
    r2 = float(p @ p)
    v = (side * (2 * p[0]) + up * (2 * p[1]) + f * (r2 - 1.0)) / (r2 + 1.0)
    return v.normalized()


def _loop_polar(points_2d, center, nphi):
    """Kapalı eğrinin center etrafında açıya göre yarıçapı (periyodik ara değer)."""
    v = points_2d - center
    ang = np.arctan2(v[:, 1], v[:, 0])
    rad = np.hypot(v[:, 0], v[:, 1])
    o = np.argsort(ang)
    ang, rad = ang[o], rad[o]
    ang = np.concatenate([ang - 2 * np.pi, ang, ang + 2 * np.pi])
    rad = np.concatenate([rad, rad, rad])
    phis = np.linspace(-np.pi, np.pi, nphi, endpoint=False)
    return phis, np.interp(phis, ang, rad)


def _build_wrap(skin, rig, outfit, extra_objs):
    _, eye, hb = _frame(rig)
    nb = _bone_head(rig, P + "Neck")
    # merkez boyun ortasında: çene altı (ileri-yukarı) ile göğüs (ileri-aşağı) ayrı yönlerde kalır
    O = (nb + hb) / 2
    sh_l = _bone_head(rig, P + "LeftArm")
    sh_x = abs(sh_l.x)
    # ---- zarf noktaları: baş (tüm şekiller), boyun, omuz üstü (kol hariç)
    kb = skin.data.shape_keys.key_blocks
    mw = np.array(skin.matrix_world)
    shape_cos = []
    for k in kb:
        c = G.coords(skin, k.name) @ mw[:3, :3].T + mw[:3, 3]
        shape_cos.append(c)
    base = shape_cos[0]
    region = (base[:, 2] > nb.z - 0.12) & (np.abs(base[:, 0]) < sh_x * 0.80)
    pts = [c[region] for c in shape_cos]
    oco = G.world_coords(outfit)
    oreg = (oco[:, 2] > nb.z - 0.17) & (np.abs(oco[:, 0]) < sh_x * 0.80)
    pts.append(oco[oreg])
    for o in extra_objs:
        pts.append(G.world_coords(o))
    hull_pts = np.concatenate(pts)
    # gövde BVH: deri (her şekil), kıyafet, ek nesneler (küpeler)
    pairs = [(skin, c) for c in shape_cos] + [(outfit, oco)] + [(o, G.world_coords(o)) for o in extra_objs]
    body = _bvh_from_points_meshes(pairs, zmin=nb.z - 0.30)
    outfit_tree = _bvh_from_points_meshes([(outfit, oco)])
    D = _Drape(O, hull_pts, body)

    # ---- yüz kenarı (A) ve etek kenarı (B): O'dan yön kümeleri
    # çene: orta hatta, göz merkezinden önde kalan en alçak deri noktası
    mid = (np.abs(base[:, 0]) < 0.004) & (base[:, 2] > eye.z - 0.20) & (base[:, 2] < eye.z - 0.04)
    chin_z = float(base[mid & (base[:, 1] < eye.y - 0.005), 2].min())
    near = mid & (base[:, 2] < chin_z + 0.03)
    chin_y = float(base[near, 1].min())
    zt, zb = eye.z + 0.045, chin_z - 0.004     # alında saç çizgisi, çenenin hemen altı
    face_c = Vector((0.0, eye.y, (zt + zb) / 2))
    f = (face_c - O).normalized()
    side, up = _tangent_basis(f)
    A = []
    for th in np.linspace(0, 2 * np.pi, 180, endpoint=False):
        sx, cz = math.sin(th), math.cos(th)
        # alında saç çizgisi, yanakta kulak önü, altta çenenin altı (önden bakınca çene ucunun arkası)
        lo = max(0.0, -cz)
        z = face_c.z + (zt - face_c.z if cz > 0 else face_c.z - zb) * cz
        x = 0.071 * sx * (1.0 - 0.22 * lo ** 1.5)
        y = (eye.y - 0.02 + 0.02 * abs(sx)) * (1 - lo ** 3) + (chin_y + 0.030) * lo ** 3
        A.append(_to_plane((Vector((x, y, z)) - O).normalized(), f, side, up))
    A = np.array(A)
    # etek kenarı: hedef noktayı (önde göğüs üstü, yanda omuz üstü, arkada sırt üstü) gövdeye
    # çapraz (dışarı-yukarıdan, 40°) ışınla oturt; dik duvar (göğüs/sırt) da yatay yüzey (omuz) da tutulur
    B3 = []
    for ps in np.linspace(0, 2 * np.pi, 180, endpoint=False):
        sx, cy = math.sin(ps), -math.cos(ps)     # ps=0 ön (-Y)
        h = Vector((sx, cy, 0.0))
        fr, bk = max(0.0, -cy), max(0.0, cy)
        rq = 0.085 + 0.038 * sx * sx
        zq = nb.z - 0.025 - 0.050 * fr * fr - 0.045 * bk * bk
        q = Vector((0.0, nb.y, zq)) + h * rq
        n = (h * math.cos(math.radians(40)) + Vector((0, 0, 1)) * math.sin(math.radians(40))).normalized()
        loc, nor, idx, dist = outfit_tree.ray_cast(q + n * 0.25, -n, 0.5)
        b = (loc + n * 0.013) if loc is not None else q
        B3.append(tuple(b))
    B = np.array([_to_plane((Vector(b) - O).normalized(), f, side, up) for b in B3])
    gc = B.mean(axis=0)
    phis, rA = _loop_polar(A, gc, NPHI)
    _, rB = _loop_polar(B, gc, NPHI)

    # ---- her meridyende yay uzunluğuna göre eşit örnekleme
    sig_fine = np.linspace(0, 1, 160)

    def radius(d, edge):
        rh = D.r_hull(d)
        rb = D.r_body(d, far=(rh + 0.015) if rh is not None else 0.9)
        if rh is None:
            rh = rb
        sag = 0.004 + 0.008 * edge
        r = max(rb + CLEAR, rh + OFFSET - sag)
        # yüz kenarı yanağa/çeneye yaslanır (zarfın yanak çukurundaki boşluğu kapanır)
        r = (1 - 0.8 * edge) * r + 0.8 * edge * (rb + CLEAR + 0.002)
        # saç hacmi: tepe ve ense üstü
        vol = 0.006 * _smoothstep(-0.2, 0.6, d.z) * _smoothstep(-0.6, 0.2, d.y) + \
            0.008 * _smoothstep(0.2, 0.9, d.y) * math.exp(-((d.z - 0.45) / 0.30) ** 2)
        # ensede düğüme doğru toplanma: kumaş boyna yaklaşır (bağlı başörtüsü)
        g = 0.75 * _smoothstep(0.3, 0.9, d.y) * math.exp(-((d.z + 0.05) / 0.35) ** 2) * (1 - edge)
        # boynun yanları: kumaş boyna sarılır, omuza doğru açılır (çan değil)
        g = max(g, 0.55 * _smoothstep(0.55, 0.95, abs(d.x)) * math.exp(-((d.z + 0.02) / 0.30) ** 2) * (1 - edge))
        r = (1 - g) * r + g * max(rb + CLEAR + 0.016, min(r, rb + 0.032))
        return r + vol * (1 - edge), rb

    grid = np.zeros((NPHI, NSIG, 3))
    rbody = np.zeros((NPHI, NSIG))
    dirs = np.zeros((NPHI, NSIG, 3))
    for i, ph in enumerate(phis):
        u = np.array([math.cos(ph), math.sin(ph)])
        P3, RB, DD = [], [], []
        for sg in sig_fine:
            rho = rA[i] + (rB[i] - rA[i]) * sg
            d = _from_plane(gc + u * rho, f, side, up)
            edge = math.exp(-(sg / 0.08) ** 2)
            r, rb = radius(d, edge)
            P3.append(np.array(O + d * r))
            RB.append(rb)
            DD.append(np.array(d))
        P3 = np.array(P3)
        seg = np.linalg.norm(np.diff(P3, axis=0), axis=1)
        L = np.concatenate([[0], np.cumsum(seg)])
        # 1. satır yüz kenarından sabit S.SCARF_UV["band_m"] uzakta (kenar şeridi); sonrası kenara yakın sık
        bm_ = S.SCARF_UV["band_m"]
        tgt = np.concatenate([[0.0], bm_ + (L[-1] - bm_) * (np.linspace(0, 1, NSIG - 1) ** 1.15)])
        for k in range(3):
            grid[i, :, k] = np.interp(tgt, L, P3[:, k])
        rbody[i] = np.interp(tgt, L, RB)
        for k in range(3):
            dirs[i, :, k] = np.interp(tgt, L, np.array(DD)[:, k])
    # ---- yumuşatma (çevre + meridyen), deriden içeri girmeden
    Ov = np.array(O)
    for _ in range(6):
        nbm = (np.roll(grid, 1, 0) + np.roll(grid, -1, 0)) * 0.5
        nbs = grid.copy()
        nbs[:, 1:-1] = (grid[:, :-2] + grid[:, 2:]) * 0.5
        new = 0.5 * grid + 0.3 * nbm + 0.2 * nbs
        dn = dirs / np.linalg.norm(dirs, axis=2, keepdims=True)
        r = np.einsum("ijk,ijk->ij", new - Ov, dn)
        new += dn * np.maximum(0.0, rbody + CLEAR - r)[..., None]
        grid = new
    # ---- kumaş ayrıntısı: yüz kenarında içe kıvrık kenar, etekte yumuşak kıvrımlar
    for i, ph in enumerate(phis):
        for j in range(NSIG):
            sg = j / (NSIG - 1)
            dn = dirs[i, j] / np.linalg.norm(dirs[i, j])
            fold = (0.0055 * math.sin(9 * ph + 0.7) + 0.0025 * math.sin(17 * ph + 2.1)) * _smoothstep(0.40, 1.0, sg)
            rim = -0.004 * math.exp(-(sg / 0.05) ** 2)
            grid[i, j] += dn * (fold + rim)
    # ---- son geçiş: yüzeye dik uzaklık (alında/yanakta ışın yönü teğete yakın olduğundan
    # radyal kontrol yetmez). İç kabuk (kalınlık) dahil deriden/kıyafetten en az CLEAR/2.
    need = THICK + 0.5 * CLEAR
    for _ in range(3):
        for i in range(NPHI):
            for j in range(NSIG):
                p = Vector(grid[i, j])
                loc, nor, idx, dist = D.body.find_nearest(p, need + 0.01)
                if loc is None:
                    continue
                h = (p - loc).dot(nor)
                if h < need:
                    grid[i, j] = np.array(p + nor * (need - h))
    # ---- mesh
    verts = grid.reshape(-1, 3)
    faces, uvs = [], []
    for i in range(NPHI):
        i2 = (i + 1) % NPHI
        for j in range(NSIG - 1):
            faces.append([i * NSIG + j, i2 * NSIG + j, i2 * NSIG + j + 1, i * NSIG + j + 1])
            uvs.append([(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)])
    me = bpy.data.meshes.new("Headscarf")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    for fc in bm.faces:
        fc.normal_update()
        if fc.normal.dot(fc.calc_center_median() - O) < 0:
            fc.normal_flip()
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Headscarf", me)
    bpy.context.scene.collection.objects.link(obj)
    for poly in me.polygons:
        poly.use_smooth = True
    _scarf_uv(obj, grid)
    return obj, body


def _scarf_uv(obj, grid):
    """Kenar şeridi: u = halka boyunca yay uzunluğu, v şerit içinde. Geri kalanı: ensedeki meridyenden
    kesilip açı korumalı açılır, gerçek ölçekte (S.SCARF_UV) yerleştirilir; desen her yerde eşit
    ölçekli kalır (ızgara UV'si ensede kayıp desen çizgi gibi uzuyordu)."""
    cfg = S.SCARF_UV
    me = obj.data
    nf = NSIG - 1
    # dikiş: en uzun meridyen (ense ortası; düğüm ve uçların arkasında kalır)
    mlen = np.linalg.norm(np.diff(grid, axis=1), axis=2).sum(1)
    i_seam = int(np.argmax(mlen))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        a, b = sorted(v.index for v in e.verts)
        ia, ja = divmod(a, NSIG)
        ib, jb = divmod(b, NSIG)
        if ia == ib == i_seam and min(ja, jb) >= 1:
            e.seam = True                                   # meridyen dikişi (şerit hariç)
        if ja == jb == 1:
            e.seam = True                                   # şerit / gövde ayrımı
    for f in bm.faces:
        j = min(v.index % NSIG for v in f.verts)
        f.select = j >= 1
    bm.to_mesh(me)
    bm.free()
    G.set_active(obj)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.0)
    # açı korumalı açılımda alan ölçeği değişir (tepede güller büyür): gerilmeyi en aza indir
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.minimize_stretch(iterations=300)
    bpy.ops.object.mode_set(mode='OBJECT')
    uvl = me.uv_layers.active.data
    co = np.array([v.co for v in me.vertices])
    body = [p for p in me.polygons if min(v % NSIG for v in p.vertices) >= 1]
    # gerçek ölçek: 3B alan / UV alanı
    a3 = sum(p.area for p in body)
    a2 = 0.0
    for p in body:
        uv = np.array([uvl[li].uv for li in p.loop_indices])
        x, y = uv[:, 0], uv[:, 1]
        a2 += 0.5 * abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1)))
    m_per_uv = math.sqrt(a3 / max(a2, 1e-12))
    loops = [li for p in body for li in p.loop_indices]
    pts = np.array([uvl[li].uv for li in loops]) * m_per_uv            # metre
    # en alçak sınır kutusu için döndür
    best = None
    for ang in np.radians(np.arange(0, 180, 3)):
        c, s_ = math.cos(ang), math.sin(ang)
        r = pts @ np.array([[c, -s_], [s_, c]]).T
        ext = r.max(0) - r.min(0)
        if best is None or ext[1] < best[0]:
            best = (ext[1], ang, ext[0])
    c, s_ = math.cos(best[1]), math.sin(best[1])
    r = pts @ np.array([[c, -s_], [s_, c]]).T
    r -= r.min(0)
    su, sv = cfg["u_per_m"], cfg["v_per_m"]
    fit = min(1.0, 0.98 / max(r[:, 0].max() * su, 1e-9), (cfg["band_v0"] - 0.02) / max(r[:, 1].max() * sv, 1e-9))
    if fit < 1.0:
        print("başörtüsü UV: ada sığmadı, desen %%%.0f büyük" % ((1 / fit - 1) * 100))
    uvn = np.stack([0.01 + r[:, 0] * su * fit, 0.01 + r[:, 1] * sv * fit], 1)
    for li, uv in zip(loops, uvn):
        uvl[li].uv = tuple(uv)
    # kenar şeridi: halka 0 ve 1 boyunca yay uzunluğu (her halka 0..1), v: kenar 1.0, iç 0.95
    ring = {}
    for j in (0, 1):
        pts_j = grid[:, j]
        seg = np.linalg.norm(np.roll(pts_j, -1, axis=0) - pts_j, axis=1)
        ring[j] = np.concatenate([[0.0], np.cumsum(seg)]) / seg.sum()
    for p in me.polygons:
        if min(v % NSIG for v in p.vertices) >= 1:
            continue
        iv = [v // NSIG for v in p.vertices]
        imin = min(iv)
        wrap = max(iv) - imin > 1                           # 0..NPHI-1 dikişinde son yüz
        for li, v in zip(p.loop_indices, p.vertices):
            i, j = divmod(v, NSIG)
            k = i + NPHI if (wrap and i == 0) else i
            uvl[li].uv = (float(ring[j][k]), 1.0 - (1.0 - cfg["band_v0"]) * j - 0.001)
    print("başörtüsü UV: dikiş meridyeni %d, ada %.2f x %.2f m, ölçek %.2f" % (i_seam, best[2], best[0], fit))



def _knot_point(wrap, rig):
    """Ensede (boyun kemiğinin biraz üstü) kumaşın orta çizgideki en dış noktası."""
    nb = _bone_head(rig, P + "Neck")
    co = G.world_coords(wrap)
    sel = (np.abs(co[:, 0]) < 0.03) & (co[:, 1] > nb.y) & (np.abs(co[:, 2] - (nb.z + 0.035)) < 0.03)
    if not sel.any():
        return Vector((0.0, nb.y + 0.09, nb.z + 0.035))
    c = co[sel][np.argmax(co[sel][:, 1])]
    return Vector((0.0, c[1] + 0.008, nb.z + 0.035))


def add_scarf_bones(rig, head_obj):
    """EDIT modunda çağrılır. İki karakterde aynı kemik adları ve hiyerarşi. Kadında konumlar
    başörtüsü nesnesine yazılan düğüm noktasından, erkekte (ağırlıksız) baş geometrisinden."""
    eb = rig.data.edit_bones
    nb = _bone_head(rig, P + "Neck")
    scarf = bpy.data.objects.get("Headscarf")
    if scarf is not None and "knot" in scarf:
        knot = Vector(scarf["knot"])
    else:
        co = G.world_coords(head_obj)
        sel = (np.abs(co[:, 0]) < 0.02) & (np.abs(co[:, 2] - (nb.z + 0.035)) < 0.015)
        yb = co[sel][:, 1].max() if sel.any() else nb.y + 0.07
        knot = Vector((0.0, yb + 0.03, nb.z + 0.035))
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
        a = knot + Vector((sx * 0.016, 0.004, -0.012))
        b = a + Vector((sx * 0.012, 0.010, -0.12))
        c = b + Vector((sx * 0.012, 0.004, -0.12))
        mk("Scarf_Tail%s1" % side, a, b, P + "Spine2")
        mk("Scarf_Tail%s2" % side, b, c, "Scarf_Tail%s1" % side)


def _back_profile(objs):
    pts = np.concatenate([G.world_coords(o) for o in objs])
    pts = pts[np.abs(pts[:, 0]) < 0.07]

    def back_y(z):
        s = np.abs(pts[:, 2] - z) < 0.012
        return pts[s][:, 1].max() if s.any() else None
    return back_y


def _tail(knot, side, back_y, length=0.27, w0=0.050, w1=0.095, seg=14, across=7):
    """U kesitli kumaş ucu; sırt yüzeyinin 1,8 cm dışında, ucu çapraz kesik."""
    sx = 1 if side == "L" else -1
    start = knot + Vector((sx * 0.016, 0.004, -0.012))
    verts, faces, uv = [], [], []
    for k in range(seg + 1):
        t = k / seg
        cut = 0.025 * t ** 4  # çapraz kesik için alt satırda kaydırma
        z0 = start.z - length * t
        by = back_y(z0)
        yc = max(start.y + 0.012 * t, (by if by is not None else start.y) + 0.02)
        xc = start.x + sx * (0.010 + 0.028 * t)
        w = w0 + (w1 - w0) * math.sqrt(t)
        twist = sx * 0.35 * t  # hafif burulma
        for j in range(across):
            s = j / (across - 1) - 0.5
            x = s * w
            depth = 0.22 * w * (1 - (2 * s) ** 2)  # U: kenarlar sırta doğru kıvrık
            xr = x * math.cos(twist)
            yr = -depth * 0.5 + x * math.sin(twist) * 0.5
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
            # uçlar başlığın desen alanını paylaşır (UV örtüşmesi serbest: pişirme yok)
            uvl.data[li].uv = (0.10 + w1 * S.SCARF_UV["u_per_m"] * a + (0.30 if side == "R" else 0.0),
                                  0.12 + length * S.SCARF_UV["v_per_m"] * b)       # gerçek ölçek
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


def _knot_mesh(knot):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=14, v_segments=9, radius=1.0)
    for v in bm.verts:
        n = v.co.normalized()
        # fiyonga benzeri düğüm: ortada sıkı boğum, iki yanda yumuşak kumaş lobları
        lobe = 1.0 + 0.55 * (abs(n.x) ** 1.5)
        pinch = 1.0 - 0.35 * math.exp(-(n.x / 0.25) ** 2)
        v.co = Vector((n.x * 0.034, (n.y * 0.012 + 0.005) * pinch * lobe, n.z * 0.017 * pinch * lobe))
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
            uvl.data[li].uv = (0.5 + c.x * 6, 0.5 + c.z * 6)
    return obj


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
    """En yakın 8 kaynak köşesinin ters kare uzaklıkla ağırlıklı kemik ağırlıkları -> (W, kemik adları)."""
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
    """En yakın kaynak köşelerinin (deri + kıyafet) ağırlıkları; kol kemikleri ARM_SCALE ile zayıflatılır,
    el/ön kol hariç; yeniden normalize. below=(z, kaynaklar): z'nin altındaki kumaş (etek) yalnızca bu
    kaynaklardan (kıyafet) alır: yaka hangi kemikle gidiyorsa etek de onunla gider, yakaya gömülmez.
    grid_shape verilirse (çevre, meridyen) ızgarasında ağırlıklar yumuşatılır."""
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
        f = np.clip((z0 + 0.01 - co[:, 2]) / 0.04, 0, 1)
        f = (f * f * (3 - 2 * f))[:, None]
        W, bones = (1 - f) * Wa + f * Wb, allb
    bi = {n: i for i, n in enumerate(bones)}
    if grid_shape is not None:
        nphi, nsig = grid_shape
        g = W[:nphi * nsig].reshape(nphi, nsig, -1)
        for _ in range(12):
            a = (np.roll(g, 1, 0) + np.roll(g, -1, 0)) * 0.5
            b = g.copy()
            b[:, 1:-1] = (g[:, :-2] + g[:, 2:]) * 0.5
            g = 0.4 * g + 0.3 * a + 0.3 * b
        W[:nphi * nsig] = g.reshape(nphi * nsig, -1)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for n, j in bi.items():
        vg = obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)
        for vi in np.nonzero(W[:, j] > 1e-4)[0]:
            vg.add([int(vi)], float(W[vi, j]), 'REPLACE')


def build(skin, rig):
    """Kadın öğretmen: başörtüsü + küpeler. skin = taban mesh (henüz ayrılmamış)."""
    O, eye, hb = _frame(rig)
    outfit = bpy.data.objects["Outfit"]
    ear = _earrings(skin, rig, eye)
    wrap, body_tree = _build_wrap(skin, rig, outfit, [ear])
    _copy_weights(wrap, [skin, outfit], grid_shape=(NPHI, NSIG), below=(_bone_head(rig, P + "Neck").z, [outfit]))

    knot = _knot_point(wrap, rig)
    back_y = _back_profile([outfit, wrap])
    knot_obj = _knot_mesh(knot)
    knot_obj.vertex_groups.new(name="Scarf_Knot").add(list(range(len(knot_obj.data.vertices))), 1.0, 'REPLACE')
    G.set_active(knot_obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # düğüm çevresindeki kumaş da düğümle birlikte (yumuşak geçiş)
    kg = wrap.vertex_groups.new(name="Scarf_Knot")
    for i, c in enumerate(G.world_coords(wrap)):
        w = max(0.0, 1.0 - (Vector(c) - knot).length / 0.05) * 0.5
        if w > 0:
            kg.add([i], w, 'REPLACE')

    tails = []
    for side in ("L", "R"):
        t, seg, across = _tail(knot, side, back_y, length=0.26, w0=0.045, w1=0.085)
        g0 = t.vertex_groups.new(name="Scarf_Knot")
        g1 = t.vertex_groups.new(name="Scarf_Tail%s1" % side)
        g2 = t.vertex_groups.new(name="Scarf_Tail%s2" % side)
        for v in t.data.vertices:
            s = (v.index // across) / seg
            wk = max(0.0, 1.0 - s / 0.2)
            w2 = max(0.0, (s - 0.45) / 0.55)
            w1 = max(0.0, 1.0 - wk - w2)
            for g, w in ((g0, wk), (g1, w1), (g2, w2)):
                if w > 0:
                    g.add([v.index], w, 'REPLACE')
        tails.append(t)
    # uçlar ve düğüm de deriden/kıyafetten uzak (yüzeye dik). Düğüm boyunla döner: baş 15° geriye
    # eğilince ~4 mm sırta yaklaşır, pay bunu karşılar.
    for o in [knot_obj] + tails:
        _push_out(o, body_tree, THICK + 0.009)

    # Kumaşın örttüğü deri (şekillerin hareket ettirmediği köşeler) silinir
    kb = skin.data.shape_keys.key_blocks
    base = G.coords(skin, kb[0].name)
    moved = np.zeros(len(base), bool)
    for k in kb[1:]:
        moved |= np.linalg.norm(G.coords(skin, k.name) - base, axis=1) > 1e-6
    hid = G.hidden_under(skin, [wrap], max_dist=0.08, protect=moved, inner_dist=0.0)
    G.delete_verts(skin, hid)
    print("başörtüsü altında silinen deri köşesi:", int(hid.sum()))

    for o in [wrap] + tails:
        G.set_active(o)
        m = o.modifiers.new("solid", 'SOLIDIFY')
        m.thickness = THICK
        m.offset = -1.0
        m.use_rim = True
        bpy.ops.object.modifier_apply(modifier=m.name)

    scarf = G.join(wrap, [knot_obj] + tails)
    scarf.name = "Headscarf"
    scarf.data.name = "Headscarf"
    scarf["knot"] = tuple(knot)
    scarf.modifiers.new("Armature", 'ARMATURE').object = rig
    scarf.parent = rig
    return scarf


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
