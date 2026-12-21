"""Faz 4 kıyafet geometrisi: kadın elbisesinin eteği ve dökümü (bol kesim).

MakeHuman'ın `toigo_fisherman_sweater` örgüsü vücuda yapışık bir kazaktır: göğüs çizgisini birebir izler, etek
kalçanın üstünde biter. Öğretmen elbisesi (Türkmen köýnegi) bol kesimli, uzun bir elbisedir. Bu modül:

  extend_skirt  kazağın alt kenarından aşağı, kesim düzleminin altına kadar düz/hafif A kesim etek örer
                (yeni halkalar; UV'ler üstteki kazak adasının aynı yoğunlukta devamı, ağırlık kalçaya geçer)
  loosen        gövde kumaşını dökümlü yapar: her yükseklikte kesit dışbükey zarfa çekilir (göğüsler arası ve
                göğüs altı boşluklar dolar), dikeyde gergin kumaş zarfı (göğüs ucundan eteğe düz, yumuşak hat;
                Faz 5a), her yere birkaç mm bolluk; kollar deri profilinden düz düşen hafif bol tüp (Faz 5a).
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
    # Faz 5a: etek UV'si üstteki kazak yüzünün UV adasının devamı (aynı doku yoğunluğu, dikişsiz).
    # Her alt kenar kenarı (j, j+1) için üstündeki yüzden iki köşenin UV'si ve "aşağı" yönü (kenara dik,
    # yüz merkezinden uzağa) alınır; yoğunluk = UV uzunluğu / 3B uzunluk. Önceden etek halkaları alt kenar
    # köşesinin tek bir UV'sini kopyalıyordu: dikey çizgili gerilmiş doku, yan dikişte adalar arası
    # atlayan yüzler ve belde belirgin doku/renk kesiği.
    n_h = len(hem)
    col_uv, col_down, col_dens = [], [], []
    for j in range(n_h):
        va, vb = bm.verts[hem[j]], bm.verts[hem[(j + 1) % n_h]]
        fs = [f for f in va.link_faces if vb in f.verts]
        if not fs:
            col_uv.append(None)
            col_down.append(None)
            col_dens.append(None)
            continue
        f = fs[0]
        ua = next(np.array(lp[uvl].uv) for lp in f.loops if lp.vert == va)
        ub = next(np.array(lp[uvl].uv) for lp in f.loops if lp.vert == vb)
        fc = np.mean([np.array(lp[uvl].uv) for lp in f.loops], axis=0)
        e = ub - ua
        d = np.array([e[1], -e[0]])
        d /= max(np.linalg.norm(d), 1e-12)
        if d @ (fc - (ua + ub) / 2) > 0:
            d = -d
        L3 = np.linalg.norm(co[hem[(j + 1) % n_h]] - co[hem[j]])
        col_uv.append((ua, ub))
        col_down.append(d)
        col_dens.append(np.linalg.norm(e) / max(L3, 1e-6))
    # yoğunluk: komşu sütunlarda yumuşatılmış (aynı ada içinde)
    dens_ok = [x for x in col_dens if x is not None]
    med = float(np.median(dens_ok)) if dens_ok else 1.0

    def _same(j0, j1):
        """j0 sütununun sağ köşesi ile j1 sütununun sol köşesi aynı UV'de mi (aynı ada)."""
        if col_uv[j0] is None or col_uv[j1] is None:
            return False
        return np.linalg.norm(col_uv[j0][1] - col_uv[j1][0]) < 1e-5

    # köşe başına (sütun içinde) aşağı yön ve yoğunluk: aynı adadaki komşu sütunla ortalanır
    vert_down = {}
    for j in range(n_h):
        if col_uv[j] is None:
            continue
        for side, jj in ((0, (j - 1) % n_h), (1, (j + 1) % n_h)):
            d = col_down[j].copy()
            dn = col_dens[j]
            if side == 0 and _same(jj, j):
                d, dn = d + col_down[jj], 0.5 * (dn + col_dens[jj])
            if side == 1 and _same(j, jj):
                d, dn = d + col_down[jj], 0.5 * (dn + col_dens[jj])
            d /= max(np.linalg.norm(d), 1e-12)
            # uçuk değerler (çok kısa kenar) medyana çekilir
            dn = float(np.clip(dn, 0.6 * med, 1.6 * med))
            vert_down[(j, side)] = (d, dn)
    hem_w = {i: dict(bm.verts[i][dl].items()) for i in hem}
    hips_g = outfit.vertex_groups[P + "Hips"].index if P + "Hips" in outfit.vertex_groups else \
        outfit.vertex_groups.new(name=P + "Hips").index
    prev = [bm.verts[i] for i in hem]
    mat_idx = prev[0].link_faces[0].material_index if prev[0].link_faces else 0
    arc = np.zeros(n_h)          # alt kenardan aşağı sütun boyunca 3B yay uzunluğu
    prev_co = co[hem].copy()
    prev_arc = arc.copy()
    added = 0
    env = np.zeros(nb)           # Faz 8a: kalçadan aşağı düz düşüş (her açıda yukarıdaki en geniş deri + bolluk)
    for k in range(1, n_rings + 1):
        t = k / n_rings
        z = z_top + (z_end - z_top) * t
        band = (np.abs(sco[:, 2] - z) < 0.02) & (sarm < 0.5)
        if band.any():
            th_s, r_s = _polar(sco[band], centre)
            body = _hull_radius(th_s, r_s, nb)
        else:
            body = np.zeros(nb)
        if C.get("skirt_straight"):
            env = np.maximum(env, body)
            body = env
        ring = []
        ring_uv = []             # yeni köşelerin dünya konumu (yay uzunluğu için)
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
            ring_uv.append((x, y, zz))
            added += 1
        n = len(hem)
        ring_co = np.array(ring_uv)
        cur_arc = prev_arc + np.linalg.norm(ring_co - prev_co, axis=1)
        for j in range(n):
            a, b = prev[j], prev[(j + 1) % n]
            c, d = ring[(j + 1) % n], ring[j]
            if j == n - 1 and not closed:
                continue
            f = bm.faces.new((a, b, c, d))
            f.material_index = mat_idx
            f.smooth = True
            if col_uv[j] is None:
                continue
            jl, jr = j, (j + 1) % n
            dl_, nl_ = vert_down[(j, 0)]
            dr_, nr_ = vert_down[(j, 1)]
            uvs = (col_uv[j][0] + dl_ * nl_ * prev_arc[jl], col_uv[j][1] + dr_ * nr_ * prev_arc[jr],
                   col_uv[j][1] + dr_ * nr_ * cur_arc[jr], col_uv[j][0] + dl_ * nl_ * cur_arc[jl])
            for lp_, uv in zip(f.loops, uvs):
                lp_[uvl].uv = (float(uv[0]), float(uv[1]))
        prev = ring
        prev_co, prev_arc = ring_co, cur_arc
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


