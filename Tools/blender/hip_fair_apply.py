"""Faz 8a1: kalça/etek düzeltmesini (hip_fair + sil_fair) mevcut bir .blend'deki elbiseye uygular ve başka yola kaydeder.

  blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/hip_fair_apply.py -- female <çıkış.blend>
  blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/mesh_transplant.py -- \\
      <çıkış.blend> female Outfit Outfit_LOD1

Neden: C3 aynı adımı yeni derlemede yapar (relax'tan sonra, normallerden önce). Ancak elbise LOD1'inin üçgenlemesi
(seyreltme + kol ağzı astarı için gövdeden üçgen boşaltma) yeniden derlemede commit'tekiyle birebir çıkmıyor; belin
üstü birebir aynı kalsın diye düzeltme commit'teki ağa uygulanır. Özel normaller yalnız taşınan köşeler ve iki
komşu halkasında yenilenir; geri kalan her şey (topoloji, ağırlıklar, UV, normaller) aynı kalır.
"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hip_fair as HF  # noqa: E402
import surface_smooth as SS  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, OUT = argv[0], argv[1]
RIG = bpy.data.objects["Armature"]
SURF = S.SURFACE_SMOOTH[WHO]


def coords(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


tgt = None
for name in ("Outfit", "Outfit_LOD1"):
    o = bpy.data.objects[name]
    before = coords(o)
    tgt = HF.apply_object(o, RIG, S.BONE_PREFIX, S.HIP_FAIR[WHO], target=tgt)
    moved = np.linalg.norm(coords(o) - before, axis=1) > 1e-7
    nbrs, _ = SS._topology(o)
    region = moved.copy()
    for _ in range(2):
        grow = region.copy()
        for i in np.nonzero(region)[0]:
            grow[nbrs[i]] = True
        region = grow
    SS.smooth_normals(o, SURF, region=region)
    print("NORMAL BÖLGE %s: %d köşe taşındı, %d köşenin normali yenilendi" % (name, moved.sum(), region.sum()))
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True, copy=True)
print("KAYIT", OUT)
