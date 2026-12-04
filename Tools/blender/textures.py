"""Aşama C2 — doku atlaslarını üretir (sistem Python'u: numpy + Pillow; Blender gerekmez).

python3 textures.py <male|female> <tri.npz>

Her materyal için URP Lit uyumlu üç PNG yazar (Assets/Characters/<Ad>/Textures/):
  <Ad>_<LOD>_<Mat>_BaseColor.png         sRGB renk (kartlarda alfa = opaklık)
  <Ad>_<LOD>_<Mat>_Normal.png            teğet uzayı normal (OpenGL, +Y)
  <Ad>_<LOD>_<Mat>_MetallicSmoothness.png R = metalik, A = pürüzsüzlük (1 - pürüzlülük)

Prosedürel desenler (bu depoda üretildi, CC0): Türkmen göl motifli kravat, bordo kadife elbisenin
yaka/göğüs/manşet nakışları, başörtüsü deseni ve kenar şeridi. Motifler dokuda, geometride değil.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

# ------------------------------------------------------------------ renkler (sRGB 0..1)


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)])


BORDO = hexc("#5c1223")
BORDO_L = hexc("#7a1c2e")
GOLD = hexc("#c9a040")
IVORY = hexc("#ece2c6")
NAVY = hexc("#1d2747")
GREEN = hexc("#24503a")
RED = hexc("#a51f2d")
CREAM = hexc("#efe7d6")

rng = np.random.default_rng(20261201)


# ------------------------------------------------------------------ yardımcılar
def load_rgba(path, size=None):
    im = Image.open(path).convert("RGBA")
    if size and im.size != size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255.0


def to_img(a, mode):
    a = np.clip(a * 255.0 + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(a, mode)


def value_noise(h, w, cell, seed):
    r = np.random.default_rng(seed)
    gh, gw = h // cell + 2, w // cell + 2
    g = r.random((gh, gw)).astype(np.float32)
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((gw * cell, gh * cell), Image.BICUBIC)
    return np.asarray(im).astype(np.float32)[:h, :w] / 255.0


def fbm(h, w, base_cell, octaves, seed):
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    cell = base_cell
    for o in range(octaves):
        out += amp * value_noise(h, w, max(1, cell), seed + o)
        tot += amp
        amp *= 0.5
        cell = max(1, cell // 2)
    return out / tot


def normal_from_height(hgt, strength):
    gy, gx = np.gradient(hgt)
    nx, ny = -gx * strength, gy * strength  # OpenGL: +Y yukarı (görüntüde satır aşağı)
    nz = np.ones_like(nx)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return np.stack([nx / l * 0.5 + 0.5, ny / l * 0.5 + 0.5, nz / l * 0.5 + 0.5], -1)


def flat_normal(h, w):
    n = np.zeros((h, w, 3), np.float32)
    n[..., 0] = n[..., 1] = 0.5
    n[..., 2] = 1.0
    return n


def ms_map(h, w, metallic, smooth):
    m = np.zeros((h, w, 4), np.float32)
    m[..., 0] = metallic
    m[..., 3] = smooth
    return m


def rasterize(uv_px, attrs, h, w):
    """uv_px: (n,3,2) piksel (x, y-yukarı); attrs: (n,3,k) -> (h,w,k), maske."""
    k = attrs.shape[2]
    out = np.zeros((h, w, k), np.float32)
    mask = np.zeros((h, w), bool)
    for tri, at in zip(uv_px, attrs):
        x, y = tri[:, 0], (h - tri[:, 1])
        x0, x1 = int(max(0, math.floor(x.min()))), int(min(w - 1, math.ceil(x.max())))
        y0, y1 = int(max(0, math.floor(y.min()))), int(min(h - 1, math.ceil(y.max())))
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
        if abs(d) < 1e-12:
            continue
        l0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
        l1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
        l2 = 1 - l0 - l1
        ins = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
        if not ins.any():
            continue
        val = l0[..., None] * at[0] + l1[..., None] * at[1] + l2[..., None] * at[2]
        sub = out[y0:y1 + 1, x0:x1 + 1]
        sub[ins] = val[ins]
        mask[y0:y1 + 1, x0:x1 + 1] |= ins
    return out, mask


def dilate(img, mask, iters=12):
    img = img.copy()
    m = mask.copy()
    for _ in range(iters):
        acc = np.zeros_like(img)
        cnt = np.zeros(m.shape, np.float32)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            mm = np.roll(m, (dy, dx), (0, 1))
            acc += np.roll(img, (dy, dx), (0, 1)) * mm[..., None]
            cnt += mm
        new = (~m) & (cnt > 0)
        img[new] = acc[new] / cnt[new][:, None]
        m |= new
    return img, m


# ------------------------------------------------------------------ Türkmen motifleri (analitik)
def octa(x, y, rx, ry):
    """Sekizgen mesafe ölçüsü (<1 içeride)."""
    ax, ay = np.abs(x) / rx, np.abs(y) / ry
    return np.maximum(np.maximum(ax, ay), (ax + ay) / 1.35)


def gol(x, y, field, c_out, c_q1, c_q2, c_in, c_center, c_line, hooks=True):
    """Tekke tarzı göl: x,y yaklaşık [-0.5, 0.5] karo koordinatı. RGB döndürür."""
    col = np.broadcast_to(field, x.shape + (3,)).copy()
    d = octa(x, y, 0.46, 0.32)
    inside = d < 1.0
    # dörde bölünmüş, çaprazlama renkli göl
    q = (x * y) > 0
    col[inside & q] = c_q1
    col[inside & ~q] = c_q2
    # dış çerçeve
    col[np.abs(d - 1.0) < 0.07] = c_line
    # iç sekizgen ve merkez elmas
    d2 = octa(x, y, 0.22, 0.15)
    col[d2 < 1.0] = c_in
    col[np.abs(d2 - 1.0) < 0.10] = c_line
    col[(np.abs(x) / 0.07 + np.abs(y) / 0.07) < 1.0] = c_center
    # çeyreklerdeki küçük "koçak" (koç boynuzu) işaretleri: üç küçük elmas
    for sx in ((-1, 1) if hooks else ()):
        for sy in (-1, 1):
            cx, cy = sx * 0.27, sy * 0.17
            for ox, oy in ((0, 0), (sx * 0.045, 0), (0, sy * 0.045)):
                m = (np.abs(x - cx - ox) + np.abs(y - cy - oy)) < 0.028
                col[m & inside] = c_out
    # karolar arası küçük elmas (gurbağa)
    dd = (np.abs(np.abs(x) - 0.5) + np.abs(np.abs(y) - 0.5))
    col[dd < 0.09] = c_center
    col[np.abs(dd - 0.09) < 0.02] = c_line
    return col


def tile_coords(s, t, ps, pt, offset_rows=True):
    """Tekrarlayan karo içi koordinat [-0.5,0.5] ve satır indeksi."""
    row = np.floor(t / pt)
    ss = s / ps + (0.5 * (row % 2) if offset_rows else 0)
    return ss - np.floor(ss) - 0.5, (t / pt) - row - 0.5, row


def band(s, t, period, c_bg, c_a, c_b, c_line):
    """Nakış şeridi: t ∈ [0,1] şerit genişliği, s şerit boyunca (m). Zikzak + elmas zinciri."""
    col = np.broadcast_to(c_bg, s.shape + (3,)).copy()
    edge = (t < 0.09) | (t > 0.91)
    col[edge] = c_line
    ph = (s / period) % 1.0
    tri = np.abs(ph - 0.5) * 2  # 0..1 üçgen dalga
    # üst ve alt zikzak (koçak dişleri)
    col[(t > 0.12) & (t < 0.12 + 0.22 * tri)] = c_a
    col[(t < 0.88) & (t > 0.88 - 0.22 * tri)] = c_a
    # ortada elmas zinciri, içinde küçük elmas
    dm = np.abs(ph - 0.5) * 2 * 0.5 + np.abs(t - 0.5)
    col[dm < 0.30] = c_b
    col[np.abs(dm - 0.30) < 0.035] = c_line
    col[dm < 0.10] = c_a
    return col, (edge | (dm < 0.33) | ((t > 0.12) & (t < 0.12 + 0.22 * tri)) | ((t < 0.88) & (t > 0.88 - 0.22 * tri)))


# ------------------------------------------------------------------ parça dokuları
class Part:
    """Bir parçanın kendi UV uzayındaki dokusu (renk RGBA, normal RGB, metalik-pürüzsüzlük RGBA)."""

    def __init__(self, color, normal, ms):
        self.color, self.normal, self.ms = color, normal, ms


def part_from_source(paths, size, smooth, metallic=0.0, recolor=None, normal_path=None, bump=0.0):
    col = load_rgba(paths, (size, size))
    if recolor is not None:
        col = recolor(col)
    if normal_path:
        n = load_rgba(normal_path, (size, size))[..., :3]
    elif bump > 0:
        lum = col[..., :3].mean(-1)
        hgt = lum - np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(6))).astype(np.float32) / 255.0
        n = normal_from_height(hgt, bump)
    else:
        n = flat_normal(size, size)
    return Part(col, n, ms_map(size, size, metallic, smooth))


def dark_hair(col):
    lum = col[..., :3].mean(-1, keepdims=True)
    base = hexc(S.LOOK.get("hair_color", "#15100d"))
    dark, light = base * 0.55, np.clip(base * 2.3 + 0.03, 0, 1)
    out = col.copy()
    out[..., :3] = dark + (light - dark) * np.clip(lum * 1.3, 0, 1)
    return out


def dark_brows(col):
    out = col.copy()
    base = hexc(S.LOOK.get("brow_color", "#1a120e"))
    out[..., :3] = base + (np.clip(base * 2.0 + 0.02, 0, 1) - base) * col[..., :3].mean(-1, keepdims=True)
    # yoğunluk: seyrek kaş dokusunu dolgunlaştırır (1 = değişmez); a' = 1 - (1 - a)^yoğunluk
    dens = float(S.LOOK.get("brow_density", 1.0))
    if dens != 1.0:
        out[..., 3] = 1.0 - (1.0 - np.clip(out[..., 3], 0, 1)) ** dens
    return out


def soft_lashes(col):
    """Kirpik: siyah yerine çok koyu kahve, biraz daha az opak (alt kirpik sürme gibi durmasın)."""
    out = col.copy()
    out[..., :3] = np.minimum(out[..., :3], 1.0) * 0.0 + hexc("#22170f")
    out[..., 3] = out[..., 3] * 0.8
    return out


def suit_part(src_dir, size):
    """Takım: lacivert korunur, açık mavi gömlek beyaza çekilir, kırmızı kravat bordo + göl motifi."""
    col = load_rgba(os.path.join(src_dir, "NewSuit3.png"), (size, size))
    nrm = load_rgba(os.path.join(src_dir, "NewSuit3-norm.png"), (size, size))[..., :3]
    spec = load_rgba(os.path.join(src_dir, "NewSuit3-spec.png"), (size, size))[..., :3].mean(-1)
    r, g, b = col[..., 0], col[..., 1], col[..., 2]
    # gömlek (açık mavi) -> beyaz, dokusu korunarak
    shirt = (r > 0.55) & (g > 0.65) & (b > 0.7) & (b - r < 0.35)
    shirt_m = np.asarray(Image.fromarray((shirt * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    lum = col[..., :3].mean(-1, keepdims=True)
    white = np.clip(0.80 + 0.22 * (lum - lum[shirt].mean()) / max(lum[shirt].std(), 1e-3) * 0.15, 0.7, 0.98)
    col[..., :3] = np.where(shirt_m[..., None], white * hexc("#f4f3ef"), col[..., :3])
    # kravat (kırmızı) maskesi
    tie = (r > 0.45) & (r - g > 0.25) & (r - b > 0.25)
    tie0 = np.asarray(Image.fromarray((tie * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))
                      .filter(ImageFilter.MaxFilter(3))) > 0
    # satır satır doldur: kravat her satırda dışbükeydir; içteki beyaz noktalar da maskeye girer
    h, w = tie0.shape
    tie_m = np.zeros_like(tie0)
    ys, xs = np.nonzero(tie0)
    rows_c = np.zeros(h, np.float32)
    rows_w = np.zeros(h, np.float32)
    for y in range(ys.min(), ys.max() + 1):
        xr = xs[ys == y]
        if len(xr):
            tie_m[y, xr.min():xr.max() + 1] = True
            rows_c[y] = (xr.min() + xr.max()) / 2
            rows_w[y] = xr.max() - xr.min()
    tie_m = np.asarray(Image.fromarray((tie_m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Göl motifi: her satırda kravatın kendi genişliğine göre ortalanmış tek sütun büyük göl; satırlar
    # arasında küçük altın elmas. Beyaz/fildişi yok: bordo zemin, altın çerçeve, lacivert ve koyu kırmızı
    # dörtlü göl gövdesi. Küçük ekranda bile "sekizgen göl" olarak okunur.
    # satır merkezi ve genişliği gürültülü: kayan medyan + ortalama ile yumuşat
    rr = np.arange(ys.min(), ys.max() + 1)
    cw = rows_w[rr].copy()
    cc = rows_c[rr].copy()
    k = 9
    cw_s = np.array([np.median(cw[max(0, i - k):i + k + 1]) for i in range(len(rr))])
    cc_s = np.array([np.median(cc[max(0, i - k):i + k + 1]) for i in range(len(rr))])
    rows_w = rows_w.copy(); rows_c = rows_c.copy()
    rows_w[rr] = np.convolve(np.pad(cw_s, 6, mode="edge"), np.ones(13) / 13, "valid")
    rows_c[rr] = np.convolve(np.pad(cc_s, 6, mode="edge"), np.ones(13) / 13, "valid")
    yi = np.clip(yy.astype(int), ys.min(), ys.max())
    ref = np.percentile(rows_w[rows_w > 0], 85)
    lw = np.maximum(rows_w[yi], 0.55 * ref)
    s = (xx - rows_c[yi]) / lw                  # -0.5..0.5 kravat genişliği boyunca, ortada 0
    t = (yy - ys.min()) / ref
    pt = 1.15
    gx = s
    gy = (t / pt) - np.floor(t / pt) - 0.5
    d = octa(gx, gy, 0.38, 0.40)
    motif = np.broadcast_to(BORDO, gx.shape + (3,)).copy()
    motif[d < 1.0] = NAVY
    motif[np.abs(d - 1.0) < 0.11] = GOLD
    d2 = octa(gx, gy, 0.15, 0.16)
    motif[d2 < 1.0] = BORDO_L
    motif[np.abs(d2 - 1.0) < 0.22] = GOLD
    # satır arası küçük altın elmas
    dd = np.abs(gx) / 0.09 + np.abs(np.abs(gy) - 0.5) / 0.065
    motif[dd < 1.0] = GOLD
    weave = 0.04 * (fbm(h, w, 4, 2, 11) - 0.5)
    col[..., :3] = np.where(tie_m[..., None], np.clip(motif + weave[..., None], 0, 1), col[..., :3])
    smooth = np.where(tie_m, 0.45, 0.12 + 0.25 * spec)
    ms = np.zeros((h, w, 4), np.float32)
    ms[..., 3] = smooth
    # kravatta ince dokuma kabartısı
    hgt = np.where(tie_m, 0.5 * np.sin(xx * 1.6) * np.sin(yy * 1.6), 0.0)
    tn = normal_from_height(hgt, 0.15)
    nrm = np.where(tie_m[..., None], tn, nrm)
    col[..., 3] = 1.0
    return Part(col, nrm, ms)


def dress_part(tri, region_px, bones):
    """Bordo kadife elbise + yaka, göğüs ve manşet nakışları. Atlas bölgesinde doğrudan üretilir."""
    (x0, y0, x1, y1) = region_px
    W, H = x1 - x0, y1 - y0
    uv = tri["dress__uv"].astype(np.float64)
    co = tri["dress__co"].astype(np.float64)
    nr = tri["dress__n"].astype(np.float64)
    uv_px = np.stack([uv[..., 0] * W, uv[..., 1] * H], -1)
    att, mask = rasterize(uv_px, np.concatenate([co, nr], -1), H, W)
    att, mask2 = dilate(att, mask, 16)
    P = att[..., :3]
    yy, xx = np.mgrid[0:H, 0:W]
    # kadife: düşük frekanslı ışıltı + ince hav
    sheen = fbm(H, W, 64, 3, 5) - 0.5
    pile = fbm(H, W, 2, 2, 9) - 0.5
    col = BORDO[None, None, :] * (1.0 + 0.22 * sheen[..., None] + 0.08 * pile[..., None])
    hgt = 0.25 * pile
    smooth = np.full((H, W), 0.30, np.float32)
    metal = np.zeros((H, W), np.float32)

    def b(name):
        v = bones["mixamorig:" + name]
        return np.array(v[:3]), np.array(v[3:])

    neck_h, _ = b("Neck")
    zc = co[..., 2].reshape(-1)
    xc = co[..., 0].reshape(-1)
    # yaka üst kenarı: gövde (kol olmayan, |x|<0.13) üçgenlerinin en yüksek noktası
    z_top = zc[np.abs(xc) < 0.13].max()
    emb = np.zeros((H, W), bool)

    def paint(region, s, t, period):
        nonlocal col, hgt, smooth
        c, m = band(s, t, period, BORDO, GOLD, GREEN, IVORY)
        sel = region & mask2
        col = np.where(sel[..., None], c, col)
        raised = sel & m
        hgt = np.where(raised, 1.0 + 0.3 * (np.sin(xx * 2.2) * np.sin(yy * 2.2)), hgt)
        smooth[raised] = 0.55
        emb[sel] = True

    # 1) yaka: üst kenardan 3,2 cm'lik şerit (boyun çevresinde açı boyunca)
    ang = np.arctan2(P[..., 0], -(P[..., 1] - neck_h[1]))
    collar = (P[..., 2] > z_top - 0.032) & (np.abs(P[..., 0]) < 0.14)
    t = np.clip((z_top - P[..., 2]) / 0.032, 0, 1)
    paint(collar, ang * 0.09, 1 - t, 0.018)
    # 2) göğüs: önde ortada dikey şerit (Türkmen köýneğinin yaka yarığı nakışı)
    front = P[..., 1] < neck_h[1] - 0.02
    chest = front & (np.abs(P[..., 0]) < 0.030) & (P[..., 2] < z_top - 0.03) & (P[..., 2] > z_top - 0.24)
    paint(chest, P[..., 2], (P[..., 0] + 0.030) / 0.060, 0.022)
    # 3) manşetler: bilekten 6 cm
    for side in ("Left", "Right"):
        hh, _ = b(side + "Hand")
        fa_h, fa_t = b(side + "ForeArm")
        axis = (fa_t - fa_h) / np.linalg.norm(fa_t - fa_h)
        d = ((P - hh[None, None, :]) @ (-axis))
        radial = np.linalg.norm((P - hh) - np.outer(((P - hh) @ axis).ravel(), axis).reshape(P.shape), axis=-1)
        cuff = (d > 0.0) & (d < 0.06) & (radial < 0.08)
        ref = np.cross(axis, [0, 0, 1.0])
        ref /= np.linalg.norm(ref)
        v = (P - hh)
        a = np.arctan2(v @ np.cross(axis, ref), v @ ref)
        paint(cuff, a * 0.035, d / 0.06, 0.016)
    color = np.concatenate([np.clip(col, 0, 1), np.ones((H, W, 1), np.float32)], -1)
    normal = normal_from_height(hgt, 1.2)
    ms = np.zeros((H, W, 4), np.float32)
    ms[..., 0] = metal
    ms[..., 3] = smooth
    print("nakış piksel oranı: %.3f" % emb.mean())
    return Part(color, normal, ms)


def _blur(a, r):
    """Kanal başına Gauss bulanıklığı (Pillow ile)."""
    out = np.empty_like(a)
    for c in range(a.shape[2]):
        im = Image.fromarray(np.clip(a[..., c] * 255, 0, 255).astype(np.uint8))
        out[..., c] = np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0
    return out


def skin_part(tri, bones, path, size, style):
    """Sıcak cilt: hafif sıcak ton, yanaklarda allık, dudakta renk, büyük ölçekli doğal ton farkı.
    Telefonda SSS yok: sıcaklık dokuya pişirilir. B (yarı stilize): ince gözenek/leke ayrıntısı
    yumuşatılır, renk daha düz ve temiz."""
    col = load_rgba(path, (size, size))
    rgb = col[..., :3]
    simplify = S.STYLES[style]["skin_simplify"]
    if simplify > 0:
        smooth = _blur(rgb, 3.5)
        rgb = rgb * (1 - simplify) + smooth * simplify
    # sıcak ton: kırmızı/sarı hafif yukarı, mavi aşağı; gölgeler biraz daha sıcak
    lum = rgb.mean(-1, keepdims=True)
    rgb = rgb * np.array([1.05, 1.0, 0.93]) + (1 - lum) * np.array([0.025, 0.005, -0.01])
    # deri üçgenlerinden 3B konum haritası (yalnızca baş/eller kullanılıyor)
    uv = tri["skin__uv"].astype(np.float64)
    co = tri["skin__co"].astype(np.float64)
    att, mask = rasterize(np.stack([uv[..., 0] * size, uv[..., 1] * size], -1), co, size, size)
    att, mask = dilate(att, mask, 10)
    P = att
    le = np.array(bones["mixamorig:LeftEye"][:3])
    re = np.array(bones["mixamorig:RightEye"][:3])
    eye_c = (le + re) / 2
    ipd = np.linalg.norm(le - re)
    front = P[..., 1] < eye_c[1] + 0.03

    def ellipse(c, rx, rz):
        d = ((P[..., 0] - c[0]) / rx) ** 2 + ((P[..., 2] - c[2]) / rz) ** 2
        return np.exp(-d * 1.6) * front * mask

    # hedef ten (yüz dosyası): yüzün ortalama rengi hedefe çarpımsal olarak çekilir; ayrıntı korunur.
    # Türkmen yüzleri için sıcak açık buğday–buğday; soluk pembe ya da gri değil.
    L = S.LOOK
    if "skin_tone" in L:
        face = mask & front & (np.abs(P[..., 0]) < 0.05) & (P[..., 2] < eye_c[2] + 0.05) & (P[..., 2] > eye_c[2] - 0.11)
        # ağız içi ve dudak (kırmızı) pikselleri ölçüme girmesin
        face &= rgb[..., 1] > 0.62 * rgb[..., 0]
        cur = np.median(rgb[face], axis=0)
        gain = np.clip(hexc(L["skin_tone"]) / np.maximum(cur, 1e-3), 0.4, 2.0) ** float(L.get("skin_tone_strength", 0.85))
        rgb = np.clip(rgb * gain, 0, 1)
        print("ten: kaynak", np.round(cur * 255), "-> hedef", L["skin_tone"], "kazanç", np.round(gain, 3))
    blush = np.zeros((size, size), np.float32)
    for e in (le, re):
        c = e + np.array([np.sign(e[0]) * 0.012, 0, -0.035])
        blush += ellipse(c, 0.026, 0.018)
    blush_col = hexc("#c8705f")
    ba = float(L.get("blush", 0.22))
    rgb = rgb * (1 - ba * blush[..., None]) + blush_col * (ba * blush[..., None])
    # yaş izleri (30–35): çok hafif burun-dudak çizgisi ve göz altı tonu; derinlik normal haritasına da gider
    age = float(L.get("age_lines", 0.0))
    age_h = np.zeros((size, size), np.float32)
    if age > 0:
        for sx in (1, -1):
            a = np.array([sx * 0.017, 0, eye_c[2] - 0.043])
            b = np.array([sx * 0.029, 0, eye_c[2] - 0.079])
            ab = b - a
            tt = np.clip(((P[..., 0] - a[0]) * ab[0] + (P[..., 2] - a[2]) * ab[2]) / (ab @ ab), 0, 1)
            dx = P[..., 0] - (a[0] + tt * ab[0])
            dz = P[..., 2] - (a[2] + tt * ab[2])
            line = np.exp(-(dx * dx + dz * dz) / (0.0032 ** 2)) * np.sin(np.pi * np.clip(tt * 1.1, 0, 1)) ** 0.6
            age_h += line * front * mask
            e = le if sx > 0 else re
            under = np.exp(-(((P[..., 0] - e[0]) / 0.016) ** 2 + ((P[..., 2] - (e[2] - 0.016)) / 0.006) ** 2))
            rgb = rgb * (1 - (0.07 * age * under * front * mask)[..., None] * np.array([0.8, 1.0, 1.0]))
        rgb = rgb * (1 - (0.16 * age * age_h)[..., None])
    # sakal gölgesi (erkek, sakalsız ama yetişkin): çene, üst dudak ve çene hattında çok hafif gri-mavi ton
    bs = float(L.get("beard_shadow", 0.0))
    if bs > 0:
        zr = P[..., 2] - eye_c[2]
        ax = np.abs(P[..., 0])
        top = -0.058 - 0.55 * np.clip(ax - 0.018, 0, None)
        def ss(a, b, x):
            t = np.clip((x - a) / (b - a), 0, 1)
            return t * t * (3 - 2 * t)
        beard = ss(top + 0.006, top - 0.010, zr) * ss(-0.175, -0.150, zr) * ss(0.080, 0.060, ax)
        beard *= mask * (P[..., 1] < eye_c[1] + 0.07)
        lips = ellipse(eye_c + np.array([0, 0, -0.075]), 0.026, 0.010)
        beard *= np.clip(1 - 2.2 * lips, 0, 1)
        stub = 0.75 + 0.5 * fbm(size, size, 2, 2, 91)
        m = np.clip(bs * beard * stub, 0, 1)[..., None]
        rgb = rgb * (1 - m * np.array([0.30, 0.27, 0.20]))
    # dudak: ağız çevresinde zaten kırmızımsı olan pikseller güçlendirilir
    mouth = eye_c + np.array([0, 0, -0.073])
    lipzone = ellipse(mouth, 0.028, 0.011)
    redness = np.clip((rgb[..., 0] - rgb[..., 1]) * 4 - 0.25, 0, 1)
    lipw = (lipzone * redness)[..., None]
    rgb = rgb * (1 - 0.35 * lipw) + hexc("#b8505a") * (0.35 * lipw)
    # büyük ölçekli ton farkı (alın/burun biraz daha sıcak, yüz kenarı biraz daha açık)
    var = fbm(size, size, 128, 2, 77) - 0.5
    rgb = rgb * (1 + 0.04 * var[..., None])
    col = np.concatenate([np.clip(rgb, 0, 1), np.ones((size, size, 1), np.float32)], -1)
    lumn = rgb.mean(-1)
    hgt = lumn - _blur(lumn[..., None], 6)[..., 0] - 0.05 * age_h
    normal = normal_from_height(hgt, 1.5 * (1 - 0.6 * simplify))
    # pürüzsüzlük: dudakta biraz daha parlak (ıslak), alında/burunda hafif yağ parlaması
    smooth = 0.36 + 0.18 * lipzone + 0.05 * ellipse(eye_c + np.array([0, 0, 0.04]), 0.04, 0.03)
    return Part(col, normal, np.stack([np.zeros_like(smooth), np.zeros_like(smooth),
                                        np.zeros_like(smooth), smooth], -1).astype(np.float32))


IRIS_UV, IRIS_R = S.IRIS_UV, S.IRIS_R


def eye_part(path, size, style):
    """Canlı göz: beyazlatılmış sklera (kızarıklık azaltıldı), büyütülmüş sıcak kahve iris, iris
    kenarında koyu halka, yüksek pürüzsüzlük (ıslaklık; parlama gerçek ışıktan)."""
    col = load_rgba(path, (size, size))
    rgb = col[..., :3]
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    u, v = (xx + 0.5) / size, 1 - (yy + 0.5) / size
    # iris büyütme: daha büyük iris = daha az görünen sklera, daha sıcak ve "irkilmemiş" bakış
    s_ir = S.STYLES[style].get("iris_scale", 1.0)
    if s_ir != 1.0:
        su, sv = u.copy(), v.copy()
        for (cu, cv) in IRIS_UV:
            du, dv = u - cu, v - cv
            r = np.hypot(du, dv) / IRIS_R
            outer = 1.5
            # r_out < s: iris içi ölçeklenir; s..outer arası kimliğe yumuşak geçiş
            r_src = np.where(r < s_ir, r / s_ir, 1.0 + (r - s_ir) * (outer - 1.0) / (outer - s_ir))
            m = r < outer
            f = np.where(r > 1e-6, r_src / np.maximum(r, 1e-6), 1.0)
            su = np.where(m, cu + du * f, su)
            sv = np.where(m, cv + dv * f, sv)
        px = np.clip(su * size - 0.5, 0, size - 1).astype(int)
        py = np.clip((1 - sv) * size - 0.5, 0, size - 1).astype(int)
        rgb = rgb[py, px]
        col = np.concatenate([rgb, col[..., 3:]], -1)
        global_r = IRIS_R * s_ir
    else:
        global_r = IRIS_R
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / (mx + 1e-6)
    sclera = np.ones((size, size), bool)
    smooth = np.full((size, size), 0.9, np.float32)
    for (cu, cv) in IRIS_UV:
        r = np.hypot(u - cu, v - cv) / global_r
        sclera &= r > 1.05
        ring = np.exp(-((r - 1.0) / 0.07) ** 2)
        rgb = rgb * (1 - 0.65 * ring[..., None])
        # iris içi: hafif kontrast ve doygunluk
        inside = (r < 0.98)[..., None]
        # iris: kızıllığı azaltılmış sıcak koyu kahve, hafif kontrast
        lum_i = rgb.mean(-1, keepdims=True)
        brown = np.clip(0.55 * rgb + 0.45 * lum_i * np.array([1.05, 0.82, 0.62]), 0, 1)
        if "iris_color" in S.LOOK:   # koyu kahve hedef: iris dokusunun ayrıntısı korunarak renklendirilir
            ic = hexc(S.LOOK["iris_color"])
            brown = np.clip(ic * (0.6 + 1.6 * lum_i), 0, 1)
        rgb = np.where(inside, np.clip((brown - 0.5) * 1.1 + 0.48, 0, 1), rgb)
        # Not: dokuya boyanmış ışık yansıması kullanılmıyor (iki gözün UV'si aynalı, yansıma farklı yere
        # düşüyordu). Parlama, yüksek pürüzsüzlük + geometrideki kornea kubbesiyle gerçek ışıktan gelir.
        smooth = np.maximum(smooth, 0.95 * (r < 1.0))
    # sklera: kızarıklığı azalt, hafif sıcak kırık beyaz
    lum = rgb.mean(-1, keepdims=True)
    white = np.clip(lum * 1.08 + 0.06, 0, 1) * hexc("#f4f0ea")
    w = (sclera & (lum[..., 0] > 0.45))[..., None] * 0.7
    rgb = rgb * (1 - w) + white * w
    col = np.concatenate([np.clip(rgb, 0, 1), np.ones((size, size, 1), np.float32)], -1)
    ms = np.zeros((size, size, 4), np.float32)
    ms[..., 3] = smooth
    return Part(col, flat_normal(size, size), ms)


def teeth_recolor(col):
    """Gri-mavi dişler -> doğal kırık beyaz; diş etleri hafif pembe."""
    rgb = col[..., :3]
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / (mx + 1e-6)
    lum = rgb.mean(-1, keepdims=True)
    tooth = ((sat < 0.25) & (lum[..., 0] > 0.15))[..., None]
    t = np.clip(lum * 1.35 + 0.08, 0, 1) * hexc("#f2ebdc")
    gum = np.clip(rgb * np.array([1.15, 0.95, 1.0]) + 0.04, 0, 1)
    out = col.copy()
    out[..., :3] = np.where(tooth, t, gum)
    return out


def scarf_part(region_px, edge_len=0.55):
    """Başörtüsü: krem zemin, seyrek küçük bordo güller (yeşil yapraklı), yüz kenarında bordo şerit +
    altın zikzak. UV düzeni teacher_spec.SCARF_UV: v >= band_v0 kenar şeridi (u = kenar boyunca),
    altı gerçek ölçekli açılım (u_per_m / v_per_m), bu yüzden desen piksel uzayında eş ölçekli çizilir."""
    cfg = S.SCARF_UV
    (x0, y0, x1, y1) = region_px
    W, H = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xx + 0.5) / W
    v = 1.0 - (yy + 0.5) / H
    SCARF = hexc("#ebe1cc")
    ROSE = hexc("#9a3346")
    ROSE_D = hexc("#6e1f2f")
    LEAF = hexc("#4f7a5e")
    col = np.broadcast_to(SCARF, (H, W, 3)).copy()
    # ~3,2 x 3,5 cm karo (gerçek ölçek), satırlar kaydırmalı
    xm, ym = u / cfg["u_per_m"], v / cfg["v_per_m"]
    gx, gy, row = tile_coords(xm / 0.032, ym / 0.035, 1.0, 1.0)
    px = 1.0 / (W * 0.032 * cfg["u_per_m"])     # karo biriminde bir piksel (kenar yumuşatma)

    def cover(d):                                 # d < 0 içeride; yumuşak kenar
        return np.clip(0.5 - d / (1.5 * px), 0, 1)[..., None]

    r = np.hypot(gx, gy)
    th = np.arctan2(gy, gx)
    petal = 0.20 + 0.07 * np.abs(np.cos(2.5 * th))          # 5 yapraklı gül
    col = col * (1 - cover(r - petal)) + ROSE * cover(r - petal)
    col = col * (1 - cover(r - 0.09)) + ROSE_D * cover(r - 0.09)
    col = col * (1 - cover(r - 0.045)) + GOLD * cover(r - 0.045)
    # iki küçük yaprak
    for sx in (-1, 1):
        lx, ly = gx - sx * 0.30, gy + 0.18
        rot = sx * 0.6
        ax = lx * math.cos(rot) - ly * math.sin(rot)
        ay = lx * math.sin(rot) + ly * math.cos(rot)
        d = np.hypot(ax / 0.11, ay / 0.05) - 1.0
        col = col * (1 - cover(d * 0.05)) + LEAF * cover(d * 0.05)
    # zemin üzerinde ince dokuma
    weave = 0.06 * (fbm(H, W, 3, 2, 21) - 0.5) + 0.04 * (fbm(H, W, 48, 2, 22) - 0.5)
    col = np.clip(col + weave[..., None], 0, 1)
    # kenar şeridi (stile göre 1,2-3,2 cm; u = kenar boyunca 0..1, kenar boyu edge_len m). Motif periyodu
    # şerit genişliğiyle orantılı ve kenar boyuna tam sayıda sığar (dikişte motif kırılmasın)
    edge_t = (1.0 - v) / (1.0 - cfg["band_v0"])
    e = edge_t < 1.0
    period = edge_len / max(1, round(edge_len / (1.1 * cfg["band_m"])))
    if S.SCARF.get("band_style", "motif") == "motif":
        c, m = band(u * edge_len, np.clip(edge_t, 0, 1), period, BORDO, GOLD, GREEN, GOLD)
    else:
        # sade kıvrık kenar: zemin kumaşı + kenara yakın ince dikiş çizgisi (süs şeridi yok)
        tt = np.clip(edge_t, 0, 1)
        c = np.broadcast_to(SCARF, (H, W, 3)).copy() * (1.0 - 0.10 * np.exp(-((tt - 0.10) / 0.06) ** 2))[..., None]
        stitch = (np.abs(tt - 0.55) < 0.05) & (((u * edge_len) / 0.004) % 1.0 < 0.6)
        c[stitch] = ROSE_D * 0.6 + SCARF * 0.4
        c = np.clip(c + weave[..., None], 0, 1)
        m = stitch
    col = np.where(e[..., None], c, col)
    hgt = np.where(e & m, 0.6, 0.0) + 0.3 * (fbm(H, W, 2, 1, 33) - 0.5)
    color = np.concatenate([col, np.ones((H, W, 1), np.float32)], -1)
    ms = np.zeros((H, W, 4), np.float32)
    ms[..., 3] = np.where(e & m, 0.5, 0.33)
    return Part(color, normal_from_height(hgt, 0.8), ms)


def haircap_part(region_px):
    """Açık ön saç (saç kabuğu, kadın): koyu kahve-siyah, geriye taranmış teller; saç çizgisinde alfa
    kesimli düzensiz kenar, ortada ince ayrım çizgisi. UV: u = 0,5 + azimut/240°, v = 0,02 + geriye
    uzaklık (m) * S.HAIR_V_PER_M (bkz. headscarf._hair_cap)."""
    (x0, y0, x1, y1) = region_px
    W, H = x1 - x0, y1 - y0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = (xx + 0.5) / W
    v = 1.0 - (yy + 0.5) / H
    back_m = (v - 0.02) / S.HAIR_V_PER_M
    base = hexc(S.LOOK.get("brow_color", "#1a120e")) if S.LOOK else hexc("#1a120e")
    r = np.random.default_rng(7)
    # teller: v boyunca uzun, u boyunca ince gürültü (tel demetleri)
    def streaks(nu, nv, seed):
        g = np.random.default_rng(seed).random((nv, nu)).astype(np.float32)
        return np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255.0
    s1 = streaks(W // 3, 6, 11)
    s2 = streaks(W // 9, 4, 12)
    hl = 0.55 * s1 + 0.45 * s2
    col = base[None, None, :] * (0.75 + 0.6 * hl[..., None]) + np.array([0.035, 0.022, 0.012]) * hl[..., None]
    # ortadan ayrım: u = 0,5 çevresinde ince, hafif açık çizgi (deri tonu sezilir)
    part = np.exp(-((u - 0.5) / 0.0035) ** 2) * (back_m > 0.004)
    col = col * (1 - 0.35 * part[..., None]) + hexc("#6b4a3a") * 0.35 * part[..., None]
    # saç çizgisi: 2-6 mm düzensiz alfa kenarı (ince tel uçları)
    fr = 0.002 + 0.004 * streaks(W // 2, 1, 13)
    alpha = np.clip((back_m - fr) / 0.0015, 0, 1)
    alpha = np.where(alpha > 0.5, 1.0, 0.0).astype(np.float32)
    color = np.concatenate([np.clip(col, 0, 1), alpha[..., None]], -1)
    hgt = 0.6 * s1 + 0.4 * s2
    ms = np.zeros((H, W, 4), np.float32)
    ms[..., 3] = 0.22
    del r
    return Part(color, normal_from_height(hgt, 0.5), ms)


def silver_part(size):
    col = np.zeros((size, size, 4), np.float32)
    col[..., :3] = hexc("#cfd2d6")
    col[..., 3] = 1
    return Part(col, flat_normal(size, size), ms_map(size, size, 1.0, 0.82))


# ------------------------------------------------------------------ atlas
def compose(who, lod, mat, layout, parts_fn, size):
    color = np.zeros((size, size, 4), np.float32)
    color[..., 3] = 1.0
    normal = flat_normal(size, size)
    ms = ms_map(size, size, 0.0, 0.3)
    for part, (u0, v0, u1, v1) in layout.items():
        x0, x1 = int(round(u0 * size)), int(round(u1 * size))
        y0, y1 = int(round((1 - v1) * size)), int(round((1 - v0) * size))
        p = parts_fn(part, (x0, y0, x1, y1))
        if p is None:
            continue
        w, h = x1 - x0, y1 - y0

        def fit(a):
            if a.shape[0] == h and a.shape[1] == w:
                return a
            ch = a.shape[2]
            mode = {3: "RGB", 4: "RGBA"}[ch]
            return np.asarray(to_img(a, mode).resize((w, h), Image.LANCZOS)).astype(np.float32) / 255.0

        color[y0:y1, x0:x1] = fit(p.color)
        normal[y0:y1, x0:x1] = fit(p.normal)
        ms[y0:y1, x0:x1] = fit(p.ms)
    # normal haritasını yeniden birim uzunluğa getir
    n = normal * 2 - 1
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    normal = n * 0.5 + 0.5
    out = S.texture_dir(who)
    os.makedirs(out, exist_ok=True)
    base = S.material_name(who, lod, mat)
    alpha = mat in S.ALPHA_CLIP_MATERIALS
    to_img(color if alpha else color[..., :3], "RGBA" if alpha else "RGB").save(
        os.path.join(out, base + "_BaseColor.png"), optimize=True)
    to_img(normal, "RGB").save(os.path.join(out, base + "_Normal.png"), optimize=True)
    to_img(ms, "RGBA").save(os.path.join(out, base + "_MetallicSmoothness.png"), optimize=True)
    print("yazıldı", base, size)


def main():
    who, tri_path = sys.argv[1], sys.argv[2]
    tri = dict(np.load(tri_path))
    meta = json.load(open(tri_path.replace(".npz", ".json")))
    src = meta["sources"]
    bones = meta["bones"]
    data = S.mpfb_data()
    have = {k.split("__")[0] for k in tri}

    cache = {}

    def source_part(part):
        if part in cache:
            return cache[part]
        p = None
        if part == "skin":
            p = skin_part(tri, bones, src["skin"]["DiffuseTexture"], 2048, S.STYLE)
        elif part == "suit":
            p = suit_part(os.path.join(data, "clothes", "toigo_male_suit_3"), 2048)
        elif part == "hair":
            hp = src["hair"]["DiffuseTexture"]
            p = part_from_source(hp, 2048, 0.22, recolor=dark_hair, normal_path=(hp.replace("_diffuse", "_normal")
                                 if os.path.exists(hp.replace("_diffuse", "_normal")) else None))
        elif part == "eyebrows":
            p = part_from_source(src["eyebrows"]["DiffuseTexture"], 512, 0.2, recolor=dark_brows)
        elif part == "eyelashes":
            p = part_from_source(src["eyelashes"]["DiffuseTexture"], 512, 0.2, recolor=soft_lashes)
        elif part == "eyes":
            p = eye_part(src["eyes"]["DiffuseTexture"], 1024, S.STYLE)
        elif part == "teeth":
            p = part_from_source(src["teeth"]["DiffuseTexture"], 1024, 0.5, recolor=teeth_recolor)
        elif part == "tongue":
            p = part_from_source(src["tongue"]["DiffuseTexture"], 1024, 0.5, bump=1.0)
        elif part == "silver":
            p = silver_part(256)
        cache[part] = p
        return p

    for lod, mats in S.ATLAS.items():
        size = S.LODS[lod]["tex"]
        for mat, layout in mats.items():
            lay = {k: v for k, v in layout.items() if k in have}
            if not lay:
                continue

            def parts_fn(part, region, lod=lod):
                if part == "dress":
                    return dress_part(tri, region, bones)
                if part == "scarf":
                    return scarf_part(region, meta.get("scarf_edge_len", 0.55))
                if part == "haircap":
                    return haircap_part(region)
                return source_part(part)
            compose(who, lod, mat, lay, parts_fn, size)


if __name__ == "__main__":
    main()
