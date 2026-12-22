"""Faz 8a1: siluet açı sınırlayıcı (kalça/etek).

Elbise ağı seyrek (kalça-bel arası köşe sıraları ~35 mm aralıklı) ve LOD0 bütçesi dolu (yeni sıra eklenemez); siluet
bir çokgen olduğu için açı değişimi köşe sıralarında toplanır. hip_fair ızgara yüzeyini düzeltir; bu modül ardından
dört siluet hattını (önden: sol/sağ kenar; yandan: ön/arka) köşe sırası düzeyinde ele alır:

  1. her yön için siluet, kesitlerin o yöndeki uç noktasıdır (body_measure ile aynı tanım);
  2. düğümler = o yön sektöründeki köşe sıralarının yükseklikleri; düğümde siluet konumu ölçülür;
  3. düğüm kaydırmaları Δ için  min Σ w Δ²  +  μ Σ max(0, |dönüş| − L)²  (dönüş = komşu kenar açılarının farkı)
     küçük bir ceza problemi olarak çözülür; bel kilidinin üstü sabit, kilidin hemen altı ±bel_tol ile sınırlı;
  4. Δ(z) düğümler arasında doğrusal; sektördeki köşeler (açı ağırlıklı) o yönde kaydırılır.

Birkaç tur tekrarlanır (uç köşe sektörler arasında el değiştirebilir). Yalnız numpy (Blender'da scipy yok).
"""
import numpy as np

import body_measure as BM

# yön: (eksen, işaret, sektör merkezi açısı (derece; θ = atan2(y - cy, x)))
DIRS = {"xl": (0, -1.0, 180.0), "xr": (0, 1.0, 0.0), "front": (1, -1.0, -90.0), "back": (1, 1.0, 90.0)}


def _ss(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def sector_w(theta, center, deg):
    off = np.abs(((np.degrees(theta) - center) + 180.0) % 360.0 - 180.0)
    return 1.0 - _ss(deg[0], deg[1], off)


def profile(co, tri, zs, axis, sign):
    out = np.full(len(zs), np.nan)
    for i, z in enumerate(zs):
        s = BM.section(co, tri, z)
        if len(s) >= 3:
            out[i] = sign * (s[:, axis] * sign).max()
    return out


def _turns(z, y):
    a = np.degrees(np.arctan2(np.diff(y), np.diff(z)))
    return a[:-1] - a[1:]


def _edges(tri):
    e = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]])
    return np.unique(np.sort(e, axis=1), axis=0)


def _candidates(co, E, zs, axis, sign, margin):
    """Her kesit için uç noktaya margin kadar yakın kenar kesitleri: [(a, b, u), ...]. Siluet bunların en büyüğüdür
    (kaydırma sonrası uç kenar değişse de çözücü bunu görür)."""
    za, zb = co[E[:, 0], 2], co[E[:, 1], 2]
    lo = np.minimum(za, zb)
    hi = np.maximum(za, zb)
    out = []
    for z in zs:
        m = np.nonzero((lo <= z) & (hi > z))[0]
        if len(m) == 0:
            out.append([])
            continue
        a, b = E[m, 0], E[m, 1]
        u = (z - co[a, 2]) / (co[b, 2] - co[a, 2])
        v = sign * ((1 - u) * co[a, axis] + u * co[b, axis])
        k = np.nonzero(v >= v.max() - margin)[0]
        out.append(list(zip(a[k], b[k], u[k])))
    return out


