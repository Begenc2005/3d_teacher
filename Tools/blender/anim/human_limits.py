"""Faz 4b — Humanoid kol kas sınırları (karakter ve klip .meta'ları aynı, geniş).

Unity Humanoid, klibi kas uzayına çevirirken açıları varsayılan kas aralıklarında kırpar (ör. üst kol
"Arm Front-Back" ±100°, el "Hand In-Out" ±40°). Üst kol gövdenin önünden karşıya ~85°'den fazla döndüğünde
(point_board geçişi, explain, talk_1/3, praise, think) dirsek Blender'dakinden 5-15 cm geride/içeride kalıyor
ve ön kol gövdeye giriyordu; Blender'daki içe geçme ölçüsü (mesh_pen) bu pozları göremiyordu.

Kaynak (klip) ve hedef (karakter) avatarlarında omuz, üst kol, ön kol ve el için aynı geniş aralık
(merkez 0) verilince kas değeri = açı / aralık her iki tarafta aynı ölçekle çevrilir: Unity, Blender'da
üretilen ve ölçülen pozu kırpmadan oynatır. Diğer kemikler varsayılanda kalır.

    python3 human_limits.py <dosya.meta> ...   (karakter .meta'larını yerinde günceller)
export_clips.py klip .meta'larını yazarken aynı işlevi kullanır.
"""
import math
import re
import sys

WIDE = 170.0
ARM_BONES = {
    "LeftShoulder": "LeftArm", "RightShoulder": "RightArm",
    "LeftUpperArm": "LeftForeArm", "RightUpperArm": "RightForeArm",
    "LeftLowerArm": "LeftHand", "RightLowerArm": "RightHand",
    "LeftHand": "LeftHandMiddle1", "RightHand": "RightHandMiddle1",
}
PREFIX = "mixamorig:"

_SKEL = re.compile(r"    - name: (\S+)\n      parentName: [^\n]*\n      position: \{x: ([^,]+), y: ([^,]+), z: ([^}]+)\}")
_HUMAN = re.compile(r"(    - boneName: \S+\n      humanName: (\S+)\n      limit:\n)"
                    r"        min: [^\n]*\n        max: [^\n]*\n        value: [^\n]*\n        length: [^\n]*\n"
                    r"        modified: [^\n]*\n")


def patch(text):
    """Meta metnindeki kol kemiklerinin sınırlarını genişletir; (yeni metin, değişen kemik sayısı)."""
    pos = {m.group(1): tuple(float(m.group(i)) for i in (2, 3, 4)) for m in _SKEL.finditer(text)}
    count = [0]

    def rep(m):
        human = m.group(2)
        child = ARM_BONES.get(human)
        if child is None:
            return m.group(0)
        p = pos.get(PREFIX + child)
        length = math.sqrt(sum(c * c for c in p)) if p else 0.1
        count[0] += 1
        return (m.group(1) +
                "        min: {x: %g, y: %g, z: %g}\n" % (-WIDE, -WIDE, -WIDE) +
                "        max: {x: %g, y: %g, z: %g}\n" % (WIDE, WIDE, WIDE) +
                "        value: {x: 0, y: 0, z: 0}\n" +
                "        length: %.6f\n" % length +
                "        modified: 1\n")

    return _HUMAN.sub(rep, text), count[0]


if __name__ == "__main__":
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        out, n = patch(src)
        if n != len(ARM_BONES):
            raise SystemExit("%s: %d/%d kol kemiği bulundu" % (path, n, len(ARM_BONES)))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
        print("KAS_SINIRI", path, n)
