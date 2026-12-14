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


def _symmetric_hairline(color, tri, bones, who=None):
    """Saç kartının ön saç çizgisini 3B konumdan yeniden kurar. Kaynak dokuda başın sol ve sağ yarısının
    alfa sınırı farklıydı: Unity'de (alfa kırpma) alnın ortasında basamak görünüyordu. Ön yarıda saç çizgisi
    yüksekliği her açı için iki yarının ortalamasıdır, açıya göre yumuşatılır; kenar ince tel gürültüsüyle
    yumuşak ama simetriktir. Arka/yan (kulak arkası) kaynak alfası korunur."""
    h, w = color.shape[:2]
    uv = tri["hair__uv"].astype(np.float64)
    att, m = rasterize(np.stack([uv[..., 0] * w, uv[..., 1] * h], -1), tri["hair__co"].astype(np.float64), h, w)
    att, m = dilate(att, m, 6)
    head = np.array(bones["mixamorig:Head"][:3])
    x, y, z = att[..., 0], att[..., 1] - head[1], att[..., 2]
    th = np.degrees(np.arctan2(x, -y))
    a = color[..., 3]
    nb = 72
    bins = np.clip(((th + 180) / 360 * nb).astype(int), 0, nb - 1)
    zl = np.full(nb, np.nan)
    sel = m & (a > 0.5) & (z > head[2] - 0.02)
    for i in range(nb):
        q = sel & (bins == i)
        if q.sum() > 20:
            zl[i] = np.percentile(z[q], 3)
    ang = (np.arange(nb) + 0.5) / nb * 360 - 180
    mir = np.array([np.argmin(np.abs(ang + t)) for t in ang])
    both = np.where(np.isnan(zl), zl[mir], np.where(np.isnan(zl[mir]), zl, 0.5 * (zl + zl[mir])))
    idx = np.arange(nb)
    ok = ~np.isnan(both)
    both = np.interp(idx, idx[ok], both[ok], period=nb)
    k = np.exp(-0.5 * (np.arange(-4, 5) / 1.8) ** 2)
    k /= k.sum()
    both = np.convolve(np.pad(both, 4, mode="wrap"), k, "valid")
    zline = np.interp(th, ang, both, period=360)
    # Faz 4b: kenar yumuşak ve düzgün (yakın planda testere dişi görünmesin): çizgi yalnız geniş ölçekte hafif
    # dalgalanır (24 px hücre, ±1,5 mm), geçiş 14 mm boyunca yumuşak artar; ince tel dokusu konumu değil yalnız
    # yarı saydam saçaktaki alfayı biraz kırar (Unity'de çekirdek alfa >= 0,85 opak, altı karışımla çizilir)
    soft = S.HAIRLINE_SOFT.get(who)
    out = color.copy()
    front = np.clip((100 - np.abs(th)) / 15, 0, 1) * m
    if soft:
        # Faz 4d: alın çizgisi yakın planda yırtık/tırtıklı görünmesin. Alfa yalnız 3B konumun düzgün bir
        # fonksiyonu: geniş (soft["width"]) yumuşak geçiş, çok hafif geniş ölçekli dalga; piksel gürültüsü yok.
        # Tel uçları yalnız açıya bağlı (saç çizgisine dik, düzenli ince taraklar; soft["tip"] m genlik,
        # soft["tip_deg"] derece aralık). Geçiş bandında tel renk kontrastı bulanık renge karışır: yarı saydam
        # bantta koyu/açık tel çizgileri "yırtık" gibi okunmasın.
        wave = (fbm(h, w, 64, 2, 41) - 0.5) * soft["wave"]
        nt = int(round(360 / soft["tip_deg"]))
        rng = np.random.default_rng(47)
        tips = rng.random(nt + 1)
        tips[-1] = tips[0]
        ti = (th + 180) / 360 * nt
        i0 = np.clip(np.floor(ti).astype(int), 0, nt - 1)
        fr = ti - i0
        fr = fr * fr * (3 - 2 * fr)
        tip = (tips[i0] * (1 - fr) + tips[i0 + 1] * fr - 0.5) * soft["tip"]
        edge = np.clip((z - zline + wave + tip) / soft["width"] + 0.5, 0, 1)
        edge = edge * edge * (3 - 2 * edge)
        band = front * (1 - edge)
        blur = np.stack([_blur2(color[..., c], 10) for c in range(3)], -1)
        out[..., :3] = color[..., :3] * (1 - band[..., None]) + blur * band[..., None]
    else:
        wave = (fbm(h, w, 24, 2, 41) - 0.5) * 0.003
        edge = np.clip((z - zline + wave) / 0.014 + 0.5, 0, 1)
        edge = edge * edge * (3 - 2 * edge)
        fine = fbm(h, w, 3, 2, 43)
        edge = edge * (1.0 - 0.35 * (1.0 - edge) * fine)
    out[..., 3] = a * (1 - front) + edge * front
    print("saç çizgisi: ön merkez z %.3f, şakak (±50°) %.3f / %.3f" % (
        np.interp(0, ang, both), np.interp(-50, ang, both), np.interp(50, ang, both)))
    # alın çizgisinin altındaki ağ sınırı (önde, alfanın zaten ~0 olduğu yer): açık kenar yumuşatması burada
    # uygulanmaz; çizginin üstündeki kart kenarları yine yumuşatılır
    lim = -0.25 * soft["width"] if soft else -0.004
    def on_hairline(pa, pb):
        for q in (pa, pb):
            t = np.degrees(np.arctan2(q[0], -(q[1] - head[1])))
            if abs(t) > 85 or q[2] - np.interp(t, ang, both, period=360) > lim:
                return False
        return True
    _symmetric_hairline.on_hairline = on_hairline
    return out


