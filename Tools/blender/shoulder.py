"""Faz 5b: kadın elbisesinde gerçek omuz hattı (dinlenme pozunda, B2'den sonra).

Kazak + A-pozundan indirilmiş kol, önden bakınca boyundan kola ~7 cm yarıçaplı tek bir yay çiziyordu (omuz
kubbe/top gibi). Burada omzun önden siluet eğrisi hedef bir çizgiye eşlenir:

  trapez hattı   boyun dibinden omuz ucuna ~17° aşağı eğimli düz çizgi
  akromiyon      küçük yarıçaplı (yumuşak ama belirgin) köşe
  kol            köşeden aşağı, kolun dinlenme açısıyla düşen yan çizgi (üst kolun dış yüzü)

Eşleme önden düzlemde (x, z) omuz eklemi yakınındaki bir merkezden açıya göre yarıçap oranıdır: her açıda kumaşın
şimdiki siluet yarıçapı hedef eğrinin yarıçapına ölçeklenir (içteki köşeler orantılı taşınır, ön-arka derinlik
korunur). Açı aralığının uçlarında (yaka tarafı, koltuk altının altı) etki yumuşakça sıfıra iner.
Yalnız köşeler taşınır; ağırlıklar ve üçgenler değişmez.
"""
import math

import numpy as np

import teacher_spec as S

P = S.BONE_PREFIX


def _world(obj):
    n = len(obj.data.vertices)
    co = np.empty(n * 3)
    obj.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    mw = np.array(obj.matrix_world)
    return co @ mw[:3, :3].T + mw[:3, 3]


def _set_world(obj, co):
    inv = np.linalg.inv(np.array(obj.matrix_world))
    loc = co @ inv[:3, :3].T + inv[:3, 3]
    obj.data.vertices.foreach_set("co", loc.ravel())
    obj.data.update()


def _target_curve(x0, z0, slope_deg, x_ref, z_ref, arm_tilt, r):
    """Hedef siluet: (x0, z0)'dan eğimli üst çizgi, (x_ref, z_ref)'ten yukarı yan çizgi, r yarıçaplı köşe.
    Döndürür: yoğun çoklu çizgi (N, 2) ve köşe noktası."""
    t = math.tan(math.radians(slope_deg))
    # üst: z = z0 - t (x - x0); yan: x = x_ref + arm_tilt (z_ref - z)
    # kesişim: x = x_ref + arm_tilt (z_ref - z0 + t (x - x0))
    xc = (x_ref + arm_tilt * (z_ref - z0 - t * x0)) / (1 - arm_tilt * t)
    zc = z0 - t * (xc - x0)
    d_top = np.array([1.0, -t]) / math.hypot(1.0, t)            # üst çizgi yönü (dışa-aşağı)
    d_side = np.array([-arm_tilt, -1.0]) / math.hypot(arm_tilt, 1.0)  # yan çizgi yönü (aşağı)
    # köşe yayı: iki doğruya teğet r yarıçaplı çember
    half = math.acos(float(np.clip(-d_top @ d_side, -1, 1))) / 2  # iki doğru arasındaki iç açının yarısı
    back = r / math.tan(half)
    p1 = np.array([xc, zc]) - d_top * back                     # üst çizgide teğet noktası
    p2 = np.array([xc, zc]) + d_side * back                    # yan çizgide teğet noktası
    nrm_top = np.array([-d_top[1], d_top[0]])                  # üst çizginin içe normali (aşağı-içe)
    if nrm_top[1] > 0:
        nrm_top = -nrm_top
    cen = p1 + nrm_top * r
    a1 = math.atan2(*(p1 - cen)[::-1])
    a2 = math.atan2(*(p2 - cen)[::-1])
    if a2 > a1:
        a2 -= 2 * math.pi
    pts = [np.array([x0, z0]) + d_top * s for s in np.linspace(0, np.linalg.norm(p1 - [x0, z0]), 40)]
    pts += [cen + r * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(a1, a2, 24)]
    pts += [p2 + d_side * s for s in np.linspace(0, (p2[1] - (z_ref - 0.08)) / -d_side[1], 40)]
    return np.array(pts), np.array([xc, zc])


def _ray_radius(curve, c0, ang):
    """c0'dan 'ang' açılı ışının çoklu çizgiyle kesişim uzaklığı (yoksa nan)."""
    d = np.array([math.cos(ang), math.sin(ang)])
    best = np.nan
    for a, b in zip(curve[:-1], curve[1:]):
        e = b - a
        den = d[0] * (-e[1]) - d[1] * (-e[0])
        if abs(den) < 1e-12:
            continue
        w = a - c0
        t = (w[0] * (-e[1]) - w[1] * (-e[0])) / den
        u = (d[0] * w[1] - d[1] * w[0]) / den
        if t > 0 and -1e-6 <= u <= 1 + 1e-6:
            best = t if np.isnan(best) else min(best, t)
    return best


