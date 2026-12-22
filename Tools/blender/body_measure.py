"""Faz 8a ölçümü: kadın gövdesinin (elbise yüzeyi) bel/kalça kesitleri ve siluet karşılaştırması.

  blender -b <Ad>.blend -P Tools/blender/body_measure.py -- --dump x.npz        (dinlenme konumları + kemikler)
  python3 Tools/blender/body_measure.py x.npz [rapor.json]                       (tek derlemenin ölçüleri)
  python3 Tools/blender/body_measure.py once.npz sonra.npz rapor.json             (önce/sonra + siluet farkı)

Görünen gövde elbisedir (elbisenin örttüğü deri silinmiştir), bu yüzden ölçüler elbise (Outfit) yüzeyinden alınır.
Kol ağırlığı 0,5'ten büyük köşeler (kollar, kol ağzı) dışarıda kalır. Her 5 mm'de yatay düzlemle üçgen kesiti:
  çevre  kesitin dışbükey zarfının çevresi (mezura gibi: göğüsler arası/göbek çukuru köprülenir)
  en     x genişliği (önden siluet), ön/arka  y'nin en küçük/en büyük değeri (yandan siluet; karakter -Y'ye bakar)
Sabit yükseklikler (Hips kemiğine göre, LEVELS): bel = göbek deliğinin 3,5 cm üstü, yanlar = bel ile kalça arası,
kalça = trokanter hizası. Karın/popo: önceki derlemenin en önde/en arkada olduğu yükseklikte, aynı z'de karşılaştırılır. Siluet farkı: önden (x) ve yandan (y) her 5 mm dilimin dış hatları, iki derleme arasında.
"""
import json
import sys

import numpy as np

STEP = 0.005
ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")
BONES = ("Hips", "Spine", "Spine1", "Spine2", "Neck", "LeftUpLeg", "RightUpLeg", "LeftArm", "RightArm")


def dump(out):
    import bpy
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    prefix = next(b.name[:-4] for b in rig.data.bones if b.name.endswith("Hips"))
    d = {}
    for name in ("Outfit", "Body", "Outfit_LOD1"):
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        me = o.data
        co = np.array([o.matrix_world @ v.co for v in me.vertices])
        arm_idx = [g.index for g in o.vertex_groups if g.name.startswith(prefix) and any(k in g.name for k in ARM_KEYS)]
        arm = np.zeros(len(me.vertices))
        for v in me.vertices:
            arm[v.index] = sum(g.weight for g in v.groups if g.group in arm_idx)
        me.calc_loop_triangles()
        t = np.empty(len(me.loop_triangles) * 3, np.int64)
        me.loop_triangles.foreach_get("vertices", t)
        d["co_" + name], d["arm_" + name], d["tri_" + name] = co, arm, t.reshape(-1, 3)
    for b in BONES:
        bb = rig.data.bones.get(prefix + b)
        if bb is not None:
            d["bone_" + b] = np.array(rig.matrix_world @ bb.head_local)
    np.savez(out, **d)
    print("DUMP", out, sorted(d))


def _hull(pts):
    """2B dışbükey zarf (monoton zincir)."""
    p = sorted(map(tuple, pts))
    if len(p) < 3:
        return np.array(p)

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for q in p:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return np.array(lo[:-1] + hi[:-1])


def section(co, tri, z):
    """z düzleminin üçgenlerle kesişim noktaları (x, y)."""
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    out = []
    for p, q in ((a, b), (b, c), (c, a)):
        m = (p[:, 2] - z) * (q[:, 2] - z) < 0
        t = (z - p[m, 2]) / (q[m, 2] - p[m, 2])
        out.append(p[m, :2] + (q[m, :2] - p[m, :2]) * t[:, None])
    return np.concatenate(out) if out else np.zeros((0, 2))


def slices(d, name="Outfit"):
    co, tri, arm = d["co_" + name], d["tri_" + name], d["arm_" + name]
    tri = tri[(arm[tri] < 0.5).all(1)]
    z0 = co[np.unique(tri), 2].min() + 0.003
    z1 = d["bone_Spine2"][2] + 0.10
    rows = []
    for z in np.arange(z0, z1, STEP):
        s = section(co, tri, z)
        if len(s) < 8:
            continue
        h = _hull(s)
        per = float(np.linalg.norm(np.roll(h, -1, 0) - h, axis=1).sum())
        rows.append(dict(z=float(z), per=per, w=float(s[:, 0].max() - s[:, 0].min()), xl=float(s[:, 0].min()),
                         xr=float(s[:, 0].max()), front=float(s[:, 1].min()), back=float(s[:, 1].max())))
    return rows


def underbust_z(rows, d):
    """Göğüs altı: Spine2 çevresinde ön hattın göğüs tümseğinden sonra ilk içe girdiği (en geride olduğu) yükseklik
    değil; göğüs tepesinin (ön hattın en önde olduğu nokta, Spine1 üstü) altında ön hattın en geride olduğu yer."""
    sp1, sp2 = d["bone_Spine1"][2], d["bone_Spine2"][2] + 0.10
    up = [r for r in rows if sp1 <= r["z"] <= sp2]
    apex = min(up, key=lambda r: r["front"])
    below = [r for r in rows if d["bone_Hips"][2] < r["z"] < apex["z"]]
    ub = max(below, key=lambda r: r["front"] if r["z"] > apex["z"] - 0.12 else -9)
    return apex["z"], ub["z"]


# Ölçü yükseklikleri Hips kemiğine göre (m). Göbek deliği taban mesh'te Hips + 0,159'da (ön orta hattın çukuru);
# bel = göbeğin 3,5 cm üstü, kalça = trokanter hizası (derinin en geniş çevresi), yanlar = bel ile kalça arası.
LEVELS = {"bel": 0.194, "yanlar": 0.09, "kalca": -0.07}
BELLY = (0.02, 0.194)      # alt karın: ön hattın en önde olduğu yer bu aralıkta
SEAT = (-0.11, 0.04)       # popo: arka hattın en geride olduğu yer bu aralıkta


