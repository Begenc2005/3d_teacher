"""Faz 8a1: belin altında kalça/etek silüetini düzgünleştirme (deri ve elbise).

Sorun (Faz 8a): elbisenin kalça bölgesinde köşe halkaları 3-5 cm aralıklı; siluet bu köşelerde kırılıyordu
(önden z 917'de 12,4°, yandan arkada z 1142'de 11,4°). Eğim yukarı-aşağı iki kez ileri geri dönüyordu
(yanlarda ve popo üstünde küçük tümsek). Ayrıca etek ucu halkası köşeli bir dikdörtgendi; önden etek alt köşeleri
kare görünüyordu. LOD0 bütçesinde yer olmadığı için ağ inceltilemez; köşeler taşınır.

Yöntem (dinlenme pozunda, dünya koordinatlarında):
  1. Yüzey örneklemesi: gövde ekseni (x = 0, y = Hips kemiği) etrafında her `dtheta` derece ve her `dz` metrede,
     dışarıdan eksene doğru ışın; ilk çarpma dış yüzeydir -> R(θ, z). Kollar (kol ağırlığı > 0,5 olan yüzler)
     sayılmaz.
  2. Her açı sütununda z profili düzgünleştirilir; bel kilidinin (`z_lock`) üstü hiç değişmez:
       a. Gauss yumuşatma (sigma), uçlarda doğrusal uzatma;
       b. dışbükeyleştirme: etek ucundan bükülme noktasına (`z_infl`, belin hemen altı) kadar profilin en küçük
          içbükey üst zarfı (popo/kalça tek yay olur, aradaki çukur/tümsek kalkar), ağırlık `convex(θ)`; önde
          (karın ve uyluk hattı) 0;
       c. cezalı en küçük kareler (`smooth_len` ölçeğinde ikinci türev cezası), kilitteki ilk sıralar sabit (C1
          bağlantı); etek (`skirt_hold` altı) yüksek uyum ağırlığıyla yerinde, arka sektörde bel altı düşük uyum
          ağırlığıyla (`waist_fit`);
       d. hacim: kalça bandındaki (`vol_band`) kesit alanı (r²) sütun başına korunur (`vol_gain` kadar fazlası);
       e. kilidin `lock_taper` altından kilide doğru sonuç özgüne yaklaşır (bel kesiti bu sıralardan aradeğerlenir).
  3. Etek ucu: son `hem_len` metrede halka şekli elipse doğru (`hem_round`) ve uçta `hem_in` kadar içeri
     (yuvarlak etek alt köşesi).
  4. Köşeler: kendi (θ, z) konumlarındaki ΔR = R_yeni - R_eski kadar eksenden dışa/içe taşınır (çift doğrusal
     aradeğer). Kıvrımlar (θ yönündeki değişim) korunur, yalnız z yönündeki kırıklar gider. Kol ağırlıklı köşeler
     taşınmaz; LOD1 aynı hedef yüzeye (LOD0'dan) oturtulur.
  5. Seyrek ağda kırılma köşe sıralarında toplanır: sil_fair.limit dört siluet hattını (önden sol/sağ, yandan
     ön/arka) 5 mm'lik ölçüm parçaları düzeyinde sınırlar (her LOD kendi ağında).
Ayarlar: teacher_spec.HIP_FAIR.
"""
import numpy as np

ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")


def _smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def arm_weights(obj, prefix):
    idx = {g.index for g in obj.vertex_groups if g.name.startswith(prefix) and any(k in g.name for k in ARM_KEYS)}
    out = np.zeros(len(obj.data.vertices))
    for v in obj.data.vertices:
        out[v.index] = sum(g.weight for g in v.groups if g.group in idx)
    return out


def _gauss(r, dz, sigma):
    """Gauss yumuşatma; uçlarda doğrusal uzatma (eğim korunur)."""
    if sigma <= 0:
        return r.copy()
    h = max(1, int(round(3 * sigma / dz)))
    k = np.exp(-0.5 * (np.arange(-h, h + 1) * dz / sigma) ** 2)
    k /= k.sum()
    n = len(r)
    m = min(4, n - 1)
    s0 = (r[m] - r[0]) / m
    s1 = (r[-1] - r[-1 - m]) / m
    pad = np.concatenate([r[0] - s0 * np.arange(h, 0, -1), r, r[-1] + s1 * np.arange(1, h + 1)])
    return np.convolve(pad, k, "valid")