def _concave_majorant(z, r):
    """r(z) noktalarının en küçük içbükey üst zarfı (gergin kumaş: tümsekten tümseğe düz hat), z'de."""
    pts = list(zip(z, r))
    up = []
    for p in pts:                       # z artan
        while len(up) >= 2:
            (x0, y0), (x1, y1) = up[-2], up[-1]
            if (x1 - x0) * (p[1] - y0) - (y1 - y0) * (p[0] - x0) >= 0:
                up.pop()
            else:
                break
        up.append(p)
    ux, uy = np.array(up).T
    return np.interp(z, ux, uy)


def _gauss_kernel(sig):
    kk = np.arange(-int(3 * sig) - 1, int(3 * sig) + 2)
    kv = np.exp(-0.5 * (kk / max(sig, 1e-6)) ** 2)
    return kv / kv.sum()


def _smooth2(a, sig_z, sig_t):
    """(z, θ) ızgarasında Gauss: z'de kenar uzatma, θ'da çevrimsel."""
    kz, kt = _gauss_kernel(sig_z), _gauss_kernel(sig_t)
    pz, pt = len(kz) // 2, len(kt) // 2
    a = np.stack([np.convolve(np.pad(a[:, i], pz, mode="edge"), kz, "valid") for i in range(a.shape[1])], 1)
    a = np.stack([np.convolve(np.pad(a[k], pt, mode="wrap"), kt, "valid") for k in range(a.shape[0])], 0)
    return a