def feather_open_borders(color, tri, part, px, skip=None):
    """Faz 4c: saç kabuğunun açık kenarları (tepe ve arkadaki pul kartlar, ense) dokuda opak bitiyordu; yakın
    planda siluet köşeli/bloklu görünüyordu. Ağın sınır kenarlarına (3B'de tek üçgenin kullandığı kenar; UV dikişleri
    sayılmaz) UV'de px pikselden yakın alfa yumuşakça sıfıra iner. Unity: çekirdek alfa >= 0,85 opak, altı saçak
    karışımı (TeacherHair.shader)."""
    from collections import Counter
    h, w = color.shape[:2]
    co = tri[part + "__co"].astype(np.float64)
    uv = tri[part + "__uv"].astype(np.float64)
    key = np.round(co, 5)
    cnt = Counter()
    for t in key:
        for a, b in ((0, 1), (1, 2), (2, 0)):
            cnt[frozenset((tuple(t[a]), tuple(t[b])))] += 1
    dist = np.full((h, w), np.inf, np.float32)
    nseg = nskip = 0
    for t, u in zip(key, uv):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if cnt[frozenset((tuple(t[a]), tuple(t[b])))] != 1:
                continue
            if skip is not None and skip(t[a], t[b]):
                nskip += 1
                continue
            nseg += 1
            p0 = np.array([u[a, 0] * w, (1 - u[a, 1]) * h])
            p1 = np.array([u[b, 0] * w, (1 - u[b, 1]) * h])
            x0, x1 = int(max(0, min(p0[0], p1[0]) - px - 1)), int(min(w - 1, max(p0[0], p1[0]) + px + 1))
            y0, y1 = int(max(0, min(p0[1], p1[1]) - px - 1)), int(min(h - 1, max(p0[1], p1[1]) + px + 1))
            if x1 < x0 or y1 < y0:
                continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
            d = p1 - p0
            ll = max(float(d @ d), 1e-9)
            tt = np.clip(((gx - p0[0]) * d[0] + (gy - p0[1]) * d[1]) / ll, 0, 1)
            dd = np.hypot(gx - (p0[0] + tt * d[0]), gy - (p0[1] + tt * d[1])).astype(np.float32)
            sub = dist[y0:y1 + 1, x0:x1 + 1]
            np.minimum(sub, dd, out=sub)
    k = np.clip(dist / px, 0, 1)
    k = k * k * (3 - 2 * k)
    out = color.copy()
    out[..., 3] = out[..., 3] * k
    # Faz 4d: alın çizgisindeki kenarlar atlanır (skip): oranın alfası 3B'de zaten yumuşak (_symmetric_hairline);
    # ağ sınırının üçgen zikzakı alın çizgisine taşınmasın
    print("saç açık kenar: %d kenar (%d alın çizgisi kenarı atlandı), %d px yumuşak geçiş" % (nseg, nskip, px))
    return out


def dark_brows(col):
    out = col.copy()
    base = hexc(S.LOOK.get("brow_color", "#1a120e"))
    out[..., :3] = base + (np.clip(base * 2.0 + 0.02, 0, 1) - base) * col[..., :3].mean(-1, keepdims=True)
    # yoğunluk: seyrek kaş dokusunu dolgunlaştırır (1 = değişmez); a' = 1 - (1 - a)^yoğunluk
    dens = float(S.LOOK.get("brow_density", 1.0))
    if dens != 1.0:
        out[..., 3] = 1.0 - (1.0 - np.clip(out[..., 3], 0, 1)) ** dens
    # incelik: a' = a^k (k > 1): yarı saydam kenar telleri silinir, kaş çizgisi incelir (Faz 4b, kadın)
    thin = float(S.LOOK.get("brow_thin", 1.0))
    if thin != 1.0:
        out[..., 3] = np.clip(out[..., 3], 0, 1) ** thin
    return out


def soft_lashes(col):
    """Kirpik: siyah yerine çok koyu kahve, biraz daha az opak (alt kirpik sürme gibi durmasın)."""
    out = col.copy()
    out[..., :3] = np.minimum(out[..., :3], 1.0) * 0.0 + hexc("#22170f")
    out[..., 3] = out[..., 3] * float(S.LOOK.get("lash_alpha", 0.8) if S.LOOK else 0.8)
    return out


