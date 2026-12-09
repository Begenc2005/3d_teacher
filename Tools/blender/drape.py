"""Faz 4 kıyafet geometrisi: kadın elbisesinin eteği ve dökümü (bol kesim).

MakeHuman'ın `toigo_fisherman_sweater` örgüsü vücuda yapışık bir kazaktır: göğüs çizgisini birebir izler, etek
kalçanın üstünde biter. Öğretmen elbisesi (Türkmen köýnegi) bol kesimli, uzun bir elbisedir. Bu modül:

  extend_skirt  kazağın alt kenarından aşağı, kesim düzleminin altına kadar düz/hafif A kesim etek örer
                (yeni halkalar; UV'ler alt kenardakilerden: kadife dikey yönde akar, ağırlık kalçaya geçer)
  loosen        gövde kumaşını dökümlü yapar: her yükseklikte kesit dışbükey zarfa çekilir (göğüsler arası ve
                göğüs altı boşluklar dolar), önde kumaş göğüs hizasından aşağı neredeyse dik düşer (yapışık
                göğüs altı yok), her yere birkaç mm bolluk; kollar biraz bol.
Yalnız köşeler taşınır (üçgen sayısı değişmez), ağırlıklar korunur.
"""
import math
import os

import bmesh
import numpy as np
from mathutils import Vector

import geo_utils as G
import teacher_spec as S

P = S.BONE_PREFIX
ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")


def _arm_weight(obj):
    return G.group_sum(obj, lambda n: n.startswith(P) and any(k in n for k in ARM_KEYS))


