"""Faz 7 denetimi: klip uçlarında idle pozuna sürekli (sıçramasız) giriş/çıkış.

build_clips.py'de push_out / fit_frame / palm_guard kolları ilk ve son karede değil, araya düşen karelerde
çözer (IK). Bu çözümler ön kolun bükülme dalını değiştirebildiği için 0->1. karede 50-90°'lik ön kol/el sıçraması
kalıyordu (ör. think 86°, explain son kare 91°); Unity'de 0,3 sn'lik geçiş büyük kısmını örtse de el 12 cm
"atlıyordu". Burada ilk ve son n karede poz, idle'dan kliğe smootherstep ağırlıkla karıştırılır (yalnız kol, el ve
parmaklar; gövde ve baş zaten süreklidir). Önce despike: klip ortasındaki IK dal değişimi burulmaları
yumuşatılır. Yalnız numpy: build_clips.py içinden ve tek başına kullanılır.

  python3 -I Tools/blender/anim/edge_repair.py <klip_dir> [n=10]   # .npz dosyalarını yerinde düzeltir
"""
import os
import sys

import numpy as np

ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")
EDGE = 10
# think: idle'dan çeneye kalkan sağ kol 10 karede karıştırılınca erkekte göğse 16,6 mm giriyor; 7 karede 4,1 mm (≤5)
EDGE_BY_CLIP = {"think": 7}


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def slerp(a, b, t):
    """[x, y, z, w] ya da [w, x, y, z] fark etmez: dört bileşenli birim dörtlüler arasında küresel ara değer."""
    a = np.asarray(a, np.float64)
    b = np.asarray(b, np.float64)
    d = float(np.dot(a, b))
    if d < 0.0:
        b, d = -b, -d
    if d > 0.9995:
        r = a + t * (b - a)
        return r / np.linalg.norm(r)
    th = np.arccos(min(1.0, d))
    return (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)


def arm_mask(bones):
    return np.array([any(k in b for k in ARM_KEYS) for b in bones])


def repair(quats, ref, bones, n=EDGE):
    """quats [kare, kemik, 4]; ref [kemik, 4] (idle ilk karesi). Kol kemikleri uçlarda ref'ten kliğe yumuşak girer."""
    q = np.array(quats, np.float64)
    N = q.shape[0] - 1
    if N < 2 * n + 2:
        n = max(2, N // 3)
    mask = arm_mask(bones)
    for i in range(N + 1):
        w = min(smooth(i / n), smooth((N - i) / n))
        if w >= 1.0:
            continue
        for b in np.nonzero(mask)[0]:
            q[i, b] = slerp(ref[b], q[i, b], w)
    return q


SPIKE_DEG = 24.0     # kare başına kol dönüşü; doğal en hızlı jestler 10-20°/kare (30 fps)


def speeds(q, b):
    d = np.abs((q[1:, b] * q[:-1, b]).sum(-1)).clip(0, 1)
    return np.degrees(2 * np.arccos(d))


def despike(quats, bones, thresh=SPIKE_DEG, sigma=2.5, reach=6):
    """IK dal değişiminden kalan ani ön kol/el burulmalarını (ör. talk_3 kare 71: 50°/kare, listen kare 40: 38°/kare)
    yalnız o bölgede zamanda yumuşatır: Gauss ortalaması (aynı yarıküreye çevrilmiş dörtlüler), sıçramanın
    çevresinde smootherstep ağırlıkla karışır. Kolun geri kalanı ve uç kareler değişmez."""
    q = np.array(quats, np.float64)
    N = q.shape[0]
    mask = arm_mask(bones)
    hot = np.zeros(N)
    for b in np.nonzero(mask)[0]:
        sp = speeds(q, b)
        for i in np.nonzero(sp > thresh)[0]:
            for j in range(max(0, i - reach), min(N, i + reach + 2)):
                hot[j] = max(hot[j], smooth(1.0 - (abs(j - i - 0.5) - 1.0) / reach))
    if hot.max() == 0:
        return q, 0
    hot[:3] = 0.0
    hot[-3:] = 0.0
    ker = np.exp(-0.5 * (np.arange(-8, 9) / sigma) ** 2)
    out = q.copy()
    for b in np.nonzero(mask)[0]:
        al = q[:, b].copy()
        for i in range(1, N):
            if np.dot(al[i], al[i - 1]) < 0:
                al[i] = -al[i]
        for i in np.nonzero(hot > 0)[0]:
            lo, hi = max(0, i - 8), min(N, i + 9)
            s = (al[lo:hi] * ker[lo - i + 8:hi - i + 8, None]).sum(0)
            out[i, b] = slerp(q[i, b], s / np.linalg.norm(s), hot[i])
    return out, int((hot > 0).sum())


def max_edge_jump(q, bones):
    """Uçlardaki (ilk/son 3 kare) en büyük kare-kare kol dönüş farkı, derece."""
    m = arm_mask(bones)
    d = np.abs((q[1:, m] * q[:-1, m]).sum(-1)).clip(0, 1)
    a = np.degrees(2 * np.arccos(d)).max(1)
    return float(max(a[:3].max(), a[-3:].max()))


if __name__ == "__main__":
    src = sys.argv[1]
    n_arg = int(sys.argv[2]) if len(sys.argv) > 2 else None
    idle = np.load(os.path.join(src, "idle_breathe.npz"))
    ref = idle["quats"][0].astype(np.float64)
    for f in sorted(os.listdir(src)):
        if not f.endswith(".npz") or f.startswith("idle"):
            continue
        p = os.path.join(src, f)
        d = dict(np.load(p))
        bones = [str(b) for b in d["bones"]]
        before = max_edge_jump(d["quats"], bones)
        m = np.nonzero(arm_mask(bones))[0]
        peak0 = max(speeds(d["quats"], b).max() for b in m)
        q, hot = despike(d["quats"], bones)
        n = n_arg or EDGE_BY_CLIP.get(f[:-4], EDGE)
        q = repair(q, ref, bones, n)
        peak1 = max(speeds(q, b).max() for b in m)
        d["quats"] = q.astype(np.float32)
        np.savez_compressed(p, **d)
        print("UÇ %-13s uç sıçraması %.1f° -> %.1f°, en hızlı kol dönüşü %.1f -> %.1f °/kare (%d kare yumuşatıldı)"
              % (f[:-4], before, max_edge_jump(q, bones), peak0, peak1, hot))