def combine_normals(a, b):
    """İki [0,1] kodlu teğet uzayı normalini birleştirir (UDN)."""
    na, nb = a * 2 - 1, b * 2 - 1
    n = np.stack([na[..., 0] + nb[..., 0], na[..., 1] + nb[..., 1], na[..., 2]], -1)
    n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    return n * 0.5 + 0.5


def _inner_distance(mask, n):
    """Maske içinde kenara piksel uzaklığı (n'de doyar)."""
    d = np.zeros(mask.shape, np.float32)
    im = Image.fromarray((mask * 255).astype(np.uint8))
    for _ in range(n):
        a = np.asarray(im) > 0
        d += a
        im = im.filter(ImageFilter.MinFilter(3))
    return d


def suit_part(src_dir, size, tri=None, bones=None):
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
    # Ceket kumaşı: düz lacivert yün (ince çizgiler arka orta dikişte kırık çizgi gibi görünüyordu) ve UV adası
    # kenarı taşma payı: kaynakta ada kenarında açık mavi fon + eğik normal şeridi vardı; Unity'de küçük mip
    # seviyelerinde dikişte ince koyu çizgi olarak görünüyordu. Adalar 12 px dışa lacivertle genişletilir.
    navy = np.array([0.102, 0.129, 0.208], np.float32)
    core = np.all(np.abs(col[..., :3] - navy) < 0.03, -1)

    def morph(m, filt, n):
        return np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(filt(n))) > 0

    island = morph(morph(core, ImageFilter.MaxFilter, 5), ImageFilter.MinFilter, 5)
    keep = tie_m | shirt_m | (col[..., :3].max(-1) < 0.09)          # kravat, gömlek, düğmeler
    pad = morph(island, ImageFilter.MaxFilter, 25) & ~keep
    wool = pad | (island & ~keep)
    weave = fbm(h, w, 2, 2, 23) - 0.5
    col[..., :3] = np.where(wool[..., None], np.clip(navy * (1.0 + 0.06 * weave[..., None]), 0, 1), col[..., :3])
    nrm = np.where(wool[..., None], normal_from_height(weave, 0.12), nrm)
    ms[..., 3] = np.where(wool, 0.16, ms[..., 3])
    # Faz 4 ayrıntıları. Kaynak UV adaları gerçek kalıp parçaları: ada kenarı = dikiş ya da katlanmış kenar.
    # (a) kenar boyunca bastırılmış dikiş oluğu + dikiş payı kabarıklığı ve ince gölge (küçük ekranda da okunur)
    # (b) yün twill dokusu (çapraz ince çizgi), (c) dirsek içi akordeon ve koltuk altı kırışıkları (3B konumdan)
    jacket = island & ~keep
    dist = _inner_distance(jacket, 12)
    sc = size / 2048.0
    groove = np.exp(-0.5 * ((dist - 2.5 * sc) / (1.6 * sc)) ** 2)
    ridge = np.exp(-0.5 * ((dist - 6.5 * sc) / (2.2 * sc)) ** 2)
    hgt2 = np.where(jacket, -1.6 * groove + 0.6 * ridge, 0.0)
    twill = np.sin((xx + yy) * (2 * np.pi / (3.2 * sc)))
    hgt2 += np.where(jacket, 0.08 * twill, 0.0)
    if tri is not None and "suit__uv" in tri:
        uv = tri["suit__uv"].astype(np.float64)
        att, m3 = rasterize(np.stack([uv[..., 0] * w, uv[..., 1] * h], -1),
                            tri["suit__co"].astype(np.float64), h, w)
        att, m3 = dilate(att, m3, 8)
        fold = _dress_folds(att, m3, bones, torso_folds=False, elbow=1.6, pit=1.0)
        hgt2 += np.where(jacket & ~tie_m, fold * 1.6 / max(sc, 1e-3) * 0.5, 0.0)
    detail = normal_from_height(hgt2.astype(np.float32), 0.9)
    nrm = np.where(jacket[..., None], combine_normals(nrm, detail), nrm)
    # dikiş çizgisinde hafif koyuluk (mikro gölge) ve dikiş payında çok hafif parlaklık
    shade = 1.0 - 0.30 * groove + 0.05 * ridge
    col[..., :3] = np.where(jacket[..., None], col[..., :3] * shade[..., None], col[..., :3])
    col[..., 3] = 1.0
    return Part(col, nrm, ms)