def _bilinear(grid, fz, ft):
    """grid[nz, nb]: fz kesirli dilim (kenarda sabit), ft kesirli açı bölmesi (çevrimsel)."""
    nz, nb = grid.shape
    fz = np.clip(fz, 0, nz - 1)
    z0 = np.minimum(np.floor(fz).astype(int), nz - 2) if nz > 1 else np.zeros(len(fz), int)
    wz = fz - z0
    t0 = np.floor(ft).astype(int)
    wt = ft - t0
    t0 %= nb
    t1 = (t0 + 1) % nb
    z1 = np.minimum(z0 + 1, nz - 1)
    return ((1 - wz) * ((1 - wt) * grid[z0, t0] + wt * grid[z0, t1])
            + wz * ((1 - wt) * grid[z1, t0] + wt * grid[z1, t1]))


def loosen(outfit, rig, skin=None):
    """Gövde kumaşını dökümlü yapar, kolları düz düşen bol kol yapar (yalnız köşe taşır).

    Faz 5a: önceki sürüm göğüs altından aşağı dik bir "perde" ve 1,5 cm'lik dilimlerde basamaklı hedef
    kullanıyordu: göğüs altında yatay çıkıntı/çizgi ve kutu gibi düz göğüs. Şimdi her açıda kesit
    yarıçapının dikeyde en küçük içbükey üst zarfı (gergin kumaş: göğüs ucundan eteğe düz hat, göğüs altı
    boşluğu yumuşak dolar) alınır, (z, θ)'da Gauss ile yuvarlatılır ve köşeler çift doğrusal enterpolasyonla
    taşınır (basamak yok)."""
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
    zs = z_lo + np.arange(nz) * dz
    torso = arm < 0.5
    # her dilimde kesitin dışbükey zarfı
    hull = np.full((nz, nb), np.nan)
    for k in range(nz):
        s = torso & (np.abs(z - zs[k]) < dz * 0.75)
        if s.sum() > 8:
            hull[k] = _hull_radius(theta[s], r[s], nb)
    for k in range(nz):              # boş dilimler komşudan
        if np.isnan(hull[k]).all():
            j = k - 1 if k > 0 and not np.isnan(hull[k - 1]).all() else min(nz - 1, k + 1)
            hull[k] = hull[j]
    ang = (np.arange(nb) + 0.5) / nb * 2 * np.pi - np.pi
    a = np.abs(ang)
    fd, bd = math.radians(C["front_deg"]), math.radians(C["back_deg"])
    # gergin döküm payı açıya göre: önde tam, yanlarda az (kollar gövdeye yakın), arkada çoğu
    hang_w = np.where(a < fd, 1.0, np.where(a > bd, C["back_hang"], C["side_hang"]))
    hang_w = np.convolve(np.pad(hang_w, 4, mode="wrap"), np.ones(9) / 9, "valid")
    # yanlarda zarf koltuk altının altından başlar (omuz/kol başı yanda zarfa katılmaz)
    pit_z = min((rig.matrix_world @ rig.data.bones[P + sd + "Arm"].head_local).z for sd in ("Left", "Right")) \
        - C["pit_drop"]
    k_pit = int(np.searchsorted(zs, pit_z))
    # zarf kalça hizasında biter: altında etek kendi A kesimiyle açılır (zarf eteğin alt ucuna uzanınca karın
    # önü ve yanlar 1 cm dışarı çıkıp önde birleşen/yana sarkan kollarla çakışıyordu)
    k_low = int(np.searchsorted(zs, hips.z + C["drape_low"]))
    side_w = np.clip((a - fd) / math.radians(15), 0, 1) * np.clip((bd - a) / math.radians(15), 0, 1)
    tgt = hull.copy()
    for i in range(nb):
        full = hull[:, i].copy()
        full[k_low:] = _concave_majorant(zs[k_low:], hull[k_low:, i])
        low = hull[:, i].copy()
        if k_pit - k_low > 2:
            low[k_low:k_pit] = _concave_majorant(zs[k_low:k_pit], hull[k_low:k_pit, i])
        m = full * (1 - side_w[i]) + low * side_w[i]
        tgt[:, i] = hull[:, i] + (m - hull[:, i]) * hang_w[i] * C["drape_fill"]
    # yuvarlatma: Gauss, her adımda zarfın dışında kalır (göğüs hattı yumuşak, köşe/çizgi yok)
    sig_z = C["vertical_smooth"] / dz
    for _ in range(4):
        tgt = _smooth2(np.maximum(tgt, hull), sig_z, 1.5)
    tgt = np.maximum(tgt, hull)
    if os.environ.get("DRAPE_DEBUG"):
        for k in range(0, nz, 2):
            print("DBG z %.3f hull %s tgt %s" % (zs[k], np.round(100 * hull[k, ::9], 1), np.round(100 * tgt[k, ::9], 1)))
    # köşeleri hedefe taşı (çift doğrusal): yalnız dışa; kola/yakaya yakın yerlerde etki azalır
    fz = (z - z_lo) / dz
    ft = (theta + np.pi) / (2 * np.pi) * nb - 0.5
    target = _bilinear(tgt, fz, ft) + C["ease"]
    w = np.clip(1.0 - arm / 0.5, 0, 1)
    w *= np.clip((z_hi - z) / 0.04, 0, 1)                    # yaka korunur
    newr = r + np.maximum(target - r, 0.0) * w
    nco = co.copy()
    nco[:, 0] = centre[0] + np.sin(theta) * newr
    nco[:, 1] = centre[1] - np.cos(theta) * newr
    if skin is not None:
        _sleeves(outfit, rig, skin, co, nco)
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


