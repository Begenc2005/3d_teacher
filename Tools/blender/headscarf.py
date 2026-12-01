"""Arkadan bağlı başörtüsü ve gümüş küpeler (prosedürel; bu depoda üretildi, CC0).

Kukuleta: baş merkezinden dışarıdan içeri ışın atılarak derinin (kulaklar dahil) zarfı ölçülür,
yumuşatılır (yalnızca dışarı) ve 8 mm kaydırılır. Örgü, kenar eğrisini izleyen (u, t) ızgarasıdır:
u = başın çevresindeki açı, t = kenardan tepeye. Böylece yüz çerçevesi ve alt kenar pürüzsüzdür.
Ensede topuz hacmi ve hafif kıvrımlar; düğüm ve U kesitli iki uç.

Uçlar Scarf_TailX1 (ebeveyn: Neck) ve Scarf_TailX2 kemiklerine bağlıdır: baş dönerken düğüm başı
izler, uçlar gövdeyle kalır ve omuza/sırta girmez. Motifler geometride değil dokuda.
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
OFFSET = 0.012          # deriden uzaklık (m): yüzü sıkmayan, hacimli kumaş
THICK = 0.0022          # kumaş kalınlığı
NU, NT = 56, 14         # kukuleta ızgarası (çevre x kenardan tepeye)


def _bone_head(rig, name):
    return rig.matrix_world @ rig.data.bones[name].head_local


def _frame(rig):
    le = _bone_head(rig, P + "LeftEye")
    re = _bone_head(rig, P + "RightEye")
    hb = _bone_head(rig, P + "Head")
    eye = (le + re) / 2
    O = Vector((0.0, hb.y + 0.02, eye.z - 0.005))
    return O, eye, hb


def _dir(u, v):
    """u: yatay açı (0 = ön/-Y, +90° = karakterin solu/+X), v: yükseklik açısı."""
    return Vector((math.sin(u) * math.cos(v), -math.cos(u) * math.cos(v), math.sin(v)))


def _smoothstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def _edge_z(u_deg, eye_z):
    """Kenar yüksekliği: alında saç çizgisi, yanda kulağın üstü (meme ve küpe açıkta), arkada ense."""
    a = abs(u_deg)
    # Türkmen tarzı: alında saç çizgisinin biraz üstü, şakaktan kulak önüne yumuşak iniş, kulağı örter
    # (meme ve küpe kenarın hemen altında), arkada ense ve boyun arkası tamamen örtülü.
    pts = [(0, 0.056), (28, 0.052), (46, 0.030), (60, -0.006), (74, -0.040), (90, -0.058),
           (106, -0.075), (130, -0.108), (155, -0.128), (180, -0.136)]
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        if a <= a1:
            t = _smoothstep(a0, a1, a)
            return eye_z + z0 + (z1 - z0) * t
    return eye_z + pts[-1][1]


class _Envelope:
    """R(u, v): baş derisinin dış zarfı (+OFFSET), yumuşatılmış."""

    def __init__(self, skin, O, nu=96, nv=72):
        bm = bmesh.new()
        bm.from_mesh(skin.data)
        bm.transform(skin.matrix_world)
        bvh = BVHTree.FromBMesh(bm)
        self.O = O
        self.U = np.linspace(-math.pi, math.pi, nu, endpoint=False)
        self.V = np.linspace(-math.radians(78), math.radians(89.5), nv)
        R = np.full((nv, nu), np.nan)
        for j, v in enumerate(self.V):
            for i, u in enumerate(self.U):
                d = _dir(u, v)
                start = O + d * 0.30
                loc, nor, idx, dist = bvh.ray_cast(start, -d, 0.30)
                if loc is not None:
                    R[j, i] = 0.30 - dist
        bm.free()
        # boşlukları doldur
        for _ in range(60):
            m = np.isnan(R)
            if not m.any():
                break
            nb = np.stack([np.roll(R, 1, 1), np.roll(R, -1, 1),
                           np.vstack([R[:1], R[:-1]]), np.vstack([R[1:], R[-1:]])])
            fill = np.nanmean(np.where(np.isnan(nb), np.nan, nb), axis=0)
            R = np.where(m & ~np.isnan(fill), fill, R)
        # yalnızca dışarı yumuşatma (zarf deriden içeri girmez)
        for _ in range(10):
            nb = np.stack([np.roll(R, 1, 1), np.roll(R, -1, 1), np.roll(R, 2, 1), np.roll(R, -2, 1),
                           np.vstack([R[:1], R[:-1]]), np.vstack([R[1:], R[-1:]])])
            R = np.maximum(R, 0.4 * R + 0.6 * nb.mean(0))
        for _ in range(4):
            nb = np.stack([np.roll(R, 1, 1), np.roll(R, -1, 1),
                           np.vstack([R[:1], R[:-1]]), np.vstack([R[1:], R[-1:]])])
            R = 0.5 * R + 0.5 * nb.mean(0)
        self.R = R + OFFSET

    def radius(self, u, v):
        U, V, R = self.U, self.V, self.R
        fu = (u + math.pi) / (2 * math.pi) * len(U)
        i0 = int(math.floor(fu)) % len(U)
        i1 = (i0 + 1) % len(U)
        tu = fu - math.floor(fu)
        fv = (v - V[0]) / (V[-1] - V[0]) * (len(V) - 1)
        fv = min(max(fv, 0), len(V) - 1.0001)
        j0 = int(fv)
        tv = fv - j0
        r0 = R[j0, i0] * (1 - tu) + R[j0, i1] * tu
        r1 = R[j0 + 1, i0] * (1 - tu) + R[j0 + 1, i1] * tu
        return r0 * (1 - tv) + r1 * tv

    def point(self, u, v):
        return self.O + _dir(u, v) * self.radius(u, v)

    def v_at_z(self, u, z):
        """Bu sütunda tepeden aşağı taranınca yüksekliği ilk kez z'nin altına inen v."""
        prev = self.V[-1]
        for v in np.linspace(self.V[-1], self.V[0], 400):
            if self.point(u, v).z <= z:
                # iki nokta arasında doğrusal ara değer
                z0, z1 = self.point(u, prev).z, self.point(u, v).z
                t = 0.0 if z0 == z1 else (z0 - z) / (z0 - z1)
                return prev + (v - prev) * t
            prev = v
        return self.V[0]


