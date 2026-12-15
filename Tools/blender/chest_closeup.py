"""Faz 6a: göğüs/gövde yakın planı (Blender, render_utils ışığı ve gri fon, dinlenme pozu, LOD0).

blender -b <Ad>.blend -P Tools/blender/chest_closeup.py -- <çıktı_dir> <etiket>
  -> <etiket>_front.png, <etiket>_threequarter.png (35°), <etiket>_side.png (90°)
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_utils as R  # noqa: E402

out, tag = sys.argv[sys.argv.index("--") + 1:][:2]
os.makedirs(out, exist_ok=True)
rig = bpy.data.objects["Armature"]
for c in bpy.data.collections:
    for o in c.objects:
        if o.type == 'MESH':
            o.hide_render = not c.name.endswith("LOD0")
cam = R.setup_scene(samples=64, res=(560, 640))
sp = rig.matrix_world @ rig.data.bones["mixamorig:Spine2"].head_local
target = (0, sp.y, sp.z + 0.04)
for view, yaw in (("front", 0), ("threequarter", 35), ("side", 90)):
    R.aim_camera(cam, target, yaw, 1.0, height=target[2] + 0.05, lens=50)
    R.render(os.path.join(out, "%s_%s.png" % (tag, view)))
print("YAKIN PLAN", out, tag)