def _upper_concave_hull(x, y):
    """(x artan) noktalarının en küçük içbükey üst zarfı, x'te değerlenmiş."""
    hull = []
    for i in range(len(x)):
        while len(hull) >= 2:
            a, b = hull[-2], hull[-1]
            # b, a-i doğrusunun altındaysa (ya da üstünde değilse) at
            if (y[b] - y[a]) * (x[i] - x[a]) <= (y[i] - y[a]) * (x[b] - x[a]):
                hull.pop()
            else:
                break
        hull.append(i)
    return np.interp(x, x[hull], y[hull])


def _ellipse_r(th, a, b):
    return 1.0 / np.sqrt((np.cos(th) / a) ** 2 + (np.sin(th) / b) ** 2)


def sample(co, tris, face_ok, cy, thetas, zs, r_out=0.6):
    """R[i, j]: θ_i, z_j'de eksenden dışarıdan gelen ışının ilk çarptığı yüzeyin eksene uzaklığı (yoksa nan)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    polys = [tuple(int(v) for v in t) for t, ok in zip(tris, face_ok) if ok]
    bvh = BVHTree.FromPolygons([tuple(p) for p in co], polys)
    R = np.full((len(thetas), len(zs)), np.nan)
    for i, t in enumerate(thetas):
        d = np.array([np.cos(t), np.sin(t), 0.0])
        for j, z in enumerate(zs):
            o = np.array([0.0, cy, z]) + d * r_out
            hit = bvh.ray_cast(Vector(o), Vector(-d), r_out)
            if hit[0] is not None:
                R[i, j] = r_out - hit[3]
    return R


def _fill(R):
    """Eksik örnekleri z boyunca doğrusal doldur."""
    out = R.copy()
    for i in range(R.shape[0]):
        ok = ~np.isnan(R[i])
        if ok.sum() >= 2:
            out[i] = np.interp(np.arange(R.shape[1]), np.nonzero(ok)[0], R[i, ok])
    return out


def convex_weight(thetas, spec):
    """θ = atan2(y - cy, x): -90° ön (karakter -Y'ye bakar). Önde 0 (karın/uyluk hattı), yanlar ve arkada 1."""
    deg = np.degrees(thetas)
    off = np.abs(((deg + 90.0) + 180.0) % 360.0 - 180.0)     # öne göre açı (0 = tam ön)
    lo, hi = spec["front_free_deg"]
    return _smoothstep(lo, hi, off)


def _pls(d, fixed_top, lam, f=None):
    """lam: sayı ya da ikinci fark satırı başına dizi (len(d) + len(fixed_top) - 2)."""
    return _pls_impl(d, fixed_top, lam, f)


def _pls_impl(d, fixed_top, lam, f=None):
    """min sum f (r - d)^2 + lam * sum (r[j+1] - 2 r[j] + r[j-1])^2; r'nin üstüne fixed_top (>= 2 değer) eklenir:
    ikinci farklar sabit bölgeye taşar, böylece kilit noktasında değer ve eğim süreklidir (C1)."""
    n = len(d)
    m = len(fixed_top)
    N = n + m
    D = np.zeros((N - 2, N))
    for j in range(N - 2):
        D[j, j:j + 3] = (1.0, -2.0, 1.0)
    L = np.broadcast_to(np.asarray(lam, float), (N - 2,))[:, None]
    Df, Dc = D[:, :n] * np.sqrt(L), D[:, n:] * np.sqrt(L)
    fw = np.ones(n) if f is None else f
    A = np.diag(fw) + Df.T @ Df
    b = fw * d - Df.T @ (Dc @ fixed_top)
    return np.linalg.solve(A, b)


def fair_grid(R, thetas, zs, spec):
    """R (eski yüzey, z_lock'un üstünde birkaç sıra dahil) -> yeni yüzey; aynı ızgarada."""
    dz = zs[1] - zs[0]
    free = zs < spec["z_lock"]
    n = int(free.sum())
    wf = _smoothstep(*spec["waist_zone"], zs[:n])
    deg = np.degrees(thetas)
    back_off = np.abs(((deg - 90.0) + 180.0) % 360.0 - 180.0)      # arkaya göre açı
    bwt = 1.0 - _smoothstep(*spec["back_deg"], back_off)
    cw = convex_weight(thetas, spec)
    bw = _band_w(zs[:n], spec)
    vb = bw > 0.999
    k_inf = int(np.argmin(np.abs(zs - spec["z_infl"])))
    # etek (kalçanın en geniş yerinin altı) yerinde tutulur: yüksek uyum ağırlığı; serbest uçta çözüm doğrusal
    # uzayıp eteği açardı
    lo, hi = spec["skirt_hold"]
    fw = 1.0 + (spec["skirt_weight"] - 1.0) * (1.0 - _smoothstep(lo, hi, zs[:n]))
    new = R.copy()
    for i in range(len(thetas)):
        r = R[i]
        d = _gauss(r[:n], dz, spec["sigma"])
        if cw[i] > 0:
            env = d.copy()
            env[:k_inf + 1] = _upper_concave_hull(zs[:k_inf + 1], d[:k_inf + 1])
            d = d + cw[i] * (env - d)
        top = r[n:n + 3]
        lam = (spec["smooth_len"] / dz) ** 4
        # arka sektörde bel altı (sırtın bele dönüşü): uyum ağırlığı düşük -> eğri popodan bele değer ve eğim
        # sürekli bir geçişle bağlanır (dönüş birkaç köşe sırasına yayılır); popo bölgesi veriye bağlı kalır
        fwi = fw * (1.0 - (1.0 - spec["waist_fit"]) * wf * bwt[i])
        r2 = _pls(d, top, lam, fwi)
        # kalça bandında kesit alanı (r^2) korunur: veri banttta kaydırılıp yeniden çözülür
        for _ in range(2):
            dA = np.mean(r2[vb] ** 2 - (1.0 + spec.get("vol_gain", 0.0)) * r[:n][vb] ** 2)
            d = d - dA / (2 * np.mean(r2[vb])) * bw
            r2 = _pls(d, top, lam, fwi)
        new[i, :n] = r2
    # etek ucu: halka elipse doğru (önden kare köşe yok) + uçta hafif içeri
    z_h = zs[0]
    t = 1.0 - _smoothstep(z_h, z_h + spec["hem_len"], zs)              # uçta 1
    for j in np.nonzero(t > 0)[0]:
        ring = new[:, j]
        a_j = np.max(np.abs(ring * np.cos(thetas)))
        b_j = np.max(np.abs(ring * np.sin(thetas)))
        ell = _ellipse_r(thetas, a_j, b_j)
        target = ring + spec["hem_round"] * (np.minimum(ell, ring) - ring)
        new[:, j] = ring + t[j] * (target - ring) - spec["hem_in"] * t[j]
    # bel kilidinin hemen altı (bel kesiti bu sıralardan aradeğerlenir) özgün yere yakın tutulur
    tp = spec.get("lock_taper", 0.0)
    if tp > 0:
        keep = _smoothstep(spec["z_lock"] - tp, spec["z_lock"], zs)
        new = new + keep[None, :] * (R - new)
    infl = np.where(cw > 0, zs[k_inf], np.nan)
    return new, infl


def _band_w(zs, spec):
    lo, hi = spec["vol_band"]
    f = spec["vol_fade"]
    return _smoothstep(lo - f, lo, zs) * (1.0 - _smoothstep(hi, hi + f, zs))


def _interp(G, thetas, zs, th, z):
    """Periyodik θ, sınırlı z çift doğrusal aradeğer."""
    nt = len(thetas)
    dth = thetas[1] - thetas[0]
    fi = ((th - thetas[0]) / dth) % nt
    i0 = np.floor(fi).astype(int) % nt
    i1 = (i0 + 1) % nt
    u = fi - np.floor(fi)
    fj = np.clip((z - zs[0]) / (zs[1] - zs[0]), 0, len(zs) - 1.000001)
    j0 = np.floor(fj).astype(int)
    v = fj - j0
    return ((1 - u) * (1 - v) * G[i0, j0] + u * (1 - v) * G[i1, j0] +
            (1 - u) * v * G[i0, j0 + 1] + u * v * G[i1, j0 + 1])


def apply(co, tris, vert_w, face_ok, cy, spec, z_hem=None, target=None):
    """co: dünya konumları (n, 3) -> yeni konumlar. vert_w: köşe başına taşıma ağırlığı (0..1).
    target: (thetas, zs, R_yeni) verilirse yüzey yalnız örneklenir ve bu hedefe oturtulur (LOD1)."""
    if target is None:
        dth = np.radians(spec["dtheta"])
        thetas = np.arange(-np.pi, np.pi - 1e-9, dth)
        z0 = z_hem if z_hem is not None else spec["z_min"]
        zs = np.arange(z0, spec["z_lock"] + spec["dz"] * 3.5, spec["dz"])     # kilidin üstünde 3 sabit sıra
    else:
        thetas, zs, _ = target
    R = _fill(sample(co, tris, face_ok, cy, thetas, zs))
    if target is None:
        Rn, infl = fair_grid(R, thetas, zs, spec)
    else:
        Rn, infl = target[2], None
    D = Rn - R
    D[np.isnan(D)] = 0.0
    rel = co[:, :2] - np.array([0.0, cy])
    r = np.linalg.norm(rel, axis=1)
    th = np.arctan2(rel[:, 1], rel[:, 0])
    inside = (co[:, 2] >= zs[0] - 1e-6) & (co[:, 2] < spec["z_lock"])
    d = np.where(inside, _interp(D, thetas, zs, th, co[:, 2]), 0.0) * vert_w
    out = co.copy()
    scale = (r + d) / np.maximum(r, 1e-6)
    out[:, 0] = rel[:, 0] * scale
    out[:, 1] = cy + rel[:, 1] * scale
    return out, (thetas, zs, Rn), infl, R


def apply_object(obj, rig, prefix, spec, target=None, z_hem=None):
    """Blender nesnesine (dinlenme pozu) uygular; döndürür: hedef ve rapor."""
    import bpy  # noqa: F401
    me = obj.data
    mw = np.array(obj.matrix_world)
    n = len(me.vertices)
    lc = np.empty(n * 3)
    me.vertices.foreach_get("co", lc)
    lc = lc.reshape(-1, 3)
    co = lc @ mw[:3, :3].T + mw[:3, 3]
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, np.int64)
    me.loop_triangles.foreach_get("vertices", t)
    tris = t.reshape(-1, 3)
    arm = arm_weights(obj, prefix)
    face_ok = (arm[tris] < 0.5).all(axis=1)
    vert_w = np.clip(1.0 - arm / 0.5, 0.0, 1.0)
    cy = (rig.matrix_world @ rig.data.bones[prefix + "Hips"].head_local).y
    if z_hem is None and target is None:
        z_hem = co[arm < 0.5, 2].min() - 1e-4          # etek ucu sırası da ızgaranın içinde
    new, tgt, infl, R = apply(co, tris, vert_w, face_ok, cy, spec, z_hem=z_hem, target=target)
    if "sil_L" in spec:
        import sil_fair
        tm = tris[face_ok]
        zt = float(new[np.unique(tm), 2].min())
        log = []
        new = sil_fair.limit(new, tm, vert_w, cy, spec, zt, zt + 0.003, log)
        for name, rnd, dmax, tmax in log[-4:]:
            print("KALÇA SİLUET %s %s: kaydırma en çok %.1f mm, 5 mm açı değişimi en çok %.1f°"
                  % (obj.name, name, dmax, tmax))
    mv = np.linalg.norm(new - co, axis=1)
    inv = np.linalg.inv(mw)
    lnew = new @ inv[:3, :3].T + inv[:3, 3]
    me.vertices.foreach_set("co", lnew.ravel())
    me.update()
    above = co[:, 2] >= spec["z_lock"]
    print("KALÇA DÜZGÜN %s: %d köşe taşındı, en çok %.1f mm; bel kilidi (z %.3f) üstünde en çok %.3f mm"
          % (obj.name, int((mv > 1e-6).sum()), mv.max() * 1000, spec["z_lock"],
             mv[above].max() * 1000 if above.any() else 0.0))
    if infl is not None:
        ok = ~np.isnan(infl)
        if ok.any():
            print("KALÇA DÜZGÜN bükülme z: %.3f..%.3f (yan/arka sütunlar)" % (infl[ok].min(), infl[ok].max()))
    return tgt