def _solve(A, c, sg, zs, free, lo, hi, L, kappa, d0, z_sign=None, eps=0.5, iters=1500):
    """Siluet y_s = sg * max_k sg * (c_sk + A_sk d) (mm; aday kenarlar k); dönüşleri L üstü cezalı, d düzgün ve
    küçük. z_sign verilirse eğrilik işareti de cezalı: altında dışbükey (kalça/popo yayı), üstünde içbükey (bele
    geçiş); eps derecelik ters dönüşe izin var. d (mm) döner."""
    h = np.diff(zs) * 1000.0
    S = np.arange(len(zs))
    # beklenen eğrilik işareti (iç örnekler): +1 dışbükey, -1 içbükey; 0 serbest
    want = np.zeros(len(zs) - 2) if z_sign is None else np.where(zs[1:-1] < z_sign, 1.0, -1.0)
    d = d0.copy()
    m = np.zeros_like(d)
    v = np.zeros_like(d)
    lr = 0.03
    n = 0
    for mu in (10.0, 100.0, 1000.0):
        for _ in range(iters):
            n += 1
            vals = sg * (c + A @ d)                               # (S, K)
            k = np.argmax(vals, axis=1)
            ys = sg * vals[S, k]
            sl = np.diff(ys) / h
            a = np.degrees(np.arctan(sl))
            t = a[:-1] - a[1:]
            ex = np.maximum(np.abs(t) - L, 0.0)
            gt = 2 * mu * ex * np.sign(t)
            cv = sg * t * want                                    # > 0: beklenen yönde
            bad = np.maximum(-cv - eps, 0.0) * (want != 0)
            gt -= 2 * mu * bad * sg * want
            ga = np.zeros(len(a))
            ga[:-1] += gt
            ga[1:] -= gt
            gsl = ga * np.degrees(1.0) / (1 + sl * sl) / h
            gys = np.zeros(len(ys))
            gys[1:] += gsl
            gys[:-1] -= gsl
            dd2 = np.zeros_like(d)
            sd = d[:-2] - 2 * d[1:-1] + d[2:]
            dd2[:-2] += sd
            dd2[1:-1] -= 2 * sd
            dd2[2:] += sd
            g = 2 * d + 2 * kappa * dd2 + A[S, k].T @ gys
            g[~free] = 0.0
            m = 0.9 * m + 0.1 * g
            v = 0.999 * v + 0.001 * g * g
            d = d - lr * (m / (1 - 0.9 ** n)) / (np.sqrt(v / (1 - 0.999 ** n)) + 1e-9)
            d = np.clip(d, lo, hi)
            d[~free] = 0.0
    return d


def _hat(zg, z):
    """Köşe yüksekliği z -> 1 mm ızgara ağırlıkları (doğrusal)."""
    f = np.clip((z - zg[0]) / (zg[1] - zg[0]), 0, len(zg) - 1.000001)
    j = np.floor(f).astype(int)
    return j, f - j


def limit(co, tri, ok_v, cy, spec, z_hem, z_s0, log=None):
    """co (n,3) dünya; tri ölçüm üçgenleri (kol hariç); ok_v köşe taşıma ağırlığı; z_s0 ölçüm kesitlerinin ilk
    yüksekliği (5 mm ızgara, body_measure ile aynı). Yeni co döner."""
    co0 = co.copy()
    co = co.copy()
    th = np.arctan2(co[:, 1] - cy, co[:, 0])
    zl = spec["z_lock"]
    E = _edges(tri)
    zs = np.arange(z_s0, zl + 0.0005, 0.005)
    zg = np.arange(z_hem - 0.001, zl + 0.0015, 0.001)                 # Δ ızgarası
    free = zg < zl
    lo = np.where(zg >= zl - spec["bel_band"], -spec["bel_tol"] * 1000.0, -np.inf)
    hi = -lo
    jv, uv = _hat(zg, co[:, 2])
    D = {k: np.zeros(len(zg)) for k in DIRS}
    W = {k: sector_w(th, cen, spec["sil_deg"]) * ok_v * (co[:, 2] < zl) for k, (_, _, cen) in DIRS.items()}
    for rnd in range(spec["sil_rounds"]):
        for name, (ax, sg, cen) in DIRS.items():
            cand = _candidates(co, E, zs, ax, sg, spec["sil_margin"])
            ok = np.array([len(q) > 0 for q in cand])
            zz = zs[ok]
            cand = [q for q in cand if q]
            K = max(len(q) for q in cand)
            A = np.zeros((len(zz), K, len(zg)))
            c = np.full((len(zz), K), -sg * 1e6)                  # boş aday: hiç seçilmez
            for r, q in enumerate(cand):
                for kk, (a, b, u) in enumerate(q):
                    c[r, kk] = 0.0
                    for vtx, wgt in ((a, 1 - u), (b, u)):
                        c[r, kk] += wgt * co0[vtx, ax] * 1000.0
                        wv = wgt * W[name][vtx]
                        A[r, kk, jv[vtx]] += wv * (1 - uv[vtx])
                        A[r, kk, jv[vtx] + 1] += wv * uv[vtx]
            D[name] = _solve(A, c, sg, zz, free, lo, hi, spec["sil_L"], spec["sil_kappa"], D[name],
                             z_sign=spec.get("sil_sign", {}).get(name))
            co[:, ax] = co0[:, ax]
            for k2, (ax2, _, _) in DIRS.items():                 # aynı eksendeki yönlerin kaydırmaları toplanır
                if ax2 == ax:
                    co[:, ax] += (D[k2][jv] * (1 - uv) + D[k2][jv + 1] * uv) / 1000.0 * W[k2]
            if log is not None:
                ys = sg * (sg * (c + A @ D[name])).max(axis=1)
                log.append((name, rnd, round(float(np.abs(D[name]).max()), 2),
                            round(float(np.abs(_turns(zz * 1000, ys)).max()), 1)))
    return co
