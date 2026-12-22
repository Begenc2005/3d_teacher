"""Faz 8a1/8a2 ölçüm dosyası (docs/previews/faz8a*/olcum.json): iki derlemenin elbise silueti açı değişimi ve kesitleri.

  python3 Tools/blender/sil_report.py <once.npz> <sonra.npz> <ad_once> <ad_sonra> <olcum.json>

npz: body_measure.py --dump. Kesitler her 5 mm (body_measure.slices, kol hariç); siluet = kesitin o yöndeki uç noktası
(xl/xr: önden sol/sağ kenar, front/back: yandan ön/arka). Açı değişimi = ardışık 5 mm parçaların eğim açıları farkı;
aralık etek ucu (+3 mm) -> bel kilidi (z 1153,5 mm). Eğrilik işareti (|değişim| > 1°): + dışbükey, - içbükey.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import body_measure as BM  # noqa: E402

Z_TOP = 1.1535
KEYS = ("xl", "xr", "front", "back")


def lines(d, name):
    rows = [r for r in BM.slices(d, name) if r["z"] <= Z_TOP]
    z = np.array([r["z"] for r in rows])
    out = {}
    for k in KEYS:
        v = np.array([r[k] for r in rows])
        a = np.degrees(np.arctan2(np.diff(v), np.diff(z)))
        t = a[:-1] - a[1:]
        s = t if k in ("xr", "back") else -t
        zz = np.round(z[1:-1] * 1000).astype(int)
        order = np.argsort(np.abs(t))[::-1][:3]
        big = np.abs(t) > 1.0
        sg = np.sign(s[big])
        out[k] = {"en_buyuk_derece": round(float(np.abs(t).max()), 1), "z_mm": int(zz[order[0]]),
                  "ilk3": [[int(zz[i]), round(float(abs(t[i])), 1)] for i in order],
                  "8_derece_ustu": int((np.abs(t) > 8).sum()),
                  "isaret_degisimi_1derece_ustu": int((np.diff(sg) != 0).sum()),
                  "egrilik_isaretleri_z": [[int(q), "+" if x > 0 else "-", round(float(abs(x)), 1)]
                                           for q, x in zip(zz[big], s[big])],
                  "her_5mm": [[int(q), round(float(abs(x)), 1)] for q, x in zip(zz, t)]}
    return {"z_araligi_mm": [round(z[0] * 1000, 1), round(z[-1] * 1000, 1)], "hatlar": out}


def main(fa, fb, na, nb, out):
    a, b = dict(np.load(fa)), dict(np.load(fb))
    rep = {"tanim": __doc__.split("\n\n", 2)[2].strip()}
    for n, tag in (("Outfit", "LOD0"), ("Outfit_LOD1", "LOD1")):
        rep["%s_%s" % (na, tag)] = lines(a, n)
        rep["%s_%s" % (nb, tag)] = lines(b, n)
    r = BM.report(a, b)
    rep["olcu_%s_a_gore" % na] = r["degisim"]
    rep["gogus_alti_ustu_siluet_farki_mm"] = r["siluet_farki_gogus_alti_ustu_mm"]
    rep["bel_kalca_cevre_orani"] = {na: r["once"]["bel_kalca_orani"], nb: r["sonra"]["bel_kalca_orani"]}
    rep["bel_kalca_en_orani"] = {na: r["once"]["bel_kalca_en_orani"], nb: r["sonra"]["bel_kalca_en_orani"]}
    for key, lab in (("bel", "bel_kesiti"), ("yanlar", "yanlar_kesiti"), ("kalca", "kalca_kesiti"),
                     ("popo_en_arka", "popo_en_arka_kesiti")):
        o, s = r["once"][key], r["sonra"][key]
        rep[lab] = {k: {na: o[k], nb: s[k]} for k in o}
    ra, rb = BM.slices(a), BM.slices(b)

    def widest(rows):
        q = max((x for x in rows if 0.85 <= x["z"] <= 0.95), key=lambda x: x["w"])
        return {"z": round(q["z"] * 1000, 1), "w": round(q["w"] * 1000, 1)}
    rep["en_genis_kalca"] = {na: widest(ra), nb: widest(rb)}
    rep["etek_ucu_eni"] = {na: {"z": round(ra[0]["z"] * 1000, 1), "w": round(ra[0]["w"] * 1000, 1)},
                           nb: {"z": round(rb[0]["z"] * 1000, 1), "w": round(rb[0]["w"] * 1000, 1)}}
    open(out, "w").write(json.dumps(rep, indent=1, ensure_ascii=False))
    print("OLCUM", out)


if __name__ == "__main__":
    main(*sys.argv[1:6])
