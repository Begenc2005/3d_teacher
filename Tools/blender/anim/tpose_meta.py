"""Faz 4b — Humanoid avatar iskelet açıklamasında kolları T-poza getirir (karakter ve klip .meta'ları).

Unity Humanoid, avatarın iskelet açıklamasını (humanDescription.skeleton) T-poz kabul eder: kas eksenleri
(üst kol bükümü = kemik yönü vb.) bu pozdan çıkarılır. Açıklama A-pozdaydı (kollar aşağıda); üst kol bükümünün
ekseni gerçek kemik yönüyle hizasız kaldığı için öne salınım "büküm" olarak okunuyor, Unity'de dirsek
Blender'dakinden 5-15 cm geride/içeride çıkıyor, ön kol gövdeye giriyordu (TeacherRetargetDiagTests).

Burada açıklamadaki üst kol, ön kol ve el yatay ve yana hizalanır (Unity'nin "Enforce T-Pose" işlemi gibi);
konumlar, omuzlar, parmaklar ve diğer kemikler değişmez. Karakter ve klip .meta'larının ikisine de aynı işlem
uygulanır (erkekte açıklamalar birebir aynı).

    python3 tpose_meta.py <dosya.meta> ...
export_clips.py klip .meta'larını yazarken aynı işlevi kullanır.
"""
import re
import sys

import numpy as np

P = "mixamorig:"
CHAIN = ["Armature", P + "Root", P + "Hips", P + "Spine", P + "Spine1", P + "Spine2"]
_SKEL = re.compile(r"(    - name: (\S+)\n      parentName: [^\n]*\n      position: \{x: ([^,]+), y: ([^,]+), z: ([^}]+)\}\n"
                   r"      rotation: \{x: ([^,]+), y: ([^,]+), z: ([^,]+), w: ([^}]+)\})")


def qmul(a, b):
    x1, y1, z1, w1 = a
    x2, y2, z2, w2 = b
    return np.array([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2, w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                     w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2, w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2])


def qinv(q):
    return np.array([-q[0], -q[1], -q[2], q[3]]) / np.dot(q, q)


def qrot(q, v):
    return qmul(qmul(q, np.array([v[0], v[1], v[2], 0.0])), qinv(q))[:3]


def from_to(a, b):
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    c = np.cross(a, b)
    d = float(np.dot(a, b))
    if d < -0.999999:
        axis = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
        axis /= np.linalg.norm(axis)
        return np.array([axis[0], axis[1], axis[2], 0.0])
    q = np.array([c[0], c[1], c[2], 1.0 + d])
    return q / np.linalg.norm(q)


def patch(text):
    bones = {}
    for m in _SKEL.finditer(text):
        bones[m.group(2)] = dict(pos=np.array([float(m.group(i)) for i in (3, 4, 5)]),
                                 rot=np.array([float(m.group(i)) for i in (6, 7, 8, 9)]), span=m.span(1))
    root = next(iter(bones))                 # model kökü (kimlik)
    # gövde zincirinin dünya dönüşü (kök kimlik)
    wq, wp = np.array([0, 0, 0, 1.0]), np.zeros(3)
    for n in CHAIN:
        b = bones[n]
        wp = wp + qrot(wq, b["pos"])
        wq = qmul(wq, b["rot"])
    del root
    new = {}
    for side, lateral in (("Left", np.array([-1.0, 0, 0])), ("Right", np.array([1.0, 0, 0]))):
        names = [P + side + n for n in ("Shoulder", "Arm", "ForeArm", "Hand", "HandMiddle1")]
        q, p = wq.copy(), wp.copy()
        world = []
        for n in names:
            b = bones[n]
            p = p + qrot(q, b["pos"])
            q = qmul(q, b["rot"])
            world.append([p.copy(), q.copy()])
        # Arm, ForeArm, Hand: her biri bir sonrakine yatay-yana bakacak şekilde döner (sırayla, çocuk izler)
        for i in (1, 2, 3):
            cur = world[i + 1][0] - world[i][0]
            r = from_to(cur, lateral)
            pivot = world[i][0]
            for j in range(i, len(world)):
                world[j][0] = pivot + qrot(r, world[j][0] - pivot)
                world[j][1] = qmul(r, world[j][1])
        for i in (1, 2, 3):
            parent_q = world[i - 1][1]
            new[names[i]] = qmul(qinv(parent_q), world[i][1])
    out = text
    for n, lq in sorted(new.items(), key=lambda kv: -bones[kv[0]]["span"][0]):
        a, b = bones[n]["span"]
        seg = out[a:b]
        seg = re.sub(r"rotation: \{[^}]*\}", "rotation: {x: %.9g, y: %.9g, z: %.9g, w: %.9g}" % tuple(lq), seg)
        out = out[:a] + seg + out[b:]
    return out, len(new)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as fh:
            src = fh.read()
        out, n = patch(src)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
        print("T_POZ", path, n)
