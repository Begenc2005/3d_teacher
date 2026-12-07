"""Aşama C1 — doku üretimi için üçgen verisini dışa aktarır (kaynak UV, dünya konumu, normal).

blender -b b_<who>.blend -P c1_export_tris.py -- <who> <out.npz>
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, OUT = argv[0], argv[1]
data = {}
sources = {}
for o in bpy.data.objects:
    if o.type != 'MESH':
        continue
    me = o.data
    me.calc_loop_triangles()
    mw = np.array(o.matrix_world)
    uvl = me.uv_layers[0].data
    co = np.array([v.co for v in me.vertices])
    co = co @ mw[:3, :3].T + mw[:3, 3]
    nrm = np.array([v.normal for v in me.vertices])
    per = {}
    for t in me.loop_triangles:
        mname = me.materials[t.material_index].name if me.materials else ""
        part = S.part_of(mname, o.name)
        per.setdefault(part, ([], [], []))
        per[part][0].append([tuple(uvl[li].uv) for li in t.loops])
        per[part][1].append(co[list(t.vertices)])
        per[part][2].append(nrm[list(t.vertices)])
        if me.materials and part not in sources:
            mat = me.materials[t.material_index]
            imgs = {n.name: bpy.path.abspath(n.image.filepath) for n in mat.node_tree.nodes
                    if n.type == 'TEX_IMAGE' and n.image}
            sources[part] = imgs
    for part, (uv, c, n) in per.items():
        key = part
        for arr, nm in ((uv, "uv"), (c, "co"), (n, "n")):
            a = np.array(arr, dtype=np.float32)
            k = key + "__" + nm
            data[k] = np.concatenate([data[k], a]) if k in data else a
rig = bpy.data.objects["Armature"]
bones = {b.name: list(rig.matrix_world @ b.head_local) + list(rig.matrix_world @ b.tail_local) for b in rig.data.bones}
np.savez_compressed(OUT, **data)
meta = {"sources": sources, "bones": bones}
_scarf = bpy.data.objects.get("Headscarf")
if _scarf is not None and "edge_len" in _scarf:
    meta["scarf_edge_len"] = float(_scarf["edge_len"])     # kenar şeridinin boyu (m): motif ölçeği
with open(OUT.replace(".npz", ".json"), "w") as f:
    json.dump(meta, f, indent=1)
print("parçalar:", sorted({k.split("__")[0] for k in data}))
