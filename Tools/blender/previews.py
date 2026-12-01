"""Önizleme render'ları (Cycles CPU, başsız) -> docs/previews/*.png

blender -b Art/Characters/<Ad>/<Ad>.blend -P previews.py -- <male|female>

Üretilen görseller:
  <Ad>_front.png, <Ad>_threequarter.png, <Ad>_side.png   LOD0, 50 mm, göz hizası
  <Ad>_lod1.png                                          LOD1 önden
  <Ad>_visemes.png                                       15 vizem ızgarası (%100)
  <Ad>_expressions.png                                   13 mimik ızgarası (%100)
  <Ad>_poses.png                                         baş ±30° dönme, öne/arkaya eğilme (çakışma kontrolü)
  <Ad>_gaze.png                                          göz kemikleri: öğrenci (0°) / tahta (sol-aşağı 25°)
"""
import math
import os
import subprocess
import sys

import bpy
from mathutils import Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_utils as R  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
NAME = S.CHARACTERS[WHO]["unity_name"]
OUT = os.path.join(S.repo_root(), "docs", "previews")
TMP = os.path.join(os.environ.get("WORK", "/tmp/teacher_build"), "previews", NAME)
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

RIG = bpy.data.objects["Armature"]
P = S.BONE_PREFIX


def show_lod(lod):
    for c in bpy.data.collections:
        for o in c.objects:
            if o.type == 'MESH':
                o.hide_render = not c.name.endswith(lod)


def set_shape(name, value=1.0):
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks[1:]:
                kb.value = value if kb.name == name else 0.0


def reset_pose():
    for pb in RIG.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)


def bone_world(name):
    return RIG.matrix_world @ RIG.data.bones[name].head_local


def rotate_world(bone, axis, deg):
    """Kemiği dünya ekseni etrafında döndürür (dinlenme pozuna göre)."""
    pb = RIG.pose.bones[bone]
    rest = RIG.data.bones[bone].matrix_local.to_3x3()
    import mathutils
    rw = mathutils.Matrix.Rotation(math.radians(deg), 3, axis)
    local = rest.inverted() @ rw @ rest
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (local.to_euler('XYZ').to_matrix() @ pb.rotation_euler.to_matrix()).to_euler('XYZ')


cam = R.setup_scene(samples=40, res=(480, 600))
head = bone_world(P + "Head")
eye = (bone_world(P + "LeftEye") + bone_world(P + "RightEye")) / 2
chest = bone_world(P + "Spine2")
show_lod("LOD0")
reset_pose()
set_shape(None)

# ---------------------------------------------------------------- tam görünümler (50 mm, göz hizası)
views = {"front": 0, "threequarter": 35, "side": 90}
for name, yaw in views.items():
    target = (0, chest.y, (eye.z + chest.z) / 2 - 0.08)
    R.aim_camera(cam, target, yaw, 1.75, height=eye.z, lens=50)
    R.render(os.path.join(OUT, "%s_%s.png" % (NAME, name)))
show_lod("LOD1")
R.aim_camera(cam, (0, chest.y, (eye.z + chest.z) / 2 - 0.08), 20, 1.75, height=eye.z, lens=50)
R.render(os.path.join(OUT, "%s_lod1.png" % NAME))
show_lod("LOD0")

# ---------------------------------------------------------------- yüz ızgaraları
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = (260, 300)
bpy.context.scene.cycles.samples = 28
face_t = (eye.x, eye.y, eye.z - 0.035)


def face_shot(path, yaw=0):
    R.aim_camera(cam, face_t, yaw, 0.62, height=eye.z - 0.01, lens=85)
    R.render(path)


face_shot(os.path.join(TMP, "neutral.png"))
for n in S.VISEMES + S.EXPRESSIONS:
    set_shape(n)
    face_shot(os.path.join(TMP, n + ".png"))
set_shape(None)

# ---------------------------------------------------------------- baş dönme / eğilme (çakışma kontrolü)
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = (300, 340)
poses = [("turn_left_30", [(P + "Neck", 'Z', 12), (P + "Head", 'Z', 18)], 145),
         ("turn_right_30", [(P + "Neck", 'Z', -12), (P + "Head", 'Z', -18)], -145),
         ("nod_down_15", [(P + "Neck", 'X', 6), (P + "Head", 'X', 9)], 120),
         ("tilt_back_10", [(P + "Neck", 'X', -4), (P + "Head", 'X', -6)], 120)]
for pname, rots, yaw in poses:
    reset_pose()
    for b, ax, d in rots:
        rotate_world(b, ax, d)
    bpy.context.view_layer.update()
    R.aim_camera(cam, (0, head.y + 0.05, head.z - 0.05), yaw, 0.9, height=head.z + 0.05, lens=60)
    R.render(os.path.join(TMP, pname + ".png"))
reset_pose()

# ---------------------------------------------------------------- bakış: göz kemikleri
for gname, (yaw_d, pitch_d) in (("gaze_student", (0, 0)), ("gaze_board", (25, -10))):
    reset_pose()
    for side in ("Left", "Right"):
        # izleyiciye göre sol = karakterin sağı = dünya -X; aşağı = +X ekseni etrafında pozitif
        rotate_world(P + side + "Eye", 'Z', -yaw_d)
        rotate_world(P + side + "Eye", 'X', -pitch_d)
    bpy.context.view_layer.update()
    R.aim_camera(cam, face_t, 0, 0.55, height=eye.z, lens=85)
    R.render(os.path.join(TMP, gname + ".png"))
reset_pose()

subprocess.check_call(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "compose_previews.py"),
                       NAME, TMP, OUT])
print("önizlemeler hazır:", OUT)
