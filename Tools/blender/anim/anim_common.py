"""Klip verisi yardımcıları (Blender içinde): .npz (bones, quats[kare, kemik, 4]) <-> eylem (Action)."""
import numpy as np
import bpy

import apose

P = "mixamorig:"


def load(path):
    d = np.load(path)
    return [str(b) for b in d["bones"]], d["quats"].astype(np.float64)


def to_action(rig, bones, quats, name, frame_start=0):
    """Her kemiğe rotation_quaternion eğrileri (doğrusal ara değer; klipler zaten her karede örneklenmiş).
    Klipler A-poz dinlenmesine göredir; iskelet doğal dinlenme pozundaysa (Faz 4) apose.to_current ile çevrilir."""
    quats = apose.to_current(rig, bones, quats)
    act = bpy.data.actions.get(name)
    if act:
        bpy.data.actions.remove(act)
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    n = quats.shape[0]
    frames = np.arange(n, dtype=np.float64) + frame_start
    for bi, b in enumerate(bones):
        if b not in rig.pose.bones:
            continue
        pb = rig.pose.bones[b]
        pb.rotation_mode = 'QUATERNION'
        dp = 'pose.bones["%s"].rotation_quaternion' % b
        for c in range(4):
            fc = act.fcurves.new(dp, index=c, action_group=b)
            fc.keyframe_points.add(n)
            co = np.empty(2 * n)
            co[0::2] = frames
            co[1::2] = quats[:, bi, c]
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", [0] * n)  # CONSTANT -> sonra LINEAR
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
    if rig.animation_data is None:
        rig.animation_data_create()
    rig.animation_data.action = act
    for pb in rig.pose.bones:
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    return act


def sample_world(rig, names, frames):
    """Her karede kemik başlarının dünya konumları -> [kare, kemik, 3]."""
    scene = bpy.context.scene
    out = np.zeros((len(frames), len(names), 3))
    for i, f in enumerate(frames):
        scene.frame_set(int(f))
        mw = rig.matrix_world
        for j, n in enumerate(names):
            out[i, j] = mw @ rig.pose.bones[n].head
    return out
