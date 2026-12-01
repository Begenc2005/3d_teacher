"""Konuşma videosu kareleri: Blender'da baş-omuz kadrajı, vizemler + dinlenme gülümsemesi + göz kırpma.

blender -b Art/Variants/<X>/<Ad>/<Ad>.blend -P speech_video.py -- <male|female> <cues.json> <kare_klasörü> [fps]

cues.json: {"duration": sn, "visemes": [{"t","v"}...]}  (Tools/visemes/make_speech.py üretir)
Zamanlama Unity tarafıyla aynıdır:
- VisemeTimeline: tepe ağırlığı süreye göre %60–90, komşu vizemler sınırda 80 ms smoothstep geçiş.
- FaceMood: dinlenme gülümsemesi (%18) ve göz kısma (%7); konuşma açıklığına göre gülümseme kısılır.
- BlinkController benzeri: 2–5 sn aralıkla göz kırpma (kapanma 60 ms, bekleme 30 ms, açılma 120 ms).
Baş ve boyunda çok hafif nefes/salınım vardır (dinlenme katmanını taklit eder).
"""
import json
import math
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_utils as R  # noqa: E402
import teacher_spec as S  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
WHO, CUES, OUT = argv[0], argv[1], argv[2]
FPS = int(argv[3]) if len(argv) > 3 else 25
os.makedirs(OUT, exist_ok=True)
data = json.load(open(CUES))
DURATION = data["duration"]
cues = data["visemes"]

# ---------------------------------------------------------------- VisemeTimeline (C# ile aynı)
MIN_W, MAX_W, BLEND, SHORT, LONG = 0.6, 0.9, 0.08, 0.06, 0.20
times = [c["t"] for c in cues]
vis = ["viseme_" + c["v"] for c in cues]
n = len(times)


def dur(i):
    return times[i + 1] - times[i] if i + 1 < n else LONG


peaks = [MIN_W + (MAX_W - MIN_W) * min(1, max(0, (dur(i) - SHORT) / (LONG - SHORT))) for i in range(n)]
half = []
for i in range(n):
    lim = min(BLEND, dur(i))
    if i > 0:
        lim = min(lim, dur(i - 1))
    half.append(0.5 * max(0.0, lim))


def blend(t, k):
    h = half[k]
    if h <= 1e-5:
        return 1.0 if t >= times[k] else 0.0
    x = min(1, max(0, (t - (times[k] - h)) / (2 * h)))
    return x * x * (3 - 2 * x)


def sample(t):
    w = {}
    idx = max([i for i in range(n) if times[i] <= t], default=-1)
    if idx < 0:
        w[vis[0]] = blend(t, 0) * peaks[0]
        return w
    i = idx
    if t < times[i] + half[i]:
        a = blend(t, i)
        w[vis[i]] = w.get(vis[i], 0) + a * peaks[i]
        if i > 0:
            w[vis[i - 1]] = w.get(vis[i - 1], 0) + (1 - a) * peaks[i - 1]
        return w
    if i + 1 < n and t > times[i + 1] - half[i + 1]:
        a = blend(t, i + 1)
        w[vis[i + 1]] = w.get(vis[i + 1], 0) + a * peaks[i + 1]
        w[vis[i]] = w.get(vis[i], 0) + (1 - a) * peaks[i]
        return w
    w[vis[i]] = peaks[i]
    return w


# ---------------------------------------------------------------- sahne
for c in bpy.data.collections:
    for o in c.objects:
        if o.type == 'MESH':
            o.hide_render = c.name.endswith("LOD1")
rig = bpy.data.objects["Armature"]
P = S.BONE_PREFIX
eye = (rig.matrix_world @ rig.data.bones[P + "LeftEye"].head_local + rig.matrix_world @ rig.data.bones[P + "RightEye"].head_local) / 2
scene = bpy.context.scene
cam = R.setup_scene(samples=6, res=(1280, 720))
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.08
scene.cycles.max_bounces = 2
scene.cycles.diffuse_bounces = 1
scene.cycles.glossy_bounces = 1
scene.cycles.transmission_bounces = 1
scene.cycles.transparent_max_bounces = 4
scene.render.use_persistent_data = True
scene.render.fps = FPS
R.aim_camera(cam, (0, eye.y, eye.z - 0.06), 0, 1.15, height=eye.z, lens=50)
heads = [o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and not o.hide_render]

rng = random.Random(7)
blinks, tb = [], 0.6
while tb < DURATION:
    blinks.append(tb)
    tb += rng.uniform(2.0, 4.5)


def blink_w(t):
    for b in blinks:
        e = t - b
        if 0 <= e < 0.06:
            return e / 0.06
        if 0.06 <= e < 0.09:
            return 1.0
        if 0.09 <= e < 0.21:
            return 1 - (e - 0.09) / 0.12
    return 0.0


smile, squint = S.REST_FACE["mouthSmileLeft"], S.REST_FACE["eyeSquintLeft"]
cur_smile = smile
frames = int(math.ceil(DURATION * FPS))
for f in range(frames):
    t = f / FPS
    w = sample(t)
    w.pop("viseme_sil", None)
    openness = max(w.values(), default=0.0)
    # FaceMood: konuşurken gülümseme kısılır (çarpan 0.45, üst sınır 0.3)
    target = smile * (1 - 0.55 * openness)
    target = min(target, 0.3 + (1 - openness) * 0.7)
    cur_smile += (target - cur_smile) * (1 - math.exp(-(1 / FPS) / 0.18))
    w.update({"mouthSmileLeft": cur_smile, "mouthSmileRight": cur_smile,
              "eyeSquintLeft": squint, "eyeSquintRight": squint})
    b = blink_w(t)
    w["eyeBlinkLeft"] = w["eyeBlinkRight"] = b
    for o in heads:
        for kb in o.data.shape_keys.key_blocks[1:]:
            kb.value = min(1.0, w.get(kb.name, 0.0))
    # hafif nefes/salınım
    for bone, amp, freq, ph in ((P + "Head", 1.2, 0.23, 0.0), (P + "Neck", 0.6, 0.17, 1.3), (P + "Spine2", 0.4, 0.2, 2.1)):
        pb = rig.pose.bones[bone]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = (math.radians(amp * 0.6 * math.sin(2 * math.pi * freq * t + ph)),
                             0.0, math.radians(amp * math.sin(2 * math.pi * freq * 0.7 * t + ph)))
    scene.render.filepath = os.path.join(OUT, "f%04d.png" % f)
    bpy.ops.render.render(write_still=True)
print("kareler:", frames, OUT)
