"""Faz 7c: kol ağzı astarı ve gömlek manşeti için kumaş atlasına iki düz renk yaması (sleeve_lining.py çağırır).

python3 Tools/blender/sleeve_patches.py <BaseColor.png> [<Normal.png>] [<MetallicSmoothness.png>] [male|female]

Yamalar atlasın boş köşesinde (iki öğretmende, iki LOD'da da hiçbir UV adası yok): astar = kumaş renginin
LINING_SCALE'i (kol içi gölgede; erkek: ceket lacivert, kadın: elbise bordo), gömlek = gömlek beyazı (yalnız
erkek). Normal düz, MetallicSmoothness kumaşınki. Aynı dosyaya tekrar uygulanırsa sonuç değişmez (renkler
yamaların dışından ölçülür).
"""
import sys

import numpy as np

# (u0, v0, u1, v1), UV birimi
PATCH_LINING = (0.915, 0.645, 0.955, 0.685)
PATCH_SHIRT = (0.915, 0.585, 0.955, 0.625)
LINING_SCALE = 0.55
PAD = 0.006


def _rect(p, w, h):
    u0, v0, u1, v1 = p
    return (int((u0 - PAD) * w), int((1 - v1 - PAD) * h), int((u1 + PAD) * w), int((1 - v0 + PAD) * h))


def _outside(mask, w, h):
    m = mask.copy()
    for p in (PATCH_LINING, PATCH_SHIRT):
        x0, y0, x1, y1 = _rect(p, w, h)
        m[y0:y1, x0:x1] = False
    return m


def paint(base, normal=None, ms=None, who="male"):
    from PIL import Image
    im = np.array(Image.open(base).convert("RGB")).astype(np.float32)
    h, w = im.shape[:2]
    lum = im.mean(2)
    if who == "female":
        # elbise bordo (atlasın alt yarısı; üst yarı başörtüsü)
        dress = (lum > 20) & (lum < 120) & (im[:, :, 0] > im[:, :, 2] + 15)
        dress[: h // 2] = False
        jacket = _outside(dress, w, h)
    else:
        jacket = _outside((lum > 15) & (lum < 70) & (im[:, :, 2] > im[:, :, 0]), w, h)
    shirt = _outside((lum > 180) & (np.abs(im[:, :, 0] - im[:, :, 2]) < 25), w, h)
    navy = np.median(im[jacket], 0)
    white = np.median(im[shirt], 0)
    patches = ((PATCH_LINING, navy * LINING_SCALE),) if who == "female" else \
        ((PATCH_LINING, navy * LINING_SCALE), (PATCH_SHIRT, white))
    for p, col in patches:
        x0, y0, x1, y1 = _rect(p, w, h)
        im[y0:y1, x0:x1] = col
    Image.fromarray(np.clip(np.round(im), 0, 255).astype(np.uint8)).save(base)
    if normal:
        n = Image.open(normal)
        mode = n.mode
        a = np.array(n.convert("RGBA"))
        hh, ww = a.shape[:2]
        for p, _ in patches:
            x0, y0, x1, y1 = _rect(p, ww, hh)
            a[y0:y1, x0:x1, :3] = (128, 128, 255)
        Image.fromarray(a, "RGBA").convert(mode).save(normal)
    if ms:
        m = Image.open(ms)
        mode = m.mode
        a = np.array(m.convert("RGBA")).astype(np.float32)
        hh, ww = a.shape[:2]
        jm = jacket if (hh, ww) == (h, w) else np.ones((hh, ww), bool)
        val = np.median(a[jm], 0)
        for p, _ in patches:
            x0, y0, x1, y1 = _rect(p, ww, hh)
            a[y0:y1, x0:x1] = val
        Image.fromarray(np.round(a).astype(np.uint8), "RGBA").convert(mode).save(ms)
    print("YAMA %s: astar %s, gömlek %s" % (base, np.round(navy * LINING_SCALE),
                                           np.round(white) if who != "female" else "-"))


if __name__ == "__main__":
    a = sys.argv[1:]
    who = a.pop() if a and a[-1] in ("male", "female") else "male"
    paint(*a[:3], who=who)
