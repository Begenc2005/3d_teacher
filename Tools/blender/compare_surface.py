"""Faz 6a ölçümü: iki derlemenin (ör. Faz 6 ve Faz 6a) ağlarını karşılaştırır.

  blender -b <X>.blend -P compare_surface.py -- --dump x.npz          (dünya konumları, köşe normalleri)
  python3 Tools/blender/compare_surface.py once.npz sonra.npz rapor.json

Rapor:
  - nesne başına en büyük köşe taşıması (Outfit dışındakiler 0 olmalı),
  - Outfit: göğüs tepesi bölgesi (tepeden 9 cm) dışında/içinde en büyük taşıma,
  - siluet: önden (x-z) ve yandan (y-z) 1 cm'lik yükseklik dilimlerinde kumaşın en dış noktalarının farkı,
    göğüs tepesi bandı (tepe z ± 9 cm, yalnız ön yüz) ayrı.
"""
import json
import sys

import numpy as np

APEX_R = 0.09


def dump(out):
    import bpy
    d = {}
    for o in bpy.data.objects:
        if o.type == 'MESH':
            d["co_" + o.name] = np.array([o.matrix_world @ v.co for v in o.data.vertices])
            o.data.calc_loop_triangles()
            t = np.empty(len(o.data.loop_triangles) * 3, np.int64)
            o.data.loop_triangles.foreach_get("vertices", t)
            d["tri_" + o.name] = t.reshape(-1, 3)
    np.savez(out, **d)
    print("DUMP", out, len(d))


def samples(co, tri, n=6):
    """Üçgen yüzeyinden düzenli barisentrik örnekler (aynı topolojide iki derleme aynı noktaları verir)."""
    pts = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            u, v = i / n, j / n
            pts.append((1 - u - v) * co[tri[:, 0]] + u * co[tri[:, 1]] + v * co[tri[:, 2]])
    return np.concatenate(pts)


def nearest(a, b):
    """a'nın her noktasının b'ye en yakın uzaklığı (kaba kuvvet, parça parça)."""
    out = np.empty(len(a))
    for s in range(0, len(a), 2000):
        out[s:s + 2000] = np.sqrt(((a[s:s + 2000, None, :] - b[None]) ** 2).sum(-1)).min(1)
    return out


def silhouette(co, axis, zbins):
    """z dilimi başına axis yönünde en küçük ve en büyük değer."""
    lo, hi = [], []
    for z0 in zbins:
        m = (co[:, 2] >= z0) & (co[:, 2] < z0 + 0.01)
        lo.append(co[m, axis].min() if m.any() else np.nan)
        hi.append(co[m, axis].max() if m.any() else np.nan)
    return np.array(lo), np.array(hi)


def compare(a_path, b_path, out):
    A, B = np.load(a_path), np.load(b_path)
    rep = {"objects": {}}
    for k in A.files:
        if not k.startswith("co_") or k not in B.files:
            continue
        name = k[3:]
        if A[k].shape == B[k].shape and np.array_equal(A["tri_" + name], B["tri_" + name]):
            rep["objects"][name] = round(1000 * float(np.linalg.norm(A[k] - B[k], axis=1).max()), 3)
        else:   # topoloji farklı (seyreltilmiş LOD1): yüzeyler arası iki yönlü en yakın nokta uzaklığı
            sa, sb = samples(A[k], A["tri_" + name], 3), samples(B[k], B["tri_" + name], 3)
            rep["objects"][name + " (yüzey, Hausdorff)"] = round(1000 * float(max(nearest(sa, sb).max(),
                                                                                   nearest(sb, sa).max())), 3)
    for name in ("Outfit", "Outfit_LOD1"):
        a, b = A["co_" + name], B["co_" + name]
        if a.shape != b.shape:
            continue
        d = np.linalg.norm(a - b, axis=1)
        apex = []
        for sgn in (1, -1):
            m = (sgn * a[:, 0] > 0.04) & (a[:, 2] > 1.15) & (a[:, 2] < 1.45)
            i = np.nonzero(m)[0][np.argmin(a[m, 1])]
            apex.append(a[i])
        da = np.min([np.linalg.norm(a - p, axis=1) for p in apex], axis=0)
        rep[name] = {"gogus_tepesi": [[round(float(x), 3) for x in p] for p in apex],
                     "tepe_bolgesi_disi_en_cok_mm": round(1000 * float(d[da > APEX_R].max()), 2),
                     "tepe_bolgesi_ici_en_cok_mm": round(1000 * float(d[da <= APEX_R].max()), 2),
                     "ortalama_mm": round(1000 * float(d.mean()), 3)}
    a, b = A["co_Outfit"], B["co_Outfit"]
    apex = rep["Outfit"]["gogus_tepesi"]
    a, b = samples(a, A["tri_Outfit"]), samples(b, B["tri_Outfit"])
    zbins = np.arange(0.85, 1.55, 0.01)
    az = float(np.mean([p[2] for p in apex]))
    band = (zbins + 0.005 > az - APEX_R) & (zbins + 0.005 < az + APEX_R)
    sil = {}
    for name, axis in (("onden_x", 0), ("yandan_y", 1)):
        la, ha = silhouette(a, axis, zbins)
        lb, hb = silhouette(b, axis, zbins)
        dl, dh = np.abs(la - lb), np.abs(ha - hb)
        if axis == 1:   # yandan: ön yüz (min y) göğüs bandında ayrı
            sil["yandan_on_gogus_bandi_mm"] = round(1000 * float(np.nanmax(dl[band])), 2)
            sil["yandan_on_bant_disi_mm"] = round(1000 * float(np.nanmax(dl[~band])), 2)
            sil["yandan_arka_mm"] = round(1000 * float(np.nanmax(dh)), 2)
        else:
            sil["onden_mm"] = round(1000 * float(np.nanmax(np.maximum(dl, dh))), 2)
    rep["siluet"] = sil
    json.dump(rep, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    if "--dump" in sys.argv:
        dump(sys.argv[sys.argv.index("--dump") + 1])
    else:
        compare(*sys.argv[1:4])