def _extra(u, v, t):
    """Hacim ve kumaş biçimi (m): tepe kabarıklığı, ensede topuz, önde kıvrık kenar, yan/arka kıvrımlar."""
    au = abs(u)
    back = abs(au - math.pi)
    bun = 0.038 * math.exp(-(back / 0.7) ** 2) * math.exp(-((v + 0.1) / 0.55) ** 2)
    crown = 0.016 * _smoothstep(0.25, 1.0, t)
    # önde (yüz çerçevesi) kenar yüze yaklaşır ve içe kıvrılır: miğfer gibi açılmaz, yüzü sıkmaz
    front = _smoothstep(2.0, 1.3, au)
    rim = -0.009 * math.exp(-(t / 0.10) ** 2) * front
    # yanlarda ve arkada aşağı doğru artan yumuşak dikey kıvrımlar
    folds = 0.0032 * math.sin(7 * u + 0.8) * _smoothstep(0.0, 0.5, 1 - t) * _smoothstep(1.3, 2.0, au)
    return bun + crown + rim + folds


def _build_hood(rig, skin):
    O, eye, hb = _frame(rig)
    env = _Envelope(skin, O)
    v_top = env.V[-1]
    verts, faces, uvs = [], [], []
    grid = []
    for i in range(NU):
        u = -math.pi + 2 * math.pi * i / NU
        ve = env.v_at_z(u, _edge_z(math.degrees(u), eye.z))
        col = []
        for k in range(NT):
            t = k / (NT - 1)
            tt = t ** 0.85
            v = ve + (v_top - ve) * tt
            p = env.point(u, v)
            p = p + _dir(u, v) * _extra(u, v, t)
            col.append(len(verts))
            verts.append(tuple(p))
        grid.append(col)
    top = len(verts)
    verts.append(tuple(env.point(0.0, math.radians(89.99))))
    for i in range(NU):
        i2 = (i + 1) % NU
        for k in range(NT - 1):
            faces.append([grid[i][k], grid[i2][k], grid[i2][k + 1], grid[i][k + 1]])
            uvs.append([(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)])
        faces.append([grid[i][NT - 1], grid[i2][NT - 1], top])
        uvs.append([(i, NT - 1), (i + 1, NT - 1), (i + 0.5, NT - 1 + 0.6)])
    me = bpy.data.meshes.new("Headscarf")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for p, fuv in zip(me.polygons, uvs):
        for li, (a, b) in zip(p.loop_indices, fuv):
            # u: çevre (2 tekrar), v: kenardan tepeye; dokuda v<0.08 kenar şeridi
            uvl.data[li].uv = (a / NU, b / (NT - 1) * 0.9)
    bm = bmesh.new()
    bm.from_mesh(me)
    # normaller dışarı (merkezden uzağa)
    for f in bm.faces:
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - O) < 0:
            f.normal_flip()
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Headscarf", me)
    bpy.context.scene.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True
    return obj, env


def _knot_pos(env, eye):
    u = math.pi
    v = env.v_at_z(u, eye.z - 0.10)
    p = env.point(u, v) + _dir(u, v) * _extra(u, v, 0.0)
    return p + Vector((0, 0.010, 0))