def square_shoulders(outfit, rig):
    C = S.SHOULDER
    co = _world(outfit)
    nco = co.copy()
    region = np.zeros(len(co), bool)
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        J = np.array(rig.matrix_world @ rig.data.bones[P + side + "Arm"].head_local)
        x = co[:, 0] * sx
        z = co[:, 2]
        jx, jz = J[0] * sx, J[2]
        c0 = np.array([jx + C["centre_dx"], jz + C["centre_dz"]])
        rel = np.stack([x - c0[0], z - c0[1]], 1)
        rad = np.linalg.norm(rel, axis=1)
        ang = np.arctan2(rel[:, 1], rel[:, 0])
        near = (rad < C["radius"]) & (x > jx - C["inner"])
        # şimdiki siluet: açı bölmelerinde en dış yarıçap (seyrek ağ: komşu bölmelerde en büyük, sonra yumuşat)
        nb = 180
        bins = ((ang + math.pi) / (2 * math.pi) * nb).astype(int) % nb
        cur = np.full(nb, np.nan)
        for i in range(nb):
            s = near & (bins == i)
            if s.any():
                cur[i] = rad[s].max()
        ok = ~np.isnan(cur)
        idx = np.nonzero(ok)[0]
        cur = np.interp(np.arange(nb), idx, cur[idx], period=nb)
        cur = np.max(np.stack([np.roll(cur, k) for k in range(-2, 3)]), 0)
        cur = np.convolve(np.pad(cur, 3, mode="wrap"), np.ones(7) / 7, "valid")
        bang = (np.arange(nb) + 0.5) / nb * 2 * math.pi - math.pi
        # hedef eğri: yaka tarafındaki başlangıç (x0, z0) ve yan çizginin referansı şimdiki ağdan
        x0 = jx - C["neck_dx"]
        s0 = near & (np.abs(x - x0) < 0.006)
        z0 = z[s0].max() if s0.any() else jz + 0.08
        z_ref = jz - C["side_ref_dz"]
        sr = (np.abs(z - z_ref) < 0.008) & (x > jx - 0.02)
        x_ref = x[sr].max() if sr.any() else jx + 0.06
        curve, corner = _target_curve(x0, z0, C["slope_deg"], x_ref, z_ref, C["arm_tilt"], C["corner_r"])
        tgt = np.array([_ray_radius(curve, c0, a) for a in bang])
        a_top = math.atan2(z0 - c0[1], x0 - c0[0])                 # yaka ucu
        a_bot = math.atan2((z_ref - 0.02) - c0[1], x_ref - c0[0])  # yan çizginin alt ucu
        fade = math.radians(C["fade_deg"])
        w = np.clip((a_top - bang) / fade, 0, 1) * np.clip((bang - a_bot) / fade, 0, 1)
        ratio = np.where(np.isnan(tgt), 1.0, tgt / cur)
        ratio = np.clip(ratio, C["min_ratio"], C["max_ratio"])
        k = 1.0 + (ratio - 1.0) * w
        # açı yönünde yumuşat (köşe ve uçlar dahil)
        k = np.convolve(np.pad(k, 2, mode="wrap"), np.ones(5) / 5, "valid")
        fb = (ang + math.pi) / (2 * math.pi) * nb - 0.5
        f0 = np.floor(fb).astype(int)
        fw = fb - f0
        kv = (1 - fw) * k[f0 % nb] + fw * k[(f0 + 1) % nb]
        # yarıçap kenarında (bölgenin dışına doğru) etki söner
        fall = np.clip((C["radius"] - rad) / 0.03, 0, 1) * np.clip((x - (jx - C["inner"])) / 0.02, 0, 1)
        kv = 1.0 + (kv - 1.0) * fall
        sel = near | (fall > 0)
        region |= sel & (np.abs(kv - 1.0) > 1e-4)
        new = c0 + rel * kv[:, None]
        nco[sel, 0] = new[sel, 0] * sx
        nco[sel, 2] = new[sel, 1]
        mv = np.linalg.norm(nco - co, axis=1) * (co[:, 0] * sx > 0)
        sil_before = np.max(np.where(near, x, -1))
        print("OMUZ %s: köşe (x %.3f, z %.3f), trapez başı (x %.3f, z %.3f), eğim %.0f°, yan ref (x %.3f, z %.3f); "
              "taşınan %d köşe, en çok %.1f mm, dış siluet x %.3f"
              % (side, corner[0], corner[1], x0, z0, C["slope_deg"], x_ref, z_ref, int((mv > 1e-4).sum()),
                 1000 * mv.max(), sil_before))
    _set_world(outfit, nco)
    if C["relax_iters"] > 0:
        import drape
        drape._relax(outfit, region, C["relax_iters"], tangential=False)
    return nco