def _arm_frame(p0, p1):
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    u = np.cross(ax, [0.0, 0.0, 1.0])
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(ax, [0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    return ax, u, np.cross(ax, u)


def _arm_param(pts, S0, E, W):
    """Kol zinciri (omuz eklemi S0 -> dirsek E -> bilek W) boyunca yay s, eksene dik yarıçap ve açı φ."""
    a1, u1, v1 = _arm_frame(S0, E)
    a2, u2, v2 = _arm_frame(E, W)
    L1 = np.linalg.norm(E - S0)
    fore = (pts - E) @ a2 >= 0
    s = np.where(fore, L1 + (pts - E) @ a2, (pts - S0) @ a1)
    base = np.where(fore[:, None], E + np.outer((pts - E) @ a2, a2), S0 + np.outer((pts - S0) @ a1, a1))
    rad = pts - base
    ru = np.where(fore, rad @ u2, rad @ u1)
    rv = np.where(fore, rad @ v2, rad @ v1)
    return s, np.hypot(ru, rv), np.arctan2(rv, ru), rad


def _sleeves(outfit, rig, skin, co, nco):
    """Faz 5a: kol kumaşı deri profilinden düz düşen hafif bol tüp. Önceki kol kazağın vücuda yapışık
    kolunu izliyordu (deltoid/biseps şişkinliği). Hedef yarıçap = deri + bolluk; bilekten yukarı doğru
    en büyük değer taşınır (kumaş dirsekte daralıp yeniden genişlemez), s ve φ'de Gauss ile yumuşatılır.
    Kumaşın kendi katmanları (manşet kıvrığı) korunur: kaydırma, kolun mevcut dış zarfından hedefe farktır."""
    C = S.DRESS
    sco = G.world_coords(skin)
    ds, nphi = 0.01, 24
    for side in ("Left", "Right"):
        S0 = np.array(rig.matrix_world @ rig.data.bones[P + side + "Arm"].head_local)
        E = np.array(rig.matrix_world @ rig.data.bones[P + side + "ForeArm"].head_local)
        W = np.array(rig.matrix_world @ rig.data.bones[P + side + "Hand"].head_local)
        L = np.linalg.norm(E - S0) + np.linalg.norm(W - E)
        gw = G.group_sum(outfit, lambda n, sd=side: n in (P + sd + "Arm", P + sd + "ForeArm", P + sd + "Hand"))
        sel = gw > 0.02
        sk_w = G.group_sum(skin, lambda n, sd=side: n in (P + sd + "Arm", P + sd + "ForeArm"))
        s_k, r_k, f_k, _ = _arm_param(sco[sk_w > 0.5], S0, E, W)
        s_o, r_o, f_o, rad_o = _arm_param(co[sel], S0, E, W)
        ns = int(math.ceil((L + 0.06) / ds)) + 1
        s0 = -0.06

        def grid(s_, r_, f_, mask):
            g = np.full((ns, nphi), np.nan)
            si = np.clip(np.round((s_ - s0) / ds).astype(int), 0, ns - 1)
            fi = ((f_ + np.pi) / (2 * np.pi) * nphi).astype(int) % nphi
            for a_, b_, rr in zip(si[mask], fi[mask], r_[mask]):
                if np.isnan(g[a_, b_]) or rr > g[a_, b_]:
                    g[a_, b_] = rr
            # boşlar: önce s boyunca, sonra φ boyunca doğrusal
            for j in range(nphi):
                ok = ~np.isnan(g[:, j])
                if ok.sum() >= 2:
                    g[:, j] = np.interp(np.arange(ns), np.nonzero(ok)[0], g[ok, j])
            for i in range(ns):
                ok = ~np.isnan(g[i])
                if ok.sum() >= 2:
                    idx = np.nonzero(ok)[0]
                    g[i] = np.interp(np.arange(nphi), idx, g[i, idx], period=nphi)
                elif ok.sum() == 1:
                    g[i] = g[i, ok][0]
            return g

        skin_g = grid(s_k, r_k, f_k, (r_k < 0.09) & (s_k > s0) & (s_k < L - 0.01))
        cur_g = grid(s_o, r_o, f_o, r_o < 0.11)
        if np.isnan(skin_g).any() or np.isnan(cur_g).any():
            print("KOL: %s profil eksik, atlandı" % side)
            continue
        t_s = np.clip((s0 + np.arange(ns) * ds) / L, 0, 1)
        ease = C["sleeve_ease_upper"] * (1 - t_s) + C["sleeve_ease_lower"] * t_s
        base = skin_g + ease[:, None]
        # bilekten omza: kumaş aşağı düz düşer (yukarıda daralma yok); dirsekten yukarı en çok
        # sleeve_taper (m/m) kadar genişler -> hafif konik, şişkinliksiz tüp
        tgt = base.copy()
        for i in range(ns - 2, -1, -1):
            tgt[i] = np.maximum(base[i], tgt[i + 1] - C["sleeve_taper"] * ds)
        # açıda tek biçimli kesit (yuvarlak, kas çıkıntısı yok): her s'de φ ortalamasına çekilir
        tgt = tgt * (1 - C["sleeve_round"]) + tgt.mean(1, keepdims=True) * C["sleeve_round"]
        for _ in range(4):
            tgt = _smooth2(np.maximum(tgt, skin_g + C["sleeve_min_gap"]), 3.0, 1.0)
        tgt = np.maximum(tgt, skin_g + C["sleeve_min_gap"])
        cur_s = _smooth2(cur_g, 1.0, 0.5)
        delta = tgt - cur_s
        fs = (s_o - s0) / ds
        ff = (f_o + np.pi) / (2 * np.pi) * nphi - 0.5
        d = _bilinear(delta, fs, ff)
        # omuz ekleminden aşağı 7 cm'de devreye girer; kol ağırlığı az olan (koltuk altı/omuz) köşelerde azalır
        b = np.clip(s_o / 0.07, 0, 1) ** 2 * (3 - 2 * np.clip(s_o / 0.07, 0, 1)) * np.clip(gw[sel] / 0.7, 0, 1)
        dirn = rad_o / np.maximum(r_o, 1e-6)[:, None]
        idx = np.nonzero(sel)[0]
        nco[idx] += dirn * (d * b)[:, None]
        c_up = 2 * np.pi * tgt[(np.arange(ns) * ds + s0 > 0.05) & (np.arange(ns) * ds + s0 < np.linalg.norm(E - S0))].mean(1).max()
        c_lo = 2 * np.pi * tgt[(np.arange(ns) * ds + s0 > np.linalg.norm(E - S0) + 0.02)].mean(1).max()
        print("KOL %s: hedef çevre üst kol %.1f cm, ön kol %.1f cm (oran %.2f); kaydırma ort %.1f mm, en çok %.1f mm"
              % (side, 100 * c_up, 100 * c_lo, c_up / c_lo, 1000 * np.abs(d * b).mean(), 1000 * np.abs(d * b).max()))


def repack_uv(outfit, cut_z, aspect=2.0, margin=0.006):
    """Elbise UV'si: adalar 3B alanlarına göre aynı ölçeğe getirilir (average_islands_scale), atlas bölgesi
    en/boy oranına (2:1 piksel) göre v ölçeklenir ve döndürmeden paketlenir. Alt kapak (tek noktaya
    eşlenmiş düz disk) pakete katılmaz, en alttaki kumaş yüzünün UV'sini alır."""
    import bpy
    me = outfit.data
    co = G.world_coords(outfit)
    cap = np.zeros(len(me.polygons), bool)
    for p in me.polygons:
        vz = co[list(p.vertices), 2]
        cap[p.index] = vz.max() < cut_z + 0.006 and abs(p.normal.z) > 0.95
    G.set_active(outfit)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for p in me.polygons:
        p.select = not cap[p.index]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = me.uv_layers[0].data
    a = np.empty(len(uv) * 2)
    uv.foreach_get("uv", a)
    a = a.reshape(-1, 2)
    a[:, 1] *= aspect
    uv.foreach_set("uv", a.ravel())
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=False, margin=margin, shape_method='CONCAVE')
    bpy.ops.object.mode_set(mode='OBJECT')
    uv.foreach_get("uv", a.ravel())
    # kapak: en alttaki kumaş yüzünün UV'si
    low = min((p for p in me.polygons if not cap[p.index]), key=lambda p: co[list(p.vertices), 2].mean())
    u0 = a[low.loop_start].copy()
    for p in me.polygons:
        if cap[p.index]:
            for li in p.loop_indices:
                a[li] = u0
    uv.foreach_set("uv", a.ravel())
    me.update()
    # rapor: ada başına doku yoğunluğu (piksel/m, 2048 genişlik) yayılımı
    tri_d = []
    for p in me.polygons:
        if cap[p.index] or len(p.vertices) < 3:
            continue
        l = list(p.loop_indices)
        v = list(p.vertices)
        A3 = np.linalg.norm(np.cross(co[v[1]] - co[v[0]], co[v[2]] - co[v[0]])) / 2
        u = a[l] * np.array([1.0, 1.0 / aspect])
        A2 = abs(np.cross(u[1] - u[0], u[2] - u[0])) / 2
        if A3 > 1e-6:
            tri_d.append(math.sqrt(A2 / A3) * 2048)
    tri_d = np.array(tri_d)
    print("UV: %d kapak yüzü; doku yoğunluğu px/m medyan %.0f, %%10-%%90 %.0f-%.0f; kapsam u %.3f-%.3f v %.3f-%.3f"
          % (int(cap.sum()), np.median(tri_d), np.percentile(tri_d, 10), np.percentile(tri_d, 90),
             a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max()))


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
