"""Faz 5c: öğretmenlerin gerçek insan oranları (ölçü) ve baştan ayağa oran çizimi.

Dört adım (blender -b ... -P proportions.py -- <adım> ...):

  anatomy <out.json>                 A adımı .blend'i (build_a_assemble çıktısı; tam MakeHuman derisi, taban ağı
                                     köşe sıraları). Ayakta anatomik duruşta:
      boy            deri tepesi - taban
      baş yüksekliği tepe - menton (çene altı, orta hatta: pogonionun en çok 3,5 cm gerisinde en alçak nokta)
      baş genişliği  yüz-kafatası en geniş yatay ölçü, kulaklar hariç (kulak köşeleri: MPFB ears/*.target)
      biakromiyal    iki akromiyon (omuz ucu kemik noktası) arası: MakeHuman ölçü cetvelinde omuz uzaklığı
                     [7478 boyun dibi, 8274 omuz ucu]; 8274 üst kol uzunluğunun da başlangıcı (8274-10037).
                     Karşı taraf aynalı en yakın köşe.
      kalça (deri)   bacak üstü bölgesinde kollar hariç en geniş yatay ölçü
    Noktalar (akromiyon, tepe, menton) bağlı oldukları kemiğe göre yerel koordinatta da yazılır.
  final <anatomy.json> <out.json>    Son model (Art/Characters/<Ad>/<Ad>.blend), bağlama (dinlenme) pozunda:
      noktalar aynı kemiklerle taşınır (boy, baş yüksekliği, biakromiyal);
      bideltoid      kumaşlı omuz genişliği: akromiyonun 3 cm üstü - 8 cm altı arasındaki kumaş/deri köşelerinin
                     en dış yatay ölçüsü (deltoid bölgesi; daha aşağısı dinlenme açısıyla dışa açılan kol)
      kalça siluet   derinin en geniş kalça hizasında (±2 cm) kumaşın yatay ölçüsü, kollar hariç
      ayrıca idle klibinin 0. karesinde (telefonda görülen duruş) biakromiyal ve bideltoid (--idle <npz>).
  legs <out.npz> <z>                 A adımı .blend'inden z'nin altındaki bacak derisi (son modelde bacak yok:
                                     kadrajda görünmez) -> çizimde gri bacak
  render <legs.npz> <out.png>        Son model, bağlama pozu, önden ortografik (800x1600, 1,9 m); <out.png>.map
                                     piksel eşlemesini yazar. Ölçü çizgileri: Tools/ci/compose_faz5c.py.
"""
import gzip
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

P = S.BONE_PREFIX
ARGS = sys.argv[sys.argv.index("--") + 1:]

ACROMION = 8274    # MakeHuman taban ağı: omuz ucu (ölçü cetveli measure-shoulder-dist ve upperarm-length)
NECK_BASE = 7478


def _rig():
    return [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]


def _human_full():
    """A adımı insan ağı, yardımcı geometri maskesi kapalı (köşe sıraları taban ağıyla aynı), 'body' köşeleri."""
    h = bpy.data.objects["Human"]
    for md in h.modifiers:
        if md.type == 'MASK':
            md.show_viewport = False
    me = h.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    co = np.array([h.matrix_world @ v.co for v in me.vertices])
    gb = h.vertex_groups["body"].index
    body = np.array([any(g.group == gb for g in v.groups) for v in h.data.vertices])
    assert len(body) == len(co)
    return h, me, co, body


def _ear_verts():
    cands = [os.path.join(S.mpfb_data(), "targets", "ears"),
             os.path.expanduser("~/.config/blender/4.2/extensions/user_default/mpfb/data/targets/ears")]
    d = next(c for c in cands if os.path.isdir(c))
    ears = set()
    for f in os.listdir(d):
        if "scale-incr" in f or "scale-vert-incr" in f or "trans-up" in f:
            for line in gzip.open(os.path.join(d, f), "rt"):
                if line.strip() and not line.startswith("#"):
                    ears.add(int(line.split()[0]))
    return ears