def summary(d, name="Outfit"):
    rows = slices(d, name)
    apex_z, ub_z = underbust_z(rows, d)
    hz = d["bone_Hips"][2]

    def at(z):
        return min(rows, key=lambda r: abs(r["z"] - z))
    lv = {k: at(hz + v) for k, v in LEVELS.items()}
    belly = min((r for r in rows if hz + BELLY[0] <= r["z"] <= hz + BELLY[1]), key=lambda r: r["front"])
    seat = max((r for r in rows if hz + SEAT[0] <= r["z"] <= hz + SEAT[1]), key=lambda r: r["back"])
    ub = at(ub_z)

    def pick(r):
        return {k: round(v * 1000, 1) for k, v in r.items()}
    return dict(
        gogus_tepesi_z=round(apex_z * 1000, 1), gogus_alti_z=round(ub_z * 1000, 1), hips_z=round(hz * 1000, 1),
        gogus_alti=pick(ub), bel=pick(lv["bel"]), yanlar=pick(lv["yanlar"]), kalca=pick(lv["kalca"]),
        karin_en_on=pick(belly), popo_en_arka=pick(seat),
        bel_kalca_orani=round(lv["bel"]["per"] / lv["kalca"]["per"], 3),
        bel_kalca_en_orani=round(lv["bel"]["w"] / lv["kalca"]["w"], 3),
        karin_cikintisi_gogus_altina_gore_mm=round((ub["front"] - belly["front"]) * 1000, 1),
        rows=rows)


def ub_row(rows, z):
    return min(rows, key=lambda r: abs(r["z"] - z))


def silhouette_diff(ra, rb, z_lo):
    """İki derlemenin aynı yükseklik dilimlerinde dış hat farkı (mm), z >= z_lo."""
    out = dict(onden=0.0, yandan_on=0.0, yandan_arka=0.0)
    zb = {round(r["z"], 4): r for r in rb}
    for r in ra:
        if r["z"] < z_lo:
            continue
        q = zb.get(round(r["z"], 4))
        if q is None:
            continue
        out["onden"] = max(out["onden"], abs(r["xl"] - q["xl"]) * 1000, abs(r["xr"] - q["xr"]) * 1000)
        out["yandan_on"] = max(out["yandan_on"], abs(r["front"] - q["front"]) * 1000)
        out["yandan_arka"] = max(out["yandan_arka"], abs(r["back"] - q["back"]) * 1000)
    return {k: round(v, 2) for k, v in out.items()}


def at(rows, z):
    return min(rows, key=lambda r: abs(r["z"] - z))


def report(a, b=None, name="Outfit"):
    sa = summary(a, name)
    rep = {"once" if b is not None else "olcu": {k: v for k, v in sa.items() if k != "rows"}}
    if b is not None:
        sb = summary(b, name)
        rep["sonra"] = {k: v for k, v in sb.items() if k != "rows"}
        o, s = rep["once"], rep["sonra"]
        rep["degisim"] = dict(
            bel_cevre_yuzde=round((s["bel"]["per"] / o["bel"]["per"] - 1) * 100, 2),
            bel_en_yuzde=round((s["bel"]["w"] / o["bel"]["w"] - 1) * 100, 2),
            yanlar_en_yuzde=round((s["yanlar"]["w"] / o["yanlar"]["w"] - 1) * 100, 2),
            kalca_cevre_yuzde=round((s["kalca"]["per"] / o["kalca"]["per"] - 1) * 100, 2),
            kalca_en_yuzde=round((s["kalca"]["w"] / o["kalca"]["w"] - 1) * 100, 2),
            karin_geri_mm=round((at(sb["rows"], o["karin_en_on"]["z"] / 1000)["front"] - o["karin_en_on"]["front"] / 1000)
                                * 1000, 1),
            karin_en_on_geri_mm=round(s["karin_en_on"]["front"] - o["karin_en_on"]["front"], 1),
            popo_ice_mm=round((o["popo_en_arka"]["back"] / 1000 - at(sb["rows"], o["popo_en_arka"]["z"] / 1000)["back"])
                              * 1000, 1))
        z_lo = o["gogus_alti_z"] / 1000
        rep["siluet_farki_gogus_alti_ustu_mm"] = silhouette_diff(sa["rows"], sb["rows"], z_lo)
        rep["profil"] = [dict(z=round(r["z"] * 1000), per_once=round(r["per"] * 1000), per_sonra=round(q["per"] * 1000),
                              en_once=round(r["w"] * 1000), en_sonra=round(q["w"] * 1000),
                              on_once=round(r["front"] * 1000), on_sonra=round(q["front"] * 1000),
                              arka_once=round(r["back"] * 1000), arka_sonra=round(q["back"] * 1000))
                         for r in sa["rows"] for q in [at(sb["rows"], r["z"])] if abs(r["z"] - q["z"]) < STEP / 2 and
                         round(r["z"] * 1000) % 20 < STEP * 1000]
    return rep


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if argv and argv[0] == "--dump":
        dump(argv[1])
    else:
        files = [x for x in argv if x.endswith(".npz")]
        out = next((x for x in argv if x.endswith(".json")), None)
        name = argv[argv.index("--mesh") + 1] if "--mesh" in argv else "Outfit"
        r = report(*[dict(np.load(f)) for f in files], name=name)
        txt = json.dumps(r, indent=1, ensure_ascii=False)
        if out:
            open(out, "w").write(txt)
        print(txt if len(txt) < 6000 else txt[:6000])