# Faz 5b: kol dikişi (m): düzlemin omuz ekleminden dışa uzaklığı ve eğimi, kol ekseninden en çok yarıçap, oluk genişliği
# (Gauss sigma), kabartı yüksekliği birimi ve renk koyulaşması
SEAM = {"offset": 0.035, "tilt": 0.0, "radius": 0.11, "width": 0.0018, "depth": 1.0, "shade": 0.08}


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
    ref_look = S.FEMALE_LOOK == "ref"     # Faz 6: 5f1202c elbisesi (kullanıcının seçtiği görünüm)
    # Faz 4b: mat kadife (parlak lekeler olmasın): ışıltı farkı azaltıldı, pürüzsüzlük düşük
    col = BORDO[None, None, :] * (1.0 + (0.22 if ref_look else 0.12) * sheen[..., None] + 0.08 * pile[..., None])
    # Faz 5a: hav kabartısı 0,25 -> 0,06 (telefonda dövülmüş/kas tümseği gibi benekli görünüyordu)
    hgt = (0.25 if ref_look else 0.06) * pile
    smooth = np.full((H, W), 0.30 if ref_look else 0.12, np.float32)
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
        smooth[raised] = 0.55 if ref_look else 0.35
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
    # Faz 4: kumaş kıvrımları (normal haritasında). Gövdede göğüs altından aşağı yumuşak dikey dökümler,
    # kollarda dirsek içinde akordeon kırışıklar, koltuk altında ışınsal kırışıklar. Nakışlı yerler düz kalır.
    # Faz 5a: kollarda dirsek akordeonu/koltuk altı kırışıkları ve sırttaki yatay gerginlik kaldırıldı
    # (telefonda kas tanımı gibi tümsek görünüyordu); yalnız göğüs altından aşağı yumuşak dikey döküm kalır.
    fold = _dress_folds(P, mask2, bones, elbow=0.0, pit=0.0, back=0.0) * (~emb)
    hgt = hgt + (0.0 if ref_look else fold)
    # Faz 5b: takma kol (set-in sleeve) dikişi omuz ucunda: kol eksenine dik, omuz ekleminden geçen düzlemle
    # kumaşın kesiştiği halka. İnce oluk + iki yanında hafif kabarık dikiş payı, çok hafif koyu çizgi.
    seam = np.zeros((H, W), np.float32)
    for side in (() if ref_look else ("Left", "Right")):
        sh, _ = b(side + "Arm")
        el, _ = b(side + "ForeArm")
        ax = (el - sh) / np.linalg.norm(el - sh)
        # düzlem: omuz ucundan (eklemin 'offset' dışından) geçer, normali yatay dışa yönden kol eksenine doğru
        # 'tilt' kadar döner (0 = dikey düzlem: önde ve arkada koltuk altına dik iner)
        out = np.array([np.sign(sh[0]), 0.0, 0.0])
        n = out * (1 - SEAM["tilt"]) + ax * SEAM["tilt"]
        n /= np.linalg.norm(n)
        v = P - sh
        d = v @ n - SEAM["offset"]
        radial = np.linalg.norm(v - (v @ ax)[..., None] * ax, axis=-1)
        near = (radial < SEAM["radius"]) & mask2 & ~emb
        g = np.exp(-0.5 * (d / SEAM["width"]) ** 2)
        a = np.exp(-0.5 * ((np.abs(d) - 2.2 * SEAM["width"]) / SEAM["width"]) ** 2)
        seam = np.maximum(seam, np.where(near, g, 0))
        hgt = hgt + np.where(near, -SEAM["depth"] * g + 0.35 * SEAM["depth"] * a, 0)
    col = col * (1.0 - SEAM["shade"] * seam[..., None])
    # ezik kadife: havın yönü bölgeden bölgeye değişir -> parlaklıkta düşük frekanslı lekeler
    crush = fbm(H, W, 24, 3, 31) - 0.5
    if not ref_look:
        col = col * (1.0 + 0.05 * crush[..., None] * (~emb)[..., None])
        smooth = np.where(emb, smooth, np.clip(0.30 + 0.04 * crush, 0.18, 0.42))
    color = np.concatenate([np.clip(col, 0, 1), np.ones((H, W, 1), np.float32)], -1)
    normal = normal_from_height(hgt, 1.2)
    ms = np.zeros((H, W, 4), np.float32)
    ms[..., 0] = metal
    ms[..., 3] = smooth
    print("nakış piksel oranı: %.3f" % emb.mean())
    return Part(color, normal, ms)