def anatomy(out):
    h, me, co, body = _human_full()
    arm = _rig()
    pb = arm.pose.bones
    idx = np.arange(len(co))

    def joint(n):
        return np.array(arm.matrix_world @ pb[P + n].head)

    top_i = idx[body][np.argmax(co[body, 2])]
    top, sole = co[top_i], co[body, 2].min()
    a1 = co[ACROMION]
    a2 = co[idx[body][np.argmin(np.linalg.norm(co[body] - a1 * [-1, 1, 1], axis=1))]]
    left, right = (a1, a2) if a1[0] > 0 else (a2, a1)
    # menton: orta hat profilinde pogonionun (alt dudak altında en öndeki nokta) gerisinde en alçak nokta
    mid = co[body & (np.abs(co[:, 0]) < 0.0015)]
    jaw, eye = joint("Jaw"), joint("LeftEye")
    face = mid[(mid[:, 2] < jaw[2]) & (mid[:, 2] > jaw[2] - 0.12) & (mid[:, 2] < eye[2] - 0.09)]
    pog = face[np.argmin(face[:, 1])]
    chin = mid[(mid[:, 1] < pog[1] + 0.035) & (mid[:, 2] < pog[2] + 0.005) & (mid[:, 2] > pog[2] - 0.06)]
    menton = chin[np.argmin(chin[:, 2])]
    head = body & (co[:, 2] > menton[2]) & (np.abs(co[:, 1] - joint("Head")[1]) < 0.15)
    noear = head & ~np.isin(idx, list(_ear_verts()))
    hb, hbz = 0.0, 0.0
    for z in np.arange(menton[2], top[2], 0.005):
        s = noear & (np.abs(co[:, 2] - z) < 0.003)
        if s.sum() > 4:
            w = co[s, 0].max() - co[s, 0].min()
            if w > hb:
                hb, hbz = w, z
    gi = [g.index for g in h.vertex_groups if any(k in g.name for k in ("Arm", "Hand"))]
    armw = np.array([sum(g.weight for g in v.groups if g.group in gi) for v in h.data.vertices])
    up = joint("LeftUpLeg")
    hip, hipz = 0.0, 0.0
    for z in np.arange(up[2] - 0.15, up[2] + 0.05, 0.005):
        s = body & (armw < 0.2) & (np.abs(co[:, 2] - z) < 0.003)
        if s.sum() > 4:
            w = co[s, 0].max() - co[s, 0].min()
            if w > hip:
                hip, hipz = w, z

    def local(bone, p):
        return list((arm.matrix_world @ pb[P + bone].matrix).inverted() @ Vector(p))

    r = dict(stature=float(top[2] - sole), head_height=float(top[2] - menton[2]), head_breadth=float(hb),
             head_breadth_with_ears=float(co[head, 0].max() - co[head, 0].min()),
             biacromial=float(left[0] - right[0]), hip_skin=float(hip), hip_skin_z=float(hipz),
             arm_joint_dist=float(joint("LeftArm")[0] - joint("RightArm")[0]),
             local=dict(acromion_l=local("LeftShoulder", left), acromion_r=local("RightShoulder", right),
                        top=local("Head", top), menton=local("Head", menton),
                        breadth=local("Head", (0.0, float(joint("Head")[1]), float(hbz)))))
    r["stature_over_head"] = r["stature"] / r["head_height"]
    json.dump(r, open(out, "w"), indent=1)
    print("ANATOMİ boy %.3f, baş y %.3f (boy/baş %.2f), baş g %.3f (kulakla %.3f), biakromiyal %.3f, deri kalça %.3f"
          % (r["stature"], r["head_height"], r["stature_over_head"], hb, r["head_breadth_with_ears"],
             r["biacromial"], hip))


def _cloth_points(arm, evaluated=False):
    names = ("Outfit", "Body")
    pts, armw = [], []
    dg = bpy.context.evaluated_depsgraph_get() if evaluated else None
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.name not in names:
            continue
        gi = {g.index: g.name for g in o.vertex_groups}
        me = o.evaluated_get(dg).to_mesh() if evaluated else o.data
        pts += [np.array(o.matrix_world @ v.co) for v in me.vertices]
        armw += [sum(g.weight for g in v.groups if any(k in gi[g.group] for k in ("Arm", "Hand")))
                 for v in o.data.vertices]
    return np.array(pts), np.array(armw)


def _bideltoid(pts, az):
    s = (pts[:, 2] > az - 0.08) & (pts[:, 2] < az + 0.03)
    return float(pts[s, 0].max() - pts[s, 0].min()), float(pts[s, 2][np.argmax(np.abs(pts[s, 0]))])


