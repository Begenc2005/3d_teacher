"""Jest kliplerinin önizlemesi (EEVEE, sanal ekran): her klip için kareler -> <çıktı>/<Ad>/<klip>/####.png

xvfb-run -a blender -b <öğretmen>.blend -P Tools/blender/anim/preview_clips.py -- <klip_dir> <çıktı_dir> [--step N] [--size WxH] [klip ...]

Kamera Unity'deki öğretmen kamerası gibidir (framing.py = TeacherFraming.cs): göz hizası, 27°, telefon
uzaklığı; en/boy tablet genişliğini de kapsar. compose_faz2.py iki pencereyi bunun üstüne çizer.
Klipteki dinlenme yüzü (hafif gülümseme) + greet/praise gülümsemesi uygulanır; vizem/göz kırpma yok.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import anim_common as A  # noqa: E402
import framing as FR  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CLIP_DIR, OUT = argv[0], argv[1]
STEP, SIZE, ONLY = 1, (360, 0), []
i = 2
while i < len(argv):
    if argv[i] == "--step":
        STEP = int(argv[i + 1]); i += 2
    elif argv[i] == "--size":
        SIZE = tuple(int(v) for v in argv[i + 1].split("x")); i += 2
    else:
        ONLY.append(argv[i]); i += 1

NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
RIG = bpy.data.objects["Armature"]
scene = bpy.context.scene

for c in bpy.data.collections:
    for o in c.objects:
        if o.type == 'MESH':
            o.hide_render = not c.name.endswith("LOD0")

scene.render.engine = 'BLENDER_EEVEE_NEXT'
scene.eevee.taa_render_samples = 4
scene.render.resolution_x, scene.render.resolution_y = SIZE
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.fps = 30
scene.view_settings.view_transform = 'AgX'
world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.62, 0.62, 0.63, 1.0)
bg.inputs[1].default_value = 0.5


def sun(name, rot, energy, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy, ld.color, ld.angle = energy, color, 0.2
    ld.use_shadow = False   # 4 örnekle gölge haritası kareden kareye titriyor
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.rotation_euler = rot


# hızlı ışık (≈0,7 s/kare): anahtar güneş sol üstten, zayıf dolgu sağdan, arkadan kenar
sun("PV_Key", (0.95, 0.0, -0.45), 3.2, (1.0, 0.97, 0.93))
sun("PV_Fill", (1.2, 0.0, 0.9), 1.0, (0.95, 0.97, 1.0))
sun("PV_Rim", (-1.1, 0.0, 2.8), 1.2)

# kamera: telefon kamerası (framing.py), tablet genişliğini de kapsayan en/boy; pencereler compose_faz2'de çizilir
SIZE = (SIZE[0], int(round(SIZE[0] / FR.PREVIEW_ASPECT)))
scene.render.resolution_x, scene.render.resolution_y = SIZE
cam_d = bpy.data.cameras.new("PV_Cam")
cam = bpy.data.objects.new("PV_Cam", cam_d)
scene.collection.objects.link(cam)
scene.camera = cam
_pos, _tgt = FR.camera(FR.PREVIEW_CAM)
cam.location = _pos
cam.rotation_euler = (Vector(_tgt) - Vector(_pos)).to_track_quat('-Z', 'Y').to_euler()
cam_d.sensor_fit = 'VERTICAL'
cam_d.angle_y = math.radians(FR.VFOV)
cam_d.clip_start = 0.05
# Faz 7c: denetim görünümü: PV_CAM="x,y,z,hx,hy,hz,fov" (Blender uzayı) kamerayı değiştirir; PV_BOARD=1 tahtayı
# (clips_spec.BOARD) yeşil kutu olarak ekler
if os.environ.get("PV_CAM"):
    _v = [float(x) for x in os.environ["PV_CAM"].split(",")]
    cam.location = Vector(_v[:3])
    cam.rotation_euler = (Vector(_v[3:6]) - Vector(_v[:3])).to_track_quat('-Z', 'Y').to_euler()
    cam_d.angle_y = math.radians(_v[6])
if os.environ.get("PV_BOARD"):
    import clips_spec as CS  # noqa: E402
    _b = CS.BOARD
    bpy.ops.mesh.primitive_cube_add(location=((_b["x0"] + _b["x1"]) / 2, _b["y"] + _b["depth"] / 2, (_b["z0"] + _b["z1"]) / 2))
    _o = bpy.context.active_object
    _o.scale = ((_b["x1"] - _b["x0"]) / 2, _b["depth"] / 2, (_b["z1"] - _b["z0"]) / 2)
    _m = bpy.data.materials.new("PV_Board")
    _m.diffuse_color = (0.13, 0.3, 0.22, 1)
    _m.use_nodes = True
    _m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (0.13, 0.3, 0.22, 1)
    _o.data.materials.append(_m)

REST = getattr(S, "REST_FACE", {})


def shape_objects():
    return [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and not o.hide_render]


names = sorted(f[:-4] for f in os.listdir(CLIP_DIR) if f.endswith(".npz"))
for clip in names:
    if ONLY and clip not in ONLY:
        continue
    d = np.load(os.path.join(CLIP_DIR, clip + ".npz"))
    bones = [str(b) for b in d["bones"]]
    quats = d["quats"].astype(np.float64)
    smile = d["smile"]
    A.to_action(RIG, bones, quats, "pv_" + clip)
    od = os.path.join(OUT, NAME, clip)
    os.makedirs(od, exist_ok=True)
    for f in range(0, quats.shape[0], STEP):
        scene.frame_set(f)
        for o in shape_objects():
            for kb in o.data.shape_keys.key_blocks[1:]:
                v = REST.get(kb.name, 0.0)
                if kb.name in ("mouthSmileLeft", "mouthSmileRight"):
                    v = max(v, float(smile[f]))
                if kb.name in ("eyeSquintLeft", "eyeSquintRight"):
                    v = max(v, 0.25 * float(smile[f]))
                kb.value = v
        scene.render.filepath = os.path.join(od, "%04d.png" % f)
        bpy.ops.render.render(write_still=True)
    print("ÖNİZLEME", NAME, clip, quats.shape[0])
