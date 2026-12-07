"""Jest kliplerinde çakışma denetimi (sayısal), LOD0 ağlarıyla.

blender -b <öğretmen>.blend -P Tools/blender/anim/check_clips.py -- <klip_dir> [--step N] [--strict] [--verbose] [klip ...]

Her klibin her N'inci karesinde:
  kol->gövde  ön kol/el/parmak köşesi gövde yüzeyinin (kıyafet + deri; kravat ve başörtüsü dahil) 3 mm'den
              fazla içinde mi (en yakın dışa bakan yüzey noktası ve normali ile işaretli uzaklık, 4 cm'ye kadar)
  örtü->kol   (yalnız kadın) başörtüsü köşesi kol/el yüzeyine 5 mm'den yakın mı
--strict: herhangi bir karede sayı > 0 ise çıkış kodu 1.
"""
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import anim_common as A  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CLIP_DIR = argv[0]
STEP, STRICT, VERBOSE, ONLY = 2, False, False, []
i = 1
while i < len(argv):
    if argv[i] == "--step":
        STEP = int(argv[i + 1]); i += 2
    elif argv[i] == "--strict":
        STRICT = True; i += 1
    elif argv[i] == "--verbose":
        VERBOSE = True; i += 1
    else:
        ONLY.append(argv[i]); i += 1

RIG = bpy.data.objects["Armature"]
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
P = "mixamorig:"
ARM_KEYS = ("ForeArm", "Hand")
TORSO_KEYS = ("Spine", "Hips", "Neck", "Scarf", "Head")


def lod0_meshes():
    out = []
    for c in bpy.data.collections:
        if c.name.endswith("LOD0"):
            out += [o for o in c.objects if o.type == 'MESH']
    return out


MESHES = [o for o in lod0_meshes() if o.name.split(".")[0] in ("Body", "Outfit", "Headscarf")]


def dominant_groups(o):
    names = {g.index: g.name for g in o.vertex_groups}
    dom = []
    for v in o.data.vertices:
        best, bw = None, 0.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = names.get(g.group), g.weight
        dom.append(best or "")
    return dom


DOM = {o.name: dominant_groups(o) for o in MESHES}


def classify(o):
    """köşe sınıfları: 'arm', 'torso', 'scarf' ya da ''."""
    cls = []
    is_scarf = o.name.startswith("Headscarf")
    for g in DOM[o.name]:
        s = g[len(P):] if g.startswith(P) else g
        if is_scarf:
            cls.append("scarf")
        elif any(s.startswith(side + k) for side in ("Left", "Right") for k in ARM_KEYS):
            cls.append("arm")
        elif any(s.startswith(k) for k in TORSO_KEYS):
            cls.append("torso")
        else:
            cls.append("")
    return cls


CLS = {o.name: classify(o) for o in MESHES}


def snapshot():
    dg = bpy.context.evaluated_depsgraph_get()
    parts = {"arm": [], "torso_bm": [], "scarf": []}
    torso = bmesh.new()
    arm_bm = bmesh.new()
    for o in MESHES:
        m = o.evaluated_get(dg).to_mesh()
        co = np.empty(len(m.vertices) * 3)
        m.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world)
        co = co @ mw[:3, :3].T + mw[:3, 3]
        cls = CLS[o.name]
        if len(cls) != len(co):      # değiştiriciler köşe sayısını değiştirmişse sınıflar geçersiz
            o.evaluated_get(dg).to_mesh_clear()
            continue
        cls = np.array(cls)
        parts["arm"].append(co[cls == "arm"])
        parts["scarf"].append(co[cls == "scarf"])
        # yüzeyler: gövde (kol köşesi içermeyen yüzler), kol (yalnız kol köşeli yüzler)
        for poly in m.polygons:
            vs = list(poly.vertices)
            c = cls[vs]
            if np.all(c == "arm"):
                tgt = arm_bm
            elif not np.any(c == "arm") and not np.all(c == ""):
                tgt = torso
            else:
                continue
            tgt.faces.new([tgt.verts.new(co[v]) for v in vs])
        o.evaluated_get(dg).to_mesh_clear()
    torso.normal_update()
    arm_bm.normal_update()
    return (np.concatenate(parts["arm"]), BVHTree.FromBMesh(torso), np.concatenate(parts["scarf"]),
            BVHTree.FromBMesh(arm_bm))


def check_frame():
    arm, tbvh, scarf, abvh = snapshot()
    inside = 0
    worst = 0.0
    for p in arm:
        hit = tbvh.find_nearest(p, 0.04)
        if hit[0] is None:
            continue
        loc, nrm, _, dist = hit
        loc, nrm = np.array(loc), np.array(nrm)
        # yalnız dışa bakan yüzeyler (yaka/cep iç yüzleri yanlış alarm vermesin): gövde ekseninden uzaklaşan normal
        out = loc - np.array((0.0, 0.0, loc[2]))
        if nrm.dot(out) <= 0.0:
            continue
        sd = (p - loc).dot(nrm)
        if sd < -0.003:
            inside += 1
            worst = max(worst, -sd)
    near = 0
    for p in scarf:
        hit = abvh.find_nearest(p, 0.005)
        if hit[0] is not None:
            near += 1
    return inside, worst, near


bad = 0
names = sorted(f[:-4] for f in os.listdir(CLIP_DIR) if f.endswith(".npz"))
for clip in names:
    if ONLY and clip not in ONLY:
        continue
    bones, quats = A.load(os.path.join(CLIP_DIR, clip + ".npz"))
    A.to_action(RIG, bones, quats, "chk_" + clip)
    tot_in, tot_near, worst, wf = 0, 0, 0.0, -1
    for f in range(0, quats.shape[0], STEP):
        bpy.context.scene.frame_set(f)
        n_in, w, n_near = check_frame()
        tot_in += n_in
        if VERBOSE and (n_in or n_near):
            print("  kare %3d  kol->gövde %4d (%.1f mm)  örtü->kol %d" % (f, n_in, w * 1000, n_near))
        tot_near += n_near
        if w > worst:
            worst, wf = w, f
    print("ÇAKIŞMA %-14s %-13s kol->gövde %4d köşe (en derin %.1f mm, kare %d)  örtü->kol %d" %
          (NAME, clip, tot_in, worst * 1000, wf, tot_near))
    bad += tot_in + tot_near
if STRICT and bad:
    sys.exit(1)