def _boundary_loops(obj, select):
    """select(index) True olan sınır köşelerinden kapalı halkalar (sıralı köşe indeksleri)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    adj = {}
    for e in bm.edges:
        if e.is_boundary:
            a, b = e.verts[0].index, e.verts[1].index
            if select(a) and select(b):
                adj.setdefault(a, []).append(b)
                adj.setdefault(b, []).append(a)
    bm.free()
    loops, seen = [], set()
    for start in adj:
        if start in seen:
            continue
        loop = [start]
        seen.add(start)
        prev, cur = None, start
        while True:
            nxt = [n for n in adj[cur] if n != prev and n not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            loop.append(cur)
            seen.add(cur)
        loops.append((loop, len(loop) > 2 and start in adj[loop[-1]]))
    return loops


def _polar(co, centre):
    dx, dy = co[:, 0] - centre[0], co[:, 1] - centre[1]
    return np.arctan2(dx, -dy), np.hypot(dx, dy)    # 0 = ön (-Y), + = karakterin solu (+X)


def _envelope(theta, r, nbins, fill=True):
    """Açıya göre en dış yarıçap (fill: boş bölmeler komşulardan)."""
    b = ((theta + np.pi) / (2 * np.pi) * nbins).astype(int) % nbins
    env = np.full(nbins, np.nan)
    for i in range(nbins):
        s = b == i
        if s.any():
            env[i] = r[s].max()
    for _ in range(nbins if fill else 0):
        m = np.isnan(env)
        if not m.any():
            break
        env = np.where(m, np.nanmean(np.stack([np.roll(env, 1), np.roll(env, -1)]), 0), env)
    return env


def _hull_radius(theta, r, nbins):
    """Kesitin dışbükey zarfının açıya göre yarıçapı (merkez zarfın içinde)."""
    # boş bölmeler zarfa katılmaz: kesişim kirişten bulunur (boş bölmeyi komşu yarıçapla doldurmak
    # seyrek dilimlerde önü yan yarıçapa şişiriyordu)
    env = _envelope(theta, r, nbins, fill=False)
    ang = (np.arange(nbins) + 0.5) / nbins * 2 * np.pi - np.pi
    ok = ~np.isnan(env)
    if ok.sum() < 3:
        return _envelope(theta, r, nbins)
    pts = np.stack([np.sin(ang) * env, -np.cos(ang) * env], -1)[ok]
    # Andrew monotone zinciri
    order = np.lexsort((pts[:, 1], pts[:, 0]))
    P_ = pts[order]

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in P_:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(tuple(p))
    for p in P_[::-1]:
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(tuple(p))
    hull = np.array(lower[:-1] + upper[:-1])
    # her açı için ışın-zarf kesişimi
    out = np.zeros(nbins)
    for i, a in enumerate(ang):
        d = np.array([math.sin(a), -math.cos(a)])
        best = env[i] if ok[i] else 0.0
        for j in range(len(hull)):
            p0, p1 = hull[j], hull[(j + 1) % len(hull)]
            e = p1 - p0
            den = d[0] * (-e[1]) - d[1] * (-e[0])
            if abs(den) < 1e-12:
                continue
            t = (p0[0] * (-e[1]) - p0[1] * (-e[0])) / den
            u = (d[0] * p0[1] - d[1] * p0[0]) / den
            if t > 0 and -1e-6 <= u <= 1 + 1e-6:
                best = max(best, t)
        out[i] = best
    return out


def _bin(theta, nbins):
    return ((theta + np.pi) / (2 * np.pi) * nbins).astype(int) % nbins


def extend_skirt(outfit, skin, rig, cut_z):
    """Kazağın alt kenarından cut_z'nin 2 cm altına kadar etek örer. Döndürür: eklenen köşe sayısı."""
    C = S.DRESS
    hips = rig.matrix_world @ rig.data.bones[P + "Hips"].head_local
    centre = (0.0, hips.y)
    co = G.world_coords(outfit)
    arm = _arm_weight(outfit)
    loops = _boundary_loops(outfit, lambda i: arm[i] < 0.5 and co[i, 2] < hips.z + 0.15)
    loops = [l for l in loops if len(l[0]) > 12]
    if not loops:
        print("ETEK: alt kenar bulunamadı")
        return 0
    hem, closed = max(loops, key=lambda l: len(l[0]))
    hz = co[hem, 2]
    print("ETEK: alt kenar %d köşe (kapalı %s), z %.3f..%.3f" % (len(hem), closed, hz.min(), hz.max()))
    # kalça/uyluk derisi kesitleri (kol değil)
    sco = G.world_coords(skin)
    sarm = _arm_weight(skin)
    z_end = cut_z - 0.02
    nb = 72
    th_h, r_h = _polar(co[hem], centre)
    z_top = hz.min()
    n_rings = max(2, int(math.ceil((z_top - z_end) / C["ring_step"])))
    mw_inv = np.array(outfit.matrix_world.inverted())
    me = outfit.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    uvl = bm.loops.layers.uv[0]
    dl = bm.verts.layers.deform.verify()
    # alt kenar köşelerinin UV'si (köşeye bağlı herhangi bir döngüden)
    hem_uv = {}
    for i in hem:
        for lp in bm.verts[i].link_loops:
            hem_uv[i] = tuple(lp[uvl].uv)
            break
    hem_w = {i: dict(bm.verts[i][dl].items()) for i in hem}
    hips_g = outfit.vertex_groups[P + "Hips"].index if P + "Hips" in outfit.vertex_groups else \
        outfit.vertex_groups.new(name=P + "Hips").index
    prev = [bm.verts[i] for i in hem]
    mat_idx = prev[0].link_faces[0].material_index if prev[0].link_faces else 0
    prev_uv = [hem_uv[i] for i in hem]
    added = 0
    for k in range(1, n_rings + 1):
        t = k / n_rings
        z = z_top + (z_end - z_top) * t
        band = (np.abs(sco[:, 2] - z) < 0.02) & (sarm < 0.5)
        if band.any():
            th_s, r_s = _polar(sco[band], centre)
            body = _hull_radius(th_s, r_s, nb)
        else:
            body = np.zeros(nb)
        ring = []
        ring_uv = []
        for j, i in enumerate(hem):
            th = th_h[j]
            r = max(r_h[j] + C["flare"] * (z_top - z), body[_bin(np.array([th]), nb)[0]] + C["skirt_ease"])
            # aşağı doğru belirginleşen yumuşak etek kıvrımları (siluette kumaş hissi)
            r += C["skirt_fold"] * t * (0.5 + 0.5 * math.sin(C["skirt_folds"] * th + 0.7))
            x = centre[0] + math.sin(th) * r
            y = centre[1] - math.cos(th) * r
            # alt kenarın kendi yüksekliği farkı yumuşakça kaybolur (düz kesim)
            zz = z + (co[i, 2] - z_top) * (1 - t)
            lp = mw_inv @ np.array([x, y, zz, 1.0])
            v = bm.verts.new(Vector(lp[:3]))
            # ağırlık: alt kenarınkinden kalçaya geçiş
            for g, w in hem_w[i].items():
                v[dl][g] = w * (1 - t)
            v[dl][hips_g] = v[dl].get(hips_g, 0.0) + t
            ring.append(v)
            u0, v0 = hem_uv[i]
            ring_uv.append((u0, v0 - C["uv_drop"] * t))
            added += 1
        n = len(hem)
        for j in range(n):
            a, b = prev[j], prev[(j + 1) % n]
            c, d = ring[(j + 1) % n], ring[j]
            if j == n - 1 and not closed:
                continue
            f = bm.faces.new((a, b, c, d))
            f.material_index = mat_idx
            f.smooth = True
            for lp_, uv in zip(f.loops, (prev_uv[j], prev_uv[(j + 1) % n], ring_uv[(j + 1) % n], ring_uv[j])):
                lp_[uvl].uv = uv
        prev, prev_uv = ring, ring_uv
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()
    _fix_new_normals(outfit, len(co), centre)
    # alt kenar kıvrığı (içe dönük dikiş payı) düzleşsin: birleşim bandında tam Laplace
    co2 = G.world_coords(outfit)
    arm2 = _arm_weight(outfit)
    band = (co2[:, 2] > z_top - 0.035) & (co2[:, 2] < hz.max() + 0.03) & (arm2 < 0.3)
    _relax(outfit, band, C["hem_smooth"], tangential=False)
    print("ETEK: %d halka, %d köşe, alt z %.3f" % (n_rings, added, z_end))
    return added


