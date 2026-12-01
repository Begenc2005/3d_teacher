"""Önizleme render'ları (Cycles CPU, başsız) -> docs/previews/<A|B>/*.png

blender -b Art/Variants/<A|B>/<Ad>/<Ad>.blend -P previews.py -- <male|female>   (TEACHER_STYLE ile)

Üretilen görseller (her biri tek, sıkıştırılmış PNG):
  <Ad>_views.png            önden / yarım profil / yandan; üst satır nötr, alt satır dinlenme gülümsemesi (50 mm)
  <Ad>_visemes_100.png      15 vizem %100
  <Ad>_visemes_70.png       15 vizem %70 (uygulamanın gerçek kullanımı)
  <Ad>_visemes_smile70.png  dinlenme gülümsemesi + her vizem %70 (karışım kontrolü)
  <Ad>_expressions.png      13 mimik %100
  <Ad>_poses.png            baş ±30°, öne/arkaya eğilme, kol kaldırma + baş dönme (başörtüsü çakışma kontrolü)
  <Ad>_gaze.png             göz kemikleri: öğrenci (0°) / tahta (sol-aşağı 25°)
  <Ad>_lod1.png             LOD1 önden, dinlenme gülümsemesi
"""
import math
import os
import subprocess
import sys

import bpy
import mathutils

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_utils as R  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO = argv[0]
NAME = S.CHARACTERS[WHO]["unity_name"]
OUT = S.previews_dir()
TMP = os.path.join(os.environ.get("WORK", "/tmp/teacher_build"), "previews", S.STYLES[S.STYLE]["code"], NAME)
os.makedirs(OUT, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

RIG = bpy.data.objects["Armature"]
P = S.BONE_PREFIX


def show_lod(lod):
    for c in bpy.data.collections:
        for o in c.objects:
            if o.type == 'MESH':
                o.hide_render = not c.name.endswith(lod)


def set_shapes(weights):
    for o in bpy.data.objects:
        if o.type == 'MESH' and o.data.shape_keys:
            for kb in o.data.shape_keys.key_blocks[1:]:
                kb.value = weights.get(kb.name, 0.0)


def reset_pose():
    for pb in RIG.pose.bones:
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)


def bone_world(name):
    return RIG.matrix_world @ RIG.data.bones[name].head_local


def rotate_world(bone, axis, deg):
    """Kemiği dünya ekseni etrafında döndürür (dinlenme pozuna göre, birikimli)."""
    pb = RIG.pose.bones[bone]
    rest = RIG.data.bones[bone].matrix_local.to_3x3()
    rw = mathutils.Matrix.Rotation(math.radians(deg), 3, axis)
    local = rest.inverted() @ rw @ rest
    pb.rotation_mode = 'XYZ'
    pb.rotation_euler = (local @ pb.rotation_euler.to_matrix()).to_euler('XYZ')


def shot(path):
    R.render(os.path.join(TMP, path + ".png"))


cam = R.setup_scene(samples=32, res=(420, 520))
head = bone_world(P + "Head")
eye = (bone_world(P + "LeftEye") + bone_world(P + "RightEye")) / 2
chest = bone_world(P + "Spine2")
show_lod("LOD0")
reset_pose()
REST = dict(S.REST_FACE)

# ---------------------------------------------------------------- tam görünümler (50 mm, göz hizası)
views = {"front": 0, "threequarter": 35, "side": 90}
target = (0, chest.y, (eye.z + chest.z) / 2 - 0.08)
for mood, w in (("neutral", {}), ("rest", REST)):
    set_shapes(w)
    for name, yaw in views.items():
        R.aim_camera(cam, target, yaw, 1.75, height=eye.z, lens=50)
        shot("view_%s_%s" % (mood, name))
show_lod("LOD1")
set_shapes(REST)
R.aim_camera(cam, target, 20, 1.75, height=eye.z, lens=50)
R.render(os.path.join(OUT, "%s_lod1.png" % NAME))
show_lod("LOD0")

# ---------------------------------------------------------------- yüz ızgaraları
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = (240, 270)
bpy.context.scene.cycles.samples = 24
face_t = (eye.x, eye.y, eye.z - 0.035)


def face_shot(path, yaw=0):
    R.aim_camera(cam, face_t, yaw, 0.60, height=eye.z - 0.01, lens=85)
    shot(path)


set_shapes({})
face_shot("neutral")
set_shapes(REST)
face_shot("rest")
for n in S.VISEMES:
    for val in (1.0, 0.7):
        set_shapes({n: val})
        face_shot("%s_%d" % (n, int(val * 100)))
    w = dict(REST)
    w[n] = 0.7
    set_shapes(w)
    face_shot("%s_smile70" % n)
for n in S.EXPRESSIONS:
    set_shapes({n: 1.0})
    face_shot("%s_100" % n)
set_shapes(REST)

# ---------------------------------------------------------------- baş dönme / eğilme / kol (çakışma kontrolü)
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = (300, 340)
poses = [("turn_left_30", [(P + "Neck", 'Z', 12), (P + "Head", 'Z', 18)], 145, 0.9),
         ("turn_right_30", [(P + "Neck", 'Z', -12), (P + "Head", 'Z', -18)], -145, 0.9),
         ("nod_down_15", [(P + "Neck", 'X', 6), (P + "Head", 'X', 9)], 120, 0.9),
         ("tilt_back_10", [(P + "Neck", 'X', -4), (P + "Head", 'X', -6)], 120, 0.9),
         # point_board benzeri: sağ kol öne-yukarı, gövde ve baş tahtaya (izleyiciye göre sol) döner
         ("arm_point_turn", [(P + "RightArm", 'Y', -55), (P + "RightArm", 'X', -35),
                             (P + "Spine2", 'Z', -10), (P + "Neck", 'Z', -10), (P + "Head", 'Z', -15)], -150, 1.3),
         # greet benzeri: sağ el göğse, baş hafif öne eğik
         ("hand_chest_nod", [(P + "RightArm", 'Y', -60), (P + "RightForeArm", 'Z', -95),
                             (P + "Neck", 'X', 6), (P + "Head", 'X', 8)], 160, 1.3)]
for pname, rots, yaw, dist in poses:
    reset_pose()
    for b, ax, d in rots:
        rotate_world(b, ax, d)
    bpy.context.view_layer.update()
    R.aim_camera(cam, (0, head.y + 0.05, head.z - 0.12), yaw, dist, height=head.z + 0.02, lens=50)
    shot(pname)
reset_pose()

# ---------------------------------------------------------------- bakış: göz kemikleri
bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = (300, 220)
for gname, (yaw_d, pitch_d) in (("gaze_student", (0, 0)), ("gaze_board", (25, -10))):
    reset_pose()
    for side in ("Left", "Right"):
        # izleyiciye göre sol = karakterin sağı = dünya -X; aşağı = +X ekseni etrafında pozitif
        rotate_world(P + side + "Eye", 'Z', -yaw_d)
        rotate_world(P + side + "Eye", 'X', -pitch_d)
    bpy.context.view_layer.update()
    R.aim_camera(cam, (eye.x, eye.y, eye.z - 0.01), 0, 0.45, height=eye.z, lens=85)
    shot(gname)
reset_pose()

subprocess.check_call(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "compose_previews.py"),
                       NAME, TMP, OUT, S.STYLES[S.STYLE]["code"]])
print("önizlemeler hazır:", OUT)
