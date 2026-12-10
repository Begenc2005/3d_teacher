"""A-poz (Unity Humanoid referans iskeleti) ile doğal dinlenme pozu arasında köprü.

Faz 4'te modeller kollar aşağıda, dirsekler hafif bükük doğal bir pozda bağlanır (b2_rest_pose.py). Unity
Humanoid kas uzayı ise karakter .meta'larındaki A-poz iskeletine (humanDescription.skeleton) göre çalışır; klipler
de bu A-poza göre üretilir ve dışa aktarılır. B2 aşaması A-poz düzenleme kemiklerini iskelet verisinde saklar:
RIG.data["apose_rest"] = json {kemik: [baş, kuyruk, roll]} (armatür uzayı).

restore(rig)      : iskeletin dinlenme pozunu A-poza döndürür (klip üretimi ve FBX dışa aktarımı; ağlar kullanılmaz).
to_current(rig, bones, quats) : A-poza göre yerel döndürmeleri o anki dinlenme pozuna göre yerele çevirir
                    (önizleme ve çakışma denetimi: ağlar yeni dinlenme pozuna bağlı). Kemik başına sabit sol çarpan:
                    q_N = (R_N,rel^-1 · R_A,rel) · q_A; R_rel = ebeveyne göre dinlenme döndürmesi.
"""
import json

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

KEY = "apose_rest"


def has_apose(rig):
    return KEY in rig.data


def _apose_matrices(rig):
    data = json.loads(rig.data[KEY])
    out = {}
    for b in rig.data.bones:
        if b.name not in data:
            out[b.name] = b.matrix_local.to_3x3()
            continue
        h, t, roll = data[b.name]
        out[b.name] = bpy.types.Bone.MatrixFromAxisRoll(Vector(t) - Vector(h), roll)
    return out


def _rel(mats, rig, name):
    b = rig.data.bones[name]
    m = mats[name]
    if b.parent:
        m = mats[b.parent.name].inverted() @ m
    return m.to_quaternion()


def correction(rig):
    """{kemik: Quaternion C}: q_N = C @ q_A. A-poz yoksa ya da iskelet zaten A-pozdaysa birim."""
    if not has_apose(rig):
        return {}
    A = _apose_matrices(rig)
    N = {b.name: b.matrix_local.to_3x3() for b in rig.data.bones}
    out = {}
    for b in rig.data.bones:
        c = _rel(N, rig, b.name).inverted() @ _rel(A, rig, b.name)
        if abs(abs(c.w) - 1.0) > 1e-6:
            out[b.name] = c
    return out


def to_current(rig, bones, quats):
    C = correction(rig)
    if not C:
        return quats
    q = quats.copy()
    for i, b in enumerate(bones):
        c = C.get(b)
        if c is None:
            continue
        cw, cx, cy, cz = c.w, c.x, c.y, c.z
        w, x, y, z = q[:, i, 0], q[:, i, 1], q[:, i, 2], q[:, i, 3]
        q[:, i] = np.stack([cw * w - cx * x - cy * y - cz * z,
                            cw * x + cx * w + cy * z - cz * y,
                            cw * y - cx * z + cy * w + cz * x,
                            cw * z + cx * y - cy * x + cz * w], -1)
    return q


def restore(rig):
    """Dinlenme pozunu A-poza döndürür (yalnız iskelet; bağlı ağlar bozulur, bu yüzden ağ kullanılmayan
    adımlarda: klip üretimi ve dışa aktarım)."""
    if not has_apose(rig):
        return False
    data = json.loads(rig.data[KEY])
    view = bpy.context.view_layer
    for o in list(bpy.context.scene.objects):
        if o is not None and o.name in view.objects:
            o.select_set(False)
    view.objects.active = rig
    rig.select_set(True)
    prev = rig.mode
    bpy.ops.object.mode_set(mode='EDIT')
    for eb in rig.data.edit_bones:
        if eb.name in data:
            h, t, roll = data[eb.name]
            eb.head = Vector(h)
            eb.tail = Vector(t)
            eb.roll = roll
    bpy.ops.object.mode_set(mode='OBJECT' if prev != 'POSE' else 'POSE')
    return True