def _fix_new_normals(obj, first_new, centre):
    """Yeni yüzlerin normali merkezden dışa bakmıyorsa çevir."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    mw = obj.matrix_world
    flip = []
    for f in bm.faces:
        if any(v.index >= first_new for v in f.verts):
            c = mw @ f.calc_center_median()
            n = (mw.to_3x3() @ f.normal)
            out = Vector((c.x - centre[0], c.y - centre[1], 0.0))
            if n.dot(out) < 0:
                flip.append(f)
    if flip:
        bmesh.ops.reverse_faces(bm, faces=flip)
    bm.to_mesh(me)
    bm.free()
    me.update()


def loosen(outfit, rig):
    """Gövde kumaşını dökümlü yapar (yalnız köşe taşır)."""
    C = S.DRESS
    hips = rig.matrix_world @ rig.data.bones[P + "Hips"].head_local
    neck = rig.matrix_world @ rig.data.bones[P + "Neck"].head_local
    centre = (0.0, hips.y)
    co = G.world_coords(outfit)
    arm = _arm_weight(outfit)
    theta, r = _polar(co, centre)
    z = co[:, 2]
    nb = 72
    dz = 0.015
    z_lo, z_hi = z.min(), neck.z - C["collar_keep"]
    nz = int(math.ceil((z_hi - z_lo) / dz)) + 1
    torso = arm < 0.5
    # her dilimde kesitin dışbükey zarfı
    hull = np.full((nz, nb), np.nan)
    for k in range(nz):
        zc = z_lo + k * dz
        s = torso & (np.abs(z - zc) < dz * 0.75)
        if s.sum() > 8:
            hull[k] = _hull_radius(theta[s], r[s], nb)
    for k in range(nz):              # boş dilimler komşudan
        if np.isnan(hull[k]).all():
            j = k - 1 if k > 0 and not np.isnan(hull[k - 1]).all() else min(nz - 1, k + 1)
            hull[k] = hull[j]
    # önde (|θ| < front_deg) kumaş göğüsten aşağı dik düşer: yukarıdan aşağı en dış yarıçap, hafif içe eğimle
    hang = hull.copy()
    ang = (np.arange(nb) + 0.5) / nb * 2 * np.pi - np.pi
    # dik düşüş ağırlığı açıya göre: önde tam (göğüsten aşağı), yanlarda az (kollar yakın), arkada çoğu
    # (kürek kemiklerinden aşağı)
    a = np.abs(ang)
    fd, bd = math.radians(C["front_deg"]), math.radians(C["back_deg"])
    hang_w = np.where(a < fd, 1.0, np.where(a > bd, C["back_hang"], C["side_hang"]))
    hang_w = np.convolve(np.pad(hang_w, 4, mode="wrap"), np.ones(9) / 9, "valid")
    for k in range(nz - 2, -1, -1):
        drop = hang[k + 1] - C["hang_taper"] * dz
        hang[k] = hull[k] + (np.maximum(drop, hull[k]) - hull[k]) * hang_w
    # aşağıdan yukarı A çizgisi: kalça genişliği bele doğru yavaşça daralır (bel boşluğu dolar, etek
    # kazaktan basamakla çıkmaz)
    up_w = hang_w * C["aline_w"] + (1 - hang_w) * C["aline_side"]
    for k in range(1, nz):
        rise = hang[k - 1] - C["aline_taper"] * dz
        hang[k] = np.maximum(hang[k], hang[k] + (rise - hang[k]).clip(0) * up_w)
    # dikeyde yumuşatma (yalnız dışa): alt kenar/etek birleşimi ve göbek gibi basamaklar kaybolur
    sig = C["vertical_smooth"] / dz
    kk = np.arange(-int(3 * sig), int(3 * sig) + 1)
    kv = np.exp(-0.5 * (kk / sig) ** 2)
    kv /= kv.sum()
    for _ in range(2):
        sm = np.stack([np.convolve(np.pad(hang[:, i], len(kk) // 2, mode="edge"), kv, "valid") for i in range(nb)], 1)
        hang = np.maximum(hang, sm)
    if os.environ.get("DRAPE_DEBUG"):
        for k in range(0, nz, 2):
            print("DBG z %.3f hull %s hang %s" % (z_lo + k * dz, np.round(100 * hull[k, ::9], 1), np.round(100 * hang[k, ::9], 1)))
    # köşeleri hedefe taşı: yalnız dışa; kola/yakaya/alt kesite yakın yerlerde etki azalır
    kz = np.clip(np.round((z - z_lo) / dz).astype(int), 0, nz - 1)
    kb = _bin(theta, nb)
    target = hang[kz, kb] + C["ease"]
    w = np.clip(1.0 - arm / 0.5, 0, 1)
    w *= np.clip((z_hi - z) / 0.04, 0, 1)                    # yaka korunur
    newr = r + np.maximum(target - r, 0.0) * w
    # kollar: biraz bol (kol ekseninden dışa)
    nco = co.copy()
    nco[:, 0] = centre[0] + np.sin(theta) * newr
    nco[:, 1] = centre[1] - np.cos(theta) * newr
    if C["sleeve_ease"] > 0:
        for side in ("Left", "Right"):
            for a_, b_ in (("Arm", "ForeArm"), ("ForeArm", "Hand")):
                h = np.array(rig.matrix_world @ rig.data.bones[P + side + a_].head_local)
                t_ = np.array(rig.matrix_world @ rig.data.bones[P + side + b_].head_local)
                ax = (t_ - h) / np.linalg.norm(t_ - h)
                gw = G.group_sum(outfit, lambda n, s=side, a=a_: n == P + s + a)
                sel = gw > 0.3
                rel = co[sel] - h
                along = rel @ ax
                radial = rel - np.outer(along, ax)
                rn = np.linalg.norm(radial, axis=1, keepdims=True)
                nco[sel] += radial / np.maximum(rn, 1e-6) * C["sleeve_ease"] * np.minimum(1.0, gw[sel][:, None])
    moved = np.linalg.norm(nco - co, axis=1)
    inv = np.array(outfit.matrix_world.inverted())
    loc = nco @ inv[:3, :3].T + inv[:3, 3]
    outfit.data.vertices.foreach_set("co", loc.ravel())
    outfit.data.update()
    # hafif Laplace yumuşatması (yalnız taşınan bölge): basamak olmasın
    _relax(outfit, moved > 1e-4, C["relax_iters"])
    print("DÖKÜM: taşınan köşe %d, ortalama %.1f mm, en çok %.1f mm" % (
        int((moved > 1e-4).sum()), 1000 * moved[moved > 1e-4].mean() if (moved > 1e-4).any() else 0,
        1000 * moved.max()))


def _relax(obj, mask, iters, tangential=True):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    sel = [v for v in bm.verts if mask[v.index] and not v.is_boundary]
    for _ in range(iters):
        new = {}
        for v in sel:
            nb = [e.other_vert(v).co for e in v.link_edges]
            avg = sum(nb, Vector()) / len(nb)
            # yalnız teğet yönde (hacim korunsun)
            d = avg - v.co
            if tangential:
                d -= v.normal * d.dot(v.normal)
            new[v] = v.co + d * 0.5
        for v, p in new.items():
            v.co = p
        bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