def _dress_folds(P, mask, bones, torso_folds=True, elbow=1.1, pit=0.9, back=0.4):
    """Kıvrım yüksekliği (piksel başına 3B konumdan). Değer ~±2 (normal_from_height güç 1.2 ile)."""
    def b(name):
        v = bones["mixamorig:" + name]
        return np.array(v[:3]), np.array(v[3:])
    hips, _ = b("Hips")
    neck, _ = b("Neck")
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    th = np.arctan2(x, -(y - hips[1]))
    hgt = np.zeros(x.shape, np.float32)
    # kol (Arm/ForeArm) mesafesi: gövdeyi koldan ayırmak için
    arm_d = np.full(x.shape, 9.0)
    for side in ("Left", "Right"):
        for seg in ("Arm", "ForeArm"):
            h, t = b(side + seg)
            ax = t - h
            L = np.linalg.norm(ax)
            ax = ax / L
            v = P - h
            a = np.clip(v @ ax, 0, L)
            d = np.linalg.norm(v - a[..., None] * ax, axis=-1)
            arm_d = np.minimum(arm_d, d)
        # dirsek akordeonu: dirsekten ±7 cm, iç (ön) tarafta güçlü
        e, _ = b(side + "ForeArm")
        h, _ = b(side + "Arm")
        wv, _ = b(side + "Hand")
        ua = (e - h) / np.linalg.norm(e - h)
        fa = (wv - e) / np.linalg.norm(wv - e)
        axis = (ua + fa) / np.linalg.norm(ua + fa)
        v = P - e
        along = v @ axis
        radial = v - along[..., None] * axis
        rn = np.linalg.norm(radial, axis=-1)
        near = (rn < 0.075) & (np.abs(along) < 0.12)
        front = np.clip(-(radial[..., 1]) / np.maximum(rn, 1e-6), 0, 1)       # -Y ön: dirsek içi
        env = np.exp(-0.5 * (along / 0.055) ** 2) * (0.35 + 0.65 * front)
        wav = np.sin(along / 0.017 * np.pi + 1.3 * np.sin(np.arctan2(radial[..., 2], radial[..., 0]) * 2))
        hgt += np.where(near, elbow * env * np.sign(wav) * np.abs(wav) ** 0.6, 0)
        # koltuk altı: omuzdan gövdeye ışınsal kısa kırışıklar
        sh = h
        v = P - sh
        r = np.linalg.norm(v, axis=-1)
        pitm = (r < 0.11) & (v[..., 2] < 0.0)
        ang = np.arctan2(v[..., 2], v[..., 1])
        hgt += np.where(pitm, pit * np.exp(-((r - 0.05) / 0.035) ** 2) * np.sin(ang * 9.0), 0)
    torso = (arm_d > 0.075) & torso_folds
    # gövde: göğüs altından aşağı artan dikey dökümler (geniş, düzensiz aralıklı)
    z_bust = neck[2] - 0.22
    ramp = np.clip((z_bust - z) / 0.25, 0, 1) ** 1.2
    warp = 0.25 * np.sin(z * 9.0 + th * 2.0)
    f = (0.55 * np.sin(th * 7.0 + 0.6 + warp) + 0.35 * np.sin(th * 11.0 + 2.1 - warp)
         + 0.20 * np.sin(th * 17.0 + 4.0))
    hgt += np.where(torso, 1.7 * ramp * np.tanh(1.6 * f), 0)
    # sırtta kürek kemiği altında hafif yatay gerginlik
    blade = np.clip((np.abs(th) - 2.0) / 0.6, 0, 1)
    hgt += np.where(torso, back * blade * np.exp(-((z - (neck[2] - 0.18)) / 0.05) ** 2) * np.sin(z / 0.03 * np.pi), 0)
    return _blur2(hgt.astype(np.float32), 2) * mask


def _blur2(a, r, passes=2):
    """2B float kutu bulanıklığı (ayrılabilir, kenarda yansıma)."""
    k = 2 * r + 1
    for _ in range(passes):
        for ax in (0, 1):
            p = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(2)], mode="reflect")
            c = np.cumsum(p, axis=ax, dtype=np.float64)
            c = np.concatenate([np.zeros_like(np.take(c, [0], axis=ax)), c], axis=ax)
            a = ((np.take(c, range(k, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - k), axis=ax)) / k
                 ).astype(np.float32)
    return a


