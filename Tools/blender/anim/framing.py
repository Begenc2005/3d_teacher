"""Kadraj (kılavuz bölüm 7) — Blender önizlemesi, klip denetimi ve Unity TeacherFraming.cs için ortak tanım.

Kamera göz hizasında (z = 1,55 m), dikey görüş açısı 27° (≈50 mm, yüz bozulmaz). Kamera açıyı değil uzaklığı
değiştirerek pencereye uyar: istenen bölge hem yükseklik hem genişlik olarak sığacak kadar geri çekilir ve bölgenin
ortasına bakar.

  telefon 1 : 1,85  baş, omuzlar (omuz genişliği ±0,27 m sığar), göğüs, jest yapan eller -> z 0,84..1,84
  tablet  3 : 4     bele kadar                                                          -> z 0,98..1,84

Koordinatlar Blender'dadır (karakter -Y'ye bakar, Z yukarı). Unity'de (x, y, z)B -> (-x, z, -y)U.
"""
import math

EYE_Z = 1.55
VFOV = 27.0
TOP = 1.84
FRAMES = {
    # ad: (en, boy) oranı, istenen alt sınır z, istenen yarı genişlik
    "telefon": dict(aspect=1 / 1.85, bottom=0.98, half_w=0.27),
    "tablet": dict(aspect=3 / 4, bottom=0.98, half_w=0.27),
}


def region(name):
    """Pencerenin gerçekten gördüğü bölge: (z0, z1, yarı_genişlik)."""
    f = FRAMES[name]
    h = TOP - f["bottom"]
    w = 2 * f["half_w"]
    if w / h > f["aspect"]:          # genişlik bağlayıcı: yükseklik büyür (aşağı doğru)
        h = w / f["aspect"]
    else:
        w = h * f["aspect"]
    return TOP - h, TOP, w / 2


def camera(name):
    """(kamera konumu, hedef noktası) Blender koordinatlarında; dikey açı VFOV."""
    z0, z1, _ = region(name)
    h = z1 - z0
    dist = (h / 2) / math.tan(math.radians(VFOV / 2))
    zc = 0.5 * (z0 + z1)
    return (0.0, -dist, EYE_Z), (0.0, 0.0, zc)


def project(p, name, aspect=None):
    """Nokta -> pencere koordinatı (-1..1, -1..1). aspect verilirse o en/boy oranlı aynı kamera (önizleme)."""
    (cx, cy, cz), (tx, ty, tz) = camera(name)
    lx, ly, lz = tx - cx, ty - cy, tz - cz
    n = math.sqrt(lx * lx + ly * ly + lz * lz)
    lx, ly, lz = lx / n, ly / n, lz / n
    rx, ry, rz = ly, -lx, 0.0                      # look x (0,0,1)
    rn = math.sqrt(rx * rx + ry * ry)
    rx, ry = rx / rn, ry / rn
    ux, uy, uz = ry * lz - rz * ly, rz * lx - rx * lz, rx * ly - ry * lx
    dx, dy, dz = p[0] - cx, p[1] - cy, p[2] - cz
    depth = dx * lx + dy * ly + dz * lz
    th = math.tan(math.radians(VFOV / 2))
    asp = FRAMES[name]["aspect"] if aspect is None else aspect
    return (dx * rx + dy * ry + dz * rz) / depth / (th * asp), (dx * ux + dy * uy + dz * uz) / depth / th


# Önizleme: telefon kamerası, tablet genişliğini de kapsayan en/boy oranıyla; iki pencere üstüne çizilir.
PREVIEW_CAM = "telefon"
PREVIEW_ASPECT = 1.04 * region("tablet")[2] / region("telefon")[2] * FRAMES["telefon"]["aspect"]


def preview_boxes(w, h):
    """Önizleme görüntüsünde (piksel) telefon ve tablet pencereleri: {ad: (x0, y0, x1, y1)}."""
    out = {}
    for n in FRAMES:
        z0, z1, hw = region(n)
        pts = [project((sx * hw, 0.0, z), PREVIEW_CAM, PREVIEW_ASPECT) for sx in (-1, 1) for z in (z0, z1)]
        xs = [(x + 1) / 2 * w for x, _ in pts]
        ys = [(1 - y) / 2 * h for _, y in pts]
        out[n] = (min(xs), max(min(ys), 0), max(xs), min(max(ys), h))
    return out


if __name__ == "__main__":
    print("önizleme en/boy", round(PREVIEW_ASPECT, 3), preview_boxes(360, 558))
    for n in FRAMES:
        print(n, [round(v, 3) for v in region(n)], [tuple(round(x, 3) for x in p) for p in camera(n)])
