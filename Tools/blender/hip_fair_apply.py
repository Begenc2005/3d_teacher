"""Faz 8a1/8a2: kalça/etek adımını mevcut bir .blend'deki elbiseye uygular ve başka yola kaydeder.

  blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/hip_fair_apply.py -- female <çıkış.blend> [fair|slim]

  fair (varsayılan, Faz 8a1): hip_fair + sil_fair (siluet düzeltme)
  slim (Faz 8a2): hip_slim (kalça inceltme; aynı çözümsel alan Body'ye de uygulanır, kalça derisi son ağda yoksa
        hiçbir köşe taşınmaz)
  blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/mesh_transplant.py -- \\
      <çıkış.blend> female Outfit Outfit_LOD1          (slim: taşınan Body/Body_LOD1 de eklenir)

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
import hip_slim as HS  # noqa: E402
import surface_smooth as SS  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, OUT = argv[0], argv[1]
MODE = argv[2] if len(argv) > 2 else "fair"
RIG = bpy.data.objects["Armature"]
SURF = S.SURFACE_SMOOTH[WHO]


def coords(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


tgt = None
names = ("Outfit", "Outfit_LOD1") + (("Body", "Body_LOD1") if MODE == "slim" else ())
for name in names:
    o = bpy.data.objects[name]
    before = coords(o)
    if MODE == "slim":
        HS.apply_object(o, RIG, S.BONE_PREFIX, S.HIP_SLIM[WHO])
    else:
        tgt = HF.apply_object(o, RIG, S.BONE_PREFIX, S.HIP_FAIR[WHO], target=tgt)
    moved = np.linalg.norm(coords(o) - before, axis=1) > 1e-7
    if not moved.any():
        print("NORMAL BÖLGE %s: taşınan köşe yok" % name)
        continue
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