def add_scarf_bones(rig, head_obj):
    """EDIT modunda çağrılır. İki karakterde aynı kemik adları ve hiyerarşi."""
    eb = rig.data.edit_bones
    O, eye, hb = _frame(rig)
    co = G.world_coords(head_obj)
    sel = (np.abs(co[:, 0]) < 0.02) & (np.abs(co[:, 2] - (eye.z - 0.10)) < 0.012)
    yb = co[sel][:, 1].max() if sel.any() else hb.y + 0.09
    knot = Vector((0.0, yb + OFFSET + 0.04, eye.z - 0.10))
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

    mk("Scarf_Knot", knot, knot + Vector((0, 0.03, 0)), P + "Head")
    for side, sx in (("L", 1), ("R", -1)):
        a = knot + Vector((sx * 0.018, 0.004, -0.02))
        b = a + Vector((sx * 0.014, 0.010, -0.13))
        c = b + Vector((sx * 0.012, 0.006, -0.13))
        mk("Scarf_Tail%s1" % side, a, b, P + "Neck")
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
            uvl.data[li].uv = (0.10 + 0.15 * a + (0.30 if side == "R" else 0.0), 0.12 + 0.60 * b)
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


def _copy_weights_from_skin(obj, skin):
    from mathutils.kdtree import KDTree
    sco = G.world_coords(skin)
    kd = KDTree(len(sco))
    for i, c in enumerate(sco):
        kd.insert(Vector(c), i)
    kd.balance()
    names = {g.index: g.name for g in skin.vertex_groups if g.name.startswith(P)}
    groups = {}
    for vi_, c in enumerate(G.world_coords(obj)):
        acc, tot = {}, 0.0
        for _, j, d in kd.find_n(Vector(c), 6):
            w = 1.0 / max(d, 1e-4) ** 2
            tot += w
            for g in skin.data.vertices[j].groups:
                if g.group in names:
                    acc[names[g.group]] = acc.get(names[g.group], 0) + g.weight * w
        for n, w in acc.items():
            if n not in groups:
                groups[n] = obj.vertex_groups.get(n) or obj.vertex_groups.new(name=n)
            groups[n].add([vi_], w / tot, 'REPLACE')


def build(skin, rig):
    """Kadın öğretmen: başörtüsü + küpeler. skin = taban mesh (henüz ayrılmamış)."""
    O, eye, hb = _frame(rig)
    hood, env = _build_hood(rig, skin)
    _copy_weights_from_skin(hood, skin)

    knot = _knot_pos(env, eye)
    outfit = bpy.data.objects["Outfit"]
    back_y = _back_profile([outfit, hood])
    knot_obj = _knot_mesh(knot)
    knot_obj.vertex_groups.new(name="Scarf_Knot").add(list(range(len(knot_obj.data.vertices))), 1.0, 'REPLACE')
    G.set_active(knot_obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # ense bölgesindeki başlık köşeleri de düğümle birlikte hareket etsin (yumuşak geçiş)
    kg = hood.vertex_groups.new(name="Scarf_Knot")
    hco = G.world_coords(hood)
    for i, c in enumerate(hco):
        d = (Vector(c) - knot).length
        w = max(0.0, 1.0 - d / 0.05) * 0.6
        if w > 0:
            kg.add([i], w, 'REPLACE')

    tails = []
    for side in ("L", "R"):
        t, seg, across = _tail(knot, side, back_y)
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

    # Başlığın örttüğü deri (uçlar/düğüm hariç: ense açıkta kalır): şekillerin hareket ettirmediği köşeler silinir
    kb = skin.data.shape_keys.key_blocks
    base = G.coords(skin, kb[0].name)
    moved = np.zeros(len(base), bool)
    for k in kb[1:]:
        moved |= np.linalg.norm(G.coords(skin, k.name) - base, axis=1) > 1e-6
    hid = G.hidden_under(skin, [hood], max_dist=0.035, protect=moved, inner_dist=0.0)
    G.delete_verts(skin, hid)
    print("başörtüsü altında silinen deri köşesi:", int(hid.sum()))

    for o in [hood] + tails:
        G.set_active(o)
        m = o.modifiers.new("solid", 'SOLIDIFY')
        m.thickness = THICK
        m.offset = -1.0
        m.use_rim = True
        bpy.ops.object.modifier_apply(modifier=m.name)

    scarf = G.join(hood, [knot_obj] + tails)
    scarf.name = "Headscarf"
    scarf.data.name = "Headscarf"
    scarf.modifiers.new("Armature", 'ARMATURE').object = rig
    scarf.parent = rig

    _earrings(skin, rig, eye)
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