def _blur(a, r):
    """Kanal başına Gauss bulanıklığı (Pillow ile)."""
    out = np.empty_like(a)
    for c in range(a.shape[2]):
        im = Image.fromarray(np.clip(a[..., c] * 255, 0, 255).astype(np.uint8))
        out[..., c] = np.asarray(im.filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255.0
    return out


def skin_part(tri, bones, path, size, style, who=None):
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
    # pürüzsüzlük: dudakta biraz daha parlak (ıslak), alında/burunda hafif yağ parlaması. Faz 4d (kadın): ıslak
    # dudak yarım profilde uzak köşede ince parlak çizgi yapıp gülümsemeyi sırıtma gibi gösteriyordu
    smooth = 0.36 + S.LIP_GLOSS.get(who, 0.18) * lipzone + 0.05 * ellipse(eye_c + np.array([0, 0, 0.04]), 0.04, 0.03)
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


def teeth_shade(part, tri, shade):
    """Faz 4d: ağız içindeki yan/arka dişler gölgede kalır (telefonda AO yok). Gülümsemede dudak köşesindeki
    aralıktan görünen parlak yan dişler yarım profilde ince beyaz bir çizgi yapıp gülümsemeyi sırıtma gibi
    gösteriyordu. Diş dokusu, ön kesicilerden (|x| < inner) yanlara (|x| > outer) doğru `dark` oranında
    koyulaşır; dişin 3B konumu UV'den taranır."""
    col = part.color.copy()
    size = col.shape[0]
    uv = tri["teeth__uv"].astype(np.float64)
    co = tri["teeth__co"].astype(np.float64)
    att, mask = rasterize(np.stack([uv[..., 0] * size, uv[..., 1] * size], -1), co, size, size)
    att, mask = dilate(att, mask, 8)
    cx = co[..., 0].mean()
    ax = np.abs(att[..., 0] - cx)
    t = np.clip((ax - shade["inner"]) / (shade["outer"] - shade["inner"]), 0, 1)
    k = 1 - shade["dark"] * t * t * (3 - 2 * t)
    k = np.where(mask, k, 1.0)
    col[..., :3] *= k[..., None]
    print("diş gölgesi: %d piksel, en koyu %.2f" % (mask.sum(), k.min()))
    return Part(col, part.normal, part.ms)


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


def _hair_flow_deg(az_abs):
    """Saçın taranma yönü (derece): 0 = saç çizgisinden dik geriye, + = ayrımdan uzağa (yana-geriye).
    headscarf._hair_flow ile aynı tablo (S.HAIR_FLOW)."""
    f = np.array(S.HAIR_FLOW)
    return np.interp(np.abs(az_abs), f[:, 0], f[:, 1])


def _strand_layer(Wp, Hp, strands, ss=2):
    """Telleri (piksel uzayında çoklu çizgi, genişlik, renk) süper örneklemeli çizer.
    Dönüş: renk (H, W, 3), kaplama (H, W) 0..1."""
    from PIL import ImageDraw
    cov = Image.new("L", (Wp * ss, Hp * ss), 0)
    col = Image.new("RGB", (Wp * ss, Hp * ss), (0, 0, 0))
    dc, dk = ImageDraw.Draw(cov), ImageDraw.Draw(col)
    for pts, width, c in strands:
        q = [(x * ss, y * ss) for x, y in pts]
        w = max(1, int(round(width * ss)))
        dk.line(q, fill=tuple(int(255 * min(1.0, max(0.0, k))) for k in c), width=w, joint="curve")
        dc.line(q, fill=255, width=w, joint="curve")
    cov = cov.resize((Wp, Hp), Image.BOX)
    col = col.resize((Wp, Hp), Image.BOX)
    k = np.asarray(cov).astype(np.float32) / 255.0
    c = np.asarray(col).astype(np.float32) / 255.0
    return c / np.maximum(k[..., None], 1e-3), k


def haircap_part(region_px):
    """Açık ön saç (kadın, Ş2): parçanın kendi 0..1 alanında iki bölge (bkz. headscarf._hair_cap/_hair_cards).

    v < S.HAIR_CARD_V0: saç kabuğu. u = 0,5 + azimut/240°, v = HAIR_V_OFF + saç çizgisinden geriye (m) * HAIR_V_PER_M.
      Teller taranma yönünde (ayrımdan yana-geriye); saç çizgisinde yumuşak alfa geçişi (S.HAIRLINE_SOFT["female"],
      Faz 4e; eskiden çizginin altına inen alfa kesimli kısa teller), kök bölgesinde tel rengi tene doğru açılır.
    v >= S.HAIR_CARD_V0: S.HAIR_CARD_TILES tutam karosu (kartlar). u = karo + enine 0..1, v = kökten uca.
      Her karo bir tutam: kökte seyrek başlayan, uca doğru 2-3 alt tutama toplanan teller; kenarlar düzensiz.
    Renk: kaş renginden koyu kahve-siyah; tel başına ton farkı ve geniş, yumuşak bir parlaklık bandı."""
    (x0, y0, x1, y1) = region_px
    W, H = x1 - x0, y1 - y0
    r = np.random.default_rng(20261207)
    base = hexc(S.LOOK.get("brow_color", "#1a120e")) if S.LOOK else hexc("#1a120e")
    base = 0.85 * base + 0.15 * hexc("#3a2418")              # biraz sıcak kahve (düz siyah plastik durur)
    skin = hexc(S.LOOK.get("skin_tone", "#a97a59")) if S.LOOK else hexc("#a97a59")
    hi = hexc("#4a3428")
    color = np.zeros((H, W, 4), np.float32)
    color[..., :3] = base
    hgt = np.zeros((H, W), np.float32)
    smooth = np.full((H, W), 0.3, np.float32)
    lod_scale = W / 2048.0                                    # LOD1'de doku yarı boyutta: teller en az 1 px
    min_w = 1.0

    def strand_color(shade, sheen):
        return np.clip(base * shade + hi * sheen, 0, 1)

    # ---------------------------------------------------------------- kabuk (v < HAIR_CARD_V0)
    vsplit = int(round(H * (1.0 - S.HAIR_CARD_V0)))        # piksel satırı: üstü kartlar, altı kabuk
    Hs = H - vsplit
    r_head = 0.095
    px_per_m_x = W / (math.radians(240.0) * r_head)
    px_per_m_y = H * S.HAIR_V_PER_M

    def shell_px(x_m, back_m):                                # (yanal m, geriye m) -> kabuk karosunda piksel
        u = 0.5 + x_m / (math.radians(240.0) * r_head)
        v = S.HAIR_V_OFF + back_m * S.HAIR_V_PER_M
        return u * W, Hs - v * H                              # karonun alt kenarı v=0

    yy, xx = np.mgrid[0:Hs, 0:W].astype(np.float32)
    u = (xx + 0.5) / W
    v = (Hs - yy - 0.5) / H
    back_m = (v - S.HAIR_V_OFF) / S.HAIR_V_PER_M
    x_m = (u - 0.5) * math.radians(240.0) * r_head
    az = (u - 0.5) * 240.0
    th = np.radians(_hair_flow_deg(az)) * np.sign(az)
    # akış boyunca hizalı tel gürültüsü: koordinat = yanal - tan(akış) * geriye
    xs = x_m - np.tan(th) * np.maximum(back_m, 0)

    def streak(period_m, seed, along_m=0.03):
        g = np.random.default_rng(seed)
        n = 4096
        tab = g.random(n).astype(np.float32)
        k = (xs / period_m) % n
        i0 = np.floor(k).astype(int) % n
        f = k - np.floor(k)
        f = f * f * (3 - 2 * f)
        a = tab[i0] * (1 - f) + tab[(i0 + 1) % n] * f
        # boyuna yavaş değişim
        ph = g.random() * 6.28
        return a * (0.8 + 0.2 * np.sin(back_m / along_m * 6.28 + ph + tab[i0] * 6.28))
    fine = streak(0.00035, 1)
    mid = streak(0.0012, 2)
    coarse = streak(0.004, 3)
    shade = 0.78 + 0.40 * (0.45 * fine + 0.35 * mid + 0.20 * coarse)
    # geniş parlaklık bandı (anizotropik yansıma izlenimi): saç çizgisinin ~1 cm gerisinde
    sheen = 0.28 * np.exp(-((back_m - 0.011) / 0.007) ** 2) * (0.5 + 0.5 * mid)
    col = strand_color(shade[..., None], sheen[..., None])
    # ortadan ayrım: ince, hafif açık çizgi (deri sezilir)
    part = np.exp(-((x_m) / 0.0006) ** 2) * (back_m > 0.002)
    col = col * (1 - 0.45 * part[..., None]) + skin * 0.45 * part[..., None]
    # kök bölgesi (saç çizgisinin 0-5 mm gerisi): teller seyrek, ten sezilir -> renk tene doğru açılır
    root = np.clip(1.0 - back_m / 0.005, 0, 1) ** 1.5
    col = col * (1 - 0.12 * root[..., None]) + skin * 0.12 * root[..., None]
    soft = S.HAIRLINE_SOFT.get("female")
    if soft:
        # Faz 4e: alfa saç çizgisinden geriye uzaklığın düzgün fonksiyonu (piksel gürültüsü yok); çok hafif,
        # geniş ölçekli (yanal ~3 cm) dalga. Unity'de alfa >= 0,85 opak çekirdek, altı karışımla çizilir: kenar
        # yakın planda tırtıklı değil yumuşak görünür.
        g_w = np.random.default_rng(6).random(64)
        wave = (np.interp(x_m / 0.03 % 63, np.arange(64), g_w) - 0.5) * 2 * soft["wave"]
        e = np.clip((back_m - soft["center"] + wave) / soft["width"] + 0.5, 0, 1)
        alpha = (e * e * (3 - 2 * e)).astype(np.float32)
    else:
        # temel alfa: düzensiz kenar, saç çizgisinin 0-3 mm gerisinde
        edge = 0.0005 + 0.0025 * streak(0.0025, 4)
        alpha = (back_m > edge).astype(np.float32)
    _et = np.random.default_rng(5).random(400)

    def edge_at(xm):                                          # kenar yaklaşık konumu (teller oradan başlar)
        return 0.0005 + 0.0025 * float(np.interp(xm / 0.0025 % 399, np.arange(400), _et))
    # yumuşak saç çizgisi: kenarın 9 mm altına uzanan, seyrelen ince kısa teller (bebek tüyleri dahil)
    strands = []
    n_str = int(4200 * max(lod_scale, 0.5))
    for _ in range(n_str):
        az0 = r.uniform(-62, 62)
        depth = r.beta(1.0, 3.2) * 0.010                      # saç çizgisinin altına iniş (m), çoğu sığ
        ln = r.uniform(0.002, 0.007) + 0.5 * depth
        x0m = math.radians(az0) * r_head
        b0 = -depth + edge_at(x0m)
        ang = math.radians(float(_hair_flow_deg(abs(az0)))) * np.sign(az0) + r.normal(0, 0.22)
        bend = r.normal(0, 0.35)
        pts = []
        for k in range(9):
            t = k / 8
            a2 = ang + bend * t
            pts.append(shell_px(x0m + math.sin(a2) * ln * t, b0 + math.cos(a2) * ln * t))
        w = max(min_w, r.uniform(0.8, 1.3) * lod_scale)
        c = strand_color(r.uniform(0.75, 1.15), r.uniform(0, 0.12))
        c = c * (1 - min(0.2, depth / 0.02)) + skin * min(0.2, depth / 0.02)   # alttakiler ince: ten hafif sezilir
        strands.append((pts, w, c))
    scol, scov = _strand_layer(W, Hs, strands)
    if soft:
        # kısa teller alfaya katılmaz (testere dişinin kaynağı); yalnız opak bölgede renk dokusu olarak kalır.
        # Geçiş bandında tel renk kontrastı bulanık renge karışır: yarı saydam bantta çizgiler "yırtık" okunmasın
        k = np.clip(scov, 0, 1) * np.clip((alpha - 0.5) / 0.4, 0, 1)
        col = col * (1 - k[..., None]) + scol * k[..., None]
        band = 1.0 - np.clip((alpha - 0.3) / 0.6, 0, 1)
        blur = np.stack([_blur2(col[..., c], 10) for c in range(3)], -1)
        col = col * (1 - band[..., None]) + blur * band[..., None]
    else:
        m = scov > 0.42
        col[m] = scol[m]
        alpha = np.maximum(alpha, m.astype(np.float32))
    color[vsplit:, :, :3] = col
    color[vsplit:, :, 3] = alpha
    hgt[vsplit:] = 0.5 * fine + 0.3 * mid + 0.2 * coarse + 0.3 * scov
    smooth[vsplit:] = 0.26 + 0.18 * sheen / 0.35 * fine

    # ---------------------------------------------------------------- tutam karoları (v >= HAIR_CARD_V0)
    n_t = S.HAIR_CARD_TILES
    tw = W // n_t
    th_px = vsplit
    pad = int(0.02 * H)
    for k in range(n_t):
        g = np.random.default_rng(100 + k)
        strands = []
        n_sub = g.integers(2, 4)
        centers = np.sort(g.uniform(0.25, 0.75, n_sub))
        n_s = int((120 + 40 * g.random()) * max(0.6, lod_scale))
        for _ in range(n_s):
            s0 = g.uniform(0.04, 0.96)
            t0 = g.beta(1.2, 4.0) * 0.30                       # kökte seyrek başlangıç (yumuşak saç çizgisi)
            c_t = centers[np.argmin(np.abs(centers - s0))]
            pull = g.uniform(0.35, 0.75)
            wave_a, wave_f, wave_p = g.uniform(0.005, 0.02), g.uniform(1.0, 2.5), g.uniform(0, 6.28)
            pts = []
            for i in range(13):
                t = t0 + (1.0 - t0) * i / 12
                s = s0 + (c_t - s0) * pull * (t ** 1.3) + wave_a * math.sin(wave_f * 6.28 * t + wave_p)
                pts.append((k * tw + s * tw, th_px - pad - t * (th_px - 2 * pad)))
            w = max(min_w, g.uniform(2.0, 4.0) * lod_scale * 2.0)
            c = strand_color(g.uniform(0.8, 1.12), g.uniform(0.0, 0.15))
            strands.append((pts, w, c))
        scol, scov = _strand_layer(tw, th_px, [([(x - k * tw, y) for x, y in pts], w, c) for pts, w, c in strands])
        m = scov > 0.42
        tile = np.zeros((th_px, tw, 4), np.float32)
        tile[..., :3] = scol
        # tel boyunca parlaklık bandı (kartın ortası ~ kabuktaki bant)
        tt = 1.0 - (np.arange(th_px, dtype=np.float32) + 0.5) / th_px
        band = 0.18 * np.exp(-((tt - 0.40) / 0.15) ** 2)
        tile[..., :3] = np.clip(tile[..., :3] + hi * band[:, None, None] * scov[..., None], 0, 1)
        tile[..., 3] = m
        color[:th_px, k * tw:(k + 1) * tw] = tile
        hgt[:th_px, k * tw:(k + 1) * tw] = scov
        smooth[:th_px, k * tw:(k + 1) * tw] = 0.25 + 0.15 * band[:, None] / 0.25
    color[:th_px, n_t * tw:, 3] = 0.0
    ms = np.zeros((H, W, 4), np.float32)
    ms[..., 3] = smooth
    return Part(color, normal_from_height(hgt, 0.6), ms)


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
            p = skin_part(tri, bones, src["skin"]["DiffuseTexture"], 2048, S.STYLE, who)
        elif part == "suit":
            p = suit_part(os.path.join(data, "clothes", "toigo_male_suit_3"), 2048, tri, bones)
        elif part == "hair":
            hp = src["hair"]["DiffuseTexture"]
            p = part_from_source(hp, 2048, 0.22, recolor=dark_hair, normal_path=(hp.replace("_diffuse", "_normal")
                                 if os.path.exists(hp.replace("_diffuse", "_normal")) else None))
            if "hair__uv" in tri:
                p = Part(_symmetric_hairline(p.color, tri, bones, who), p.normal, p.ms)
                fpx = S.HAIR_EDGE_FEATHER_PX.get(who, 0)
                if fpx:
                    skip = getattr(_symmetric_hairline, "on_hairline", None) if S.HAIRLINE_SOFT.get(who) else None
                    p = Part(feather_open_borders(p.color, tri, "hair", fpx, skip), p.normal, p.ms)
        elif part == "eyebrows":
            p = part_from_source(src["eyebrows"]["DiffuseTexture"], 512, 0.2, recolor=dark_brows)
        elif part == "eyelashes":
            p = part_from_source(src["eyelashes"]["DiffuseTexture"], 512, 0.2, recolor=soft_lashes)
        elif part == "eyes":
            p = eye_part(src["eyes"]["DiffuseTexture"], 1024, S.STYLE)
        elif part == "teeth":
            p = part_from_source(src["teeth"]["DiffuseTexture"], 1024, 0.5, recolor=teeth_recolor)
            if who in S.TEETH_SHADE:
                p = teeth_shade(p, tri, S.TEETH_SHADE[who])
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
