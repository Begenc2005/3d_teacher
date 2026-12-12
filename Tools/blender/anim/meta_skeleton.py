"""Faz 5c — karakter .meta'sındaki Humanoid iskelet açıklamasını (humanDescription.skeleton) yeni modelden yazar.

promote_variant.sh .meta dosyalarını (GUID, Humanoid eşlemesi) korur; ama skeleton listesindeki kemik konum ve
dönüşleri modelin ilk içe aktarıldığı boydan kalır. Unity Humanoid kemik konumlarını bu açıklamadan aldığı için
model boyu/baş ölçüsü değişince (Faz 5c: kadın 1,80 -> 1,64 m) Unity'de kemikler eski yerinde kalır: kalça
~10 cm yüksek, gözler ~7 mm önde (göz küreleri yüzden taşar).

Bu araç iskeleti A-poza döndürür (apose.restore, Unity referansı), unity_skeleton.compute ile Unity'nin yazdığı
biçimde konum/dönüşleri hesaplar, .meta'daki aynı adlı düğümlere yazar (diğer satırlar, GUID ve human listesi
değişmez) ve tpose_meta.patch ile kolları yine T-poza getirir.

    blender -b Art/Characters/<Ad>/<Ad>.blend -P Tools/blender/anim/meta_skeleton.py -- <Ad>_LOD0.fbx.meta ...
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


def refresh(text, skel):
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
    out, k = T.patch(out)
    return out, n, k


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    rig = bpy.data.objects["Armature"]
    if not apose.restore(rig):
        print("UYARI: apose_rest yok, dinlenme iskeleti kullanılıyor")
    skel = U.compute(rig, "__kök__")["skeleton"]
    for path in argv:
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        out, n, k = refresh(src, skel)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(out)
        print("META_ISKELET", path, n, "düğüm,", k, "kol kemiği T-poz")