def final(anat, out, idle=None):
    A = json.load(open(anat))
    L = A["local"]
    arm = _rig()

    def at(bone, p, posed=False):
        m = arm.pose.bones[P + bone].matrix if posed else arm.data.bones[P + bone].matrix_local
        return np.array(arm.matrix_world @ m @ Vector(p))

    al, ar = at("LeftShoulder", L["acromion_l"]), at("RightShoulder", L["acromion_r"])
    top, men = at("Head", L["top"]), at("Head", L["menton"])
    pts, armw = _cloth_points(arm)
    bd, bdz = _bideltoid(pts, al[2])
    hz = A["hip_skin_z"]
    s = (armw < 0.2) & (np.abs(pts[:, 2] - hz) < 0.02)
    hip = float(pts[s, 0].max() - pts[s, 0].min())
    r = dict(anatomy=A, stature=float(top[2]), head_height=float(top[2] - men[2]), head_breadth=A["head_breadth"],
             head_breadth_z=float(at("Head", L["breadth"])[2]), menton_z=float(men[2]),
             biacromial=float(al[0] - ar[0]), acromion_l=al.tolist(), acromion_r=ar.tolist(),
             bideltoid=bd, bideltoid_z=bdz, hip_sil=hip, hip_sil_z=hz)
    r["stature_over_head"] = r["stature"] / r["head_height"]
    r["bideltoid_over_head"] = bd / r["head_breadth"]
    r["hip_over_shoulder"] = hip / bd
    if idle:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "anim"))
        import anim_common as AC
        d = np.load(idle)
        AC.to_action(arm, [str(b) for b in d["bones"]], d["quats"].astype(float), "x")
        bpy.context.scene.frame_set(0)
        pal, par = at("LeftShoulder", L["acromion_l"], True), at("RightShoulder", L["acromion_r"], True)
        ip, _ = _cloth_points(arm, evaluated=True)
        r["idle_biacromial"] = float(pal[0] - par[0])
        r["idle_bideltoid"] = _bideltoid(ip, pal[2])[0]
    json.dump(r, open(out, "w"), indent=1)
    print("ORAN boy %.3f, baş y %.3f, boy/baş %.2f | baş g %.3f | biakromiyal %.3f | bideltoid %.3f, bideltoid/baş %.2f"
          " | kalça siluet %.3f, kalça/omuz %.2f | idle: biakromiyal %.3f, bideltoid %.3f"
          % (r["stature"], r["head_height"], r["stature_over_head"], r["head_breadth"], r["biacromial"], bd,
             r["bideltoid_over_head"], hip, r["hip_over_shoulder"], r.get("idle_biacromial", 0), r.get("idle_bideltoid", 0)))


def legs(out, zc):
    h, me, co, body = _human_full()
    faces = [list(p.vertices) for p in me.polygons if all(co[i, 2] < zc and body[i] for i in p.vertices)]
    used = sorted({i for f in faces for i in f})
    m = {o: n for n, o in enumerate(used)}
    tris = []
    for f in faces:
        g = [m[i] for i in f]
        tris += [[g[0], g[k], g[k + 1]] for k in range(1, len(g) - 1)]
    np.savez(out, v=co[used], f=np.array(tris))
    print("BACAK %d köşe, %d üçgen" % (len(used), len(tris)))


def render(legs_npz, out):
    scene = bpy.context.scene
    for o in bpy.data.objects:
        if o.type == 'MESH':
            o.hide_render = "LOD1" in o.name
    for m in bpy.data.materials:  # Unity gibi alfa kırpma (Cards): alfa > 0,5
        if m.use_nodes and "Cards" in m.name:
            nt = m.node_tree
            bsdf = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
            if bsdf.inputs["Alpha"].is_linked:
                src = bsdf.inputs["Alpha"].links[0].from_socket
                g = nt.nodes.new("ShaderNodeMath")
                g.operation = 'GREATER_THAN'
                g.inputs[1].default_value = 0.5
                nt.links.new(src, g.inputs[0])
                nt.links.new(g.outputs[0], bsdf.inputs["Alpha"])
    d = np.load(legs_npz)
    me = bpy.data.meshes.new("Legs")
    me.from_pydata(d["v"].tolist(), [], d["f"].tolist())
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("Legs", me)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new("Ghost")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.16, 0.17, 1)
    b.inputs["Roughness"].default_value = 0.8
    me.materials.append(mat)
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
    scene.eevee.taa_render_samples = 16
    scene.view_settings.view_transform = 'AgX'
    w = scene.world or bpy.data.worlds.new("W")
    scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.9, 0.9, 0.9, 1)
    bg.inputs[1].default_value = 0.6
    for n, rot, e in (("K", (1.2, 0, -0.35), 3.0), ("F", (1.3, 0, 0.6), 1.2)):
        li = bpy.data.lights.new(n, 'SUN')
        li.energy = e
        li.angle = 0.3
        lo = bpy.data.objects.new(n, li)
        scene.collection.objects.link(lo)
        lo.rotation_euler = rot
    W, H, CZ, SC = 800, 1600, 0.92, 1.9
    scene.render.resolution_x, scene.render.resolution_y = W, H
    cd = bpy.data.cameras.new("C")
    cd.type = 'ORTHO'
    cd.ortho_scale = SC
    cd.sensor_fit = 'VERTICAL'
    cam = bpy.data.objects.new("C", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (0, -5, CZ)
    cam.rotation_euler = (math.pi / 2, 0, 0)
    scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    open(out + ".map", "w").write("%d %d %f %f" % (W, H, CZ, SC))
    print("ÇİZİM", out)


if __name__ == "__main__":
    step = ARGS[0]
    if step == "anatomy":
        anatomy(ARGS[1])
    elif step == "final":
        final(ARGS[1], ARGS[2], ARGS[ARGS.index("--idle") + 1] if "--idle" in ARGS else None)
    elif step == "legs":
        legs(ARGS[1], float(ARGS[2]))
    elif step == "render":
        render(ARGS[1], ARGS[2])
    else:
        raise SystemExit("adım: anatomy | final | legs | render")
