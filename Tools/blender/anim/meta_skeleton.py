"""Faz 5c — karakter .meta'sındaki Humanoid iskelet açıklamasını (humanDescription.skeleton) yeni modelden yazar.

promote_variant.sh .meta dosyalarını (GUID, Humanoid eşlemesi) korur; ama skeleton listesindeki kemik konum ve
dönüşleri modelin ilk içe aktarıldığı boydan kalır. Unity Humanoid kemik konumlarını bu açıklamadan aldığı için
model boyu/baş ölçüsü değişince (Faz 5c: kadın 1,80 -> 1,64 m) Unity'de kemikler eski yerinde kalır: kalça
~10 cm yüksek, gözler ~7 mm önde (göz küreleri yüzden taşar).

Bu araç iskeleti A-poza döndürür (apose.restore, Unity referansı), unity_skeleton.compute ile Unity'nin yazdığı
biçimde konum/dönüşleri hesaplar, .meta'daki aynı adlı düğümlere yazar (diğer satırlar, GUID ve human listesi
değişmez) ve tpose_meta.patch ile kolları yine T-poza getirir.

    blender -b Art/Characters/<Ad>/<Ad>.blend -P Tools/blender/anim/meta_skeleton.py -- <Ad>_LOD0.fbx.meta ...

Kollar, kliplerin dışa aktarıldığı öğretmene (erkek) göre (--ref):

    blender -b Art/Characters/TeacherMale/TeacherMale.blend -P .../meta_skeleton.py -- --dump erkek_apoz.json
    blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P .../meta_skeleton.py -- \
        --ref erkek_apoz.json Assets/Characters/TeacherMale/TeacherMale_LOD0.fbx.meta <kadın .meta> ...

Neden --ref: Humanoid kas değerlerini açıklamadaki poza göre aktarır (kas 0 = açıklama pozu). Klipler erkek
iskeletiyle, Blender'da A-poza göre yerel dönüşler olarak üretilir ve iki öğretmende de böyle denetlenir (Blender:
aynı yerel dönüş, kadının kendi A-pozuna). Kadının A-pozu erkeğinkinden farklıdır (Faz 5c: ön kol 11°, üst kol
3,8°). İki açıklama da tam T-pozdayken Unity dirsek açısını erkekle aynı tutar, Blender ise kadının A-pozuna göre
uygular. Fark point_board'da sağ elde 4,5 cm idi ve ön kol göğse 10 mm giriyordu. --ref ile kadının kol
açıklaması "kadın A-pozu · (erkek A-pozu⁻¹ · erkek açıklaması)" olur. Böylece kas sıfırı iki öğretmende aynı yerel
farka denk gelir. Diğer kemikler A-pozdadır (erkekte de öyle).
Sonuç: fark yarıya indi (point_board 10 -> 7,1 mm) ama sınırın altına inmedi; Humanoid kas eksenlerini açıklamanın
dünya yönelimine göre de kurduğu için tam eşleşmiyor. Bu yüzden kullanılmıyor: kadın, kendi iskeletiyle dışa
aktarılmış klip setini oynatır (export_clips.py, Assets/Animations/TeacherFemale). Klip ve karakter açıklaması aynı
olunca Unity pozu Blender'la 1-3 mm içinde aynıdır. Karakter .meta'sı --ref olmadan (T-poz) yazılır.
"""
import json
import os
import re
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import apose  # noqa: E402
import tpose_meta as T  # noqa: E402
import unity_skeleton as U  # noqa: E402


ARM_BONES = [T.P + side + b for side in ("Left", "Right") for b in ("Arm", "ForeArm", "Hand")]


def ref_arms(skel, ref_apose, ref_meta_text):
    """Kol açıklaması: kendi A-pozu · (ref A-pozu⁻¹ · ref açıklaması), Unity yerel dönüş biçiminde."""
    own = {s["name"]: s["rotation"] for s in skel}
    ra = {s["name"]: s["rotation"] for s in ref_apose}
    rd = {m.group(2): [float(m.group(i)) for i in (6, 7, 8, 9)] for m in T._SKEL.finditer(ref_meta_text)}
    return {n: T.qmul(own[n], T.qmul(T.qinv(ra[n]), rd[n])) for n in ARM_BONES}


def refresh(text, skel, arms=None):
    d = {s["name"]: s for s in skel}
    n = 0

    def rep(m):
        nonlocal n
        name = m.group(2)
        if name not in d or name == "Armature":
            return m.group(1)
        n += 1
        s = re.sub(r"position: \{[^}]*\}", "position: {x: %.9g, y: %.9g, z: %.9g}" % tuple(d[name]["position"]),
                   m.group(1))
        return re.sub(r"rotation: \{[^}]*\}",
                      "rotation: {x: %.9g, y: %.9g, z: %.9g, w: %.9g}" % tuple(d[name]["rotation"]), s)

    out = T._SKEL.sub(rep, text)
    if arms is None:
        out, k = T.patch(out)
        return out, n, k
    for name, q in arms.items():
        out = re.sub(r"(    - name: %s\n      parentName: [^\n]*\n      position: \{[^}]*\}\n      )rotation: \{[^}]*\}"
                     % re.escape(name), lambda m: m.group(1) + "rotation: {x: %.9g, y: %.9g, z: %.9g, w: %.9g}" % tuple(q),
                     out)
    return out, n, len(arms)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    rig = bpy.data.objects["Armature"]
    if not apose.restore(rig):
        print("UYARI: apose_rest yok, dinlenme iskeleti kullanılıyor")
    skel = U.compute(rig, "__kök__")["skeleton"]
    if argv[0] == "--dump":
        with open(argv[1], "w") as fh:
            json.dump(skel, fh, indent=1)
        print("META_ISKELET A-poz ->", argv[1])
        sys.exit(0)
    arms, how = None, "kol kemiği T-poz"
    if argv[0] == "--ref":
        with open(argv[1]) as fh:
            ref_apose = json.load(fh)
        with open(argv[2], encoding="utf-8") as fh:
            arms = ref_arms(skel, ref_apose, fh.read())
        argv, how = argv[3:], "kol kemiği referansa göre"
    for path in argv:
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        out, n, k = refresh(src, skel, arms)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out)
        print("META_ISKELET", path, n, "düğüm,", k, how)
