"""Faz 5c: karaktere özgü klip koruması (kadın klip seti, export_clips.py'den önce).

blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/char_guard.py -- \
    <klip_dir> <çıktı_dir> [klip ...]

Ortak klipler (build_clips.py) iki öğretmen için üretilir; kadın kendi iskeletiyle dışa aktarılan klipleri oynatınca
(Assets/Animations/TeacherFemale) Unity'deki poz Blender'daki kadın pozuyla aynıdır, iki fark dışında:

1. Avuç ("garson tepsisi", TeacherPalmTests): kemik başına aynı yerel dönüşler kadının farklı dinlenme pozunda eli
   başka açıya getirir (talk_3 sol el 75°). Kadının avuç normaliyle (clips_spec.PALM_NF) ölçülür; karın hizasında,
   öbür elden ayrı ve clips_spec.PALM_GUARD sınırının üstündeyse ön kol + el kendi ekseni çevresinde içe döner
   (build_clips.palm_guard ile aynı kural, zamanda genişletilip yumuşatılır).
2. Ön kol bükümü (TeacherPenetrationTests): Unity Humanoid ön kolun yuvarlanmasını ve elin bükümünü tek "Forearm
   Twist" kasında toplar ve avatarın foreArmTwist payıyla ön kol ile el arasında yeniden dağıtır; kemik konumları
   ve el yönü aynı kalır, ama ön kol ağı kendi ekseni çevresinde Blender'dakinden farklı döner (point_board'da
   kadın sağ ön kolu göğse 12 mm). Kesin dağılım avatarın iç çerçevelerine bağlı olduğundan burada bir zarf
   ölçülür: ön kol bükümüne (ön kol + el toplamının yarısına) k = 0 (Blender), 0,5, 1 oranında geçilir ve en derin
   içe geçme alınır. TARGET'tan derinse üst kol omuz çevresinde döner (köşe yüzey normali yönünde dışarı);
   düzeltme zamanda genişletilip yumuşatılır, sonra yeniden ölçülür.

Çıktı: <çıktı_dir>/<klip>.npz (diğer alanlar aynen) ve rapor satırları (KORUMA ...). Erkek klipleri değişmez.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import apose  # noqa: E402
import clips_spec as C  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
CLIP_DIR, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1])
ONLY = argv[2:]
os.makedirs(OUT, exist_ok=True)

P = "mixamorig:"
SIDES = ("Left", "Right")
RIG = bpy.data.objects["Armature"]
NAME = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
WHO = "female" if "Female" in NAME else "male"
KS = tuple(float(k) for k in os.environ.get("GUARD_KS", "0,0.5,1").split(","))
TARGET = float(os.environ.get("GUARD_TARGET", "0.0015"))   # zarfın en derin içe geçmesi (m); Unity eşiği 5 mm
ARM_KEYS = ("ForeArm", "Hand")
TORSO_KEYS = ("Spine", "Hips", "Neck", "Scarf", "Head")
CORR = apose.correction(RIG) or {}


# ------------------------------------------------------------------ ağlar (check_clips.py ile aynı ölçü)
def _meshes():
    out = []
    for c in bpy.data.collections:
        if c.name.endswith("LOD0"):
            out += [o for o in c.objects if o.type == 'MESH' and o.name.split(".")[0] in ("Body", "Outfit", "Headscarf")]
    return out


MESHES = _meshes()


def _classes(o):
    names = {g.index: g.name for g in o.vertex_groups}
    out = []
    for v in o.data.vertices:
        best, bw = "", 0.0
        for g in v.groups:
            if g.weight > bw:
                best, bw = names.get(g.group, ""), g.weight
        s = best[len(P):] if best.startswith(P) else best
        k = ""
        for side in SIDES:
            if any(s.startswith(side + a) for a in ARM_KEYS):
                k = side
        if not k and any(s.startswith(t) for t in TORSO_KEYS):
            k = "T"
        out.append(k)
    return np.array(out)


CLS = {o.name: _classes(o) for o in MESHES}


def depth_per_side():
    """Taraf başına en derin içe geçme (m), köşe ve yüzey normali (check_clips.py: dışa bakan yüzeyler)."""
    dg = bpy.context.evaluated_depsgraph_get()
    torso = bmesh.new()
    arm = {s: [] for s in SIDES}
    for o in MESHES:
        m = o.evaluated_get(dg).to_mesh()
        co = np.empty(len(m.vertices) * 3)
        m.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(o.matrix_world)
        co = co @ mw[:3, :3].T + mw[:3, 3]
        cls = CLS[o.name]
        if len(cls) != len(co):
            o.evaluated_get(dg).to_mesh_clear()
            continue
        for s in SIDES:
            arm[s].append(co[cls == s])
        for poly in m.polygons:
            vs = list(poly.vertices)
            c = cls[vs]
            if np.any((c == "Left") | (c == "Right")) or np.all(c == ""):
                continue
            torso.faces.new([torso.verts.new(co[v]) for v in vs])
        o.evaluated_get(dg).to_mesh_clear()
    torso.normal_update()
    bvh = BVHTree.FromBMesh(torso)
    torso.free()
    out = {}
    for s in SIDES:
        best = (0.0, None, None)
        for p in np.concatenate(arm[s]):
            hit = bvh.find_nearest(p, 0.04)
            if hit[0] is None:
                continue
            loc, nrm = np.array(hit[0]), np.array(hit[1])
            if nrm.dot(loc - np.array((0.0, 0.0, loc[2]))) <= 0.0:
                continue
            d = -(p - loc).dot(nrm)
            if d > best[0]:
                best = (d, Vector(p), Vector(nrm))
        out[s] = best
    return out


# ------------------------------------------------------------------ poz
def set_pose(bones, q):
    for i, b in enumerate(bones):
        pb = RIG.pose.bones.get(b)
        if pb is not None:
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = Quaternion(q[i])
            pb.location = (0, 0, 0)
    bpy.context.view_layer.update()


def get_pose(bones):
    return np.array([tuple(RIG.pose.bones[b].rotation_quaternion) if b in RIG.pose.bones else (1, 0, 0, 0)
                     for b in bones])


def head(name):
    return RIG.matrix_world @ RIG.pose.bones[name].head


def rotate_world(name, R):
    """Kemiği dünya dönüşü R ile başı çevresinde döndürür (çocuklar birlikte)."""
    pb = RIG.pose.bones[name]
    mw = RIG.matrix_world
    M = mw @ pb.matrix
    h = M.translation.copy()
    M2 = Matrix.Translation(h) @ R.to_4x4() @ Matrix.Translation(-h) @ M
    pb.matrix = mw.inverted() @ M2
    bpy.context.view_layer.update()


def twist_y(q):
    return math.degrees(2.0 * math.atan2(q.y, q.w))


def unity_twist(k):
    """Ön kol bükümünün k oranı kadar Unity dağılımına (ön kol = toplamın yarısı) geçilir; el yönü aynı kalır."""
    for s in SIDES:
        fb, hb = RIG.pose.bones[P + s + "ForeArm"], RIG.pose.bones[P + s + "Hand"]
        r, t = twist_y(fb.rotation_quaternion), twist_y(hb.rotation_quaternion)
        a = math.radians(k * (0.5 * (t + r) - r))
        fb.rotation_quaternion = fb.rotation_quaternion @ Quaternion((0, 1, 0), a)
        hb.rotation_quaternion = Quaternion((0, 1, 0), -a) @ hb.rotation_quaternion
    bpy.context.view_layer.update()


def envelope(bones, q):
    """Taraf başına KS zarfında en derin içe geçme: (derinlik, köşe, normal), k=0 pozunda."""
    worst = {s: (0.0, None, None) for s in SIDES}
    for k in KS:
        set_pose(bones, q)
        if k:
            unity_twist(k)
        for s, v in depth_per_side().items():
            if v[0] > worst[s][0]:
                worst[s] = v
    set_pose(bones, q)
    return worst


# ------------------------------------------------------------------ avuç (build_clips.palm_frame/palm_excess)
def palm_frame(side):
    wr, ix = head(P + side + "Hand"), head(P + side + "HandIndex1")
    md, pk = head(P + side + "HandMiddle1"), head(P + side + "HandPinky1")
    f = (md - wr).normalized()
    a = ix - pk
    a = (a - f * a.dot(f)).normalized()
    return f, a, f.cross(a), (wr + md) * 0.5


def palm_elevation(side):
    f, a, u, _ = palm_frame(side)
    x, y, z = C.PALM_NF[WHO][side]
    n = (f * x + a * y + u * z).normalized()
    return math.degrees(math.asin(max(-1.0, min(1.0, n.z))))


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def palm_excess(side, other):
    g = C.PALM_GUARD
    _, _, _, c = palm_frame(side)
    _, _, _, oc = palm_frame(other)
    hz, sz = head(P + "Hips").z, head(P + "Spine2").z
    band = _smooth((c.z - (hz - 0.08)) / 0.03) * _smooth(((sz + 0.03) - c.z) / 0.03)
    # test ölçütü sert (> 10 cm): eller tam sınırda (talk_3 sonu, 10,1-10,7 cm) yaklaşırken de korunsun
    apart = _smooth(((c - oc).length - (g["apart"] - 0.012)) / 0.01)
    return max(0.0, palm_elevation(side) - g["max_deg"]) * band * apart


KER = np.exp(-0.5 * (np.arange(-7, 8) / 2.5) ** 2)
KER /= KER.sum()


def widen_smooth(x, half=5):
    N = len(x)
    wide = np.array([x[max(0, i - half):i + half + 1].max() for i in range(N)])
    return np.convolve(np.pad(wide, 7, mode="edge"), KER, mode="valid")


def palm_pass(bones, Q):
    N = len(Q)
    pairs = (("Left", "Right"), ("Right", "Left"))
    ex = {s: np.zeros(N) for s, _ in pairs}
    for i in range(N):
        set_pose(bones, Q[i])
        for s, o in pairs:
            ex[s][i] = palm_excess(s, o)
    rep = []
    for s, o in pairs:
        if ex[s].max() < 0.2:
            continue
        need = widen_smooth(ex[s])
        fa, hd = P + s + "ForeArm", P + s + "Hand"
        left = 0.0
        for i in range(N):
            ang = float(need[i])
            set_pose(bones, Q[i])
            for _ in range(6):
                if ang < 0.05:
                    break
                axis = (head(hd) - head(fa)).normalized()
                base = get_pose(bones)
                best = None
                for sg in (1.0, -1.0):
                    set_pose(bones, base)
                    Rh = Matrix.Rotation(math.radians(sg * ang * 0.5), 3, axis)
                    rotate_world(fa, Rh)
                    rotate_world(hd, Rh)
                    el = palm_elevation(s)
                    if best is None or el < best[0]:
                        best = (el, get_pose(bones))
                set_pose(bones, best[1])
                ang = palm_excess(s, o)
            Q[i] = get_pose(bones)
            left = max(left, palm_excess(s, o))
        rep.append("%s avuç en çok %.0f° düzeltme, kalan %.1f°" % (s[0], ex[s].max(), left))
    return rep


def tray_seconds(bones, Q):
    """Unity TeacherPalmTests ölçütü (hareketsizlik hariç, daha sıkı): > 60°, karın hizası (kalça - 5 cm ..
    Spine2 + 3 cm), öbür elden > 10 cm; taraf başına en uzun kesintisiz süre (sn) ve en büyük açı."""
    out = {}
    for s, o in (("Left", "Right"), ("Right", "Left")):
        run = best = 0
        top = -90.0
        for i in range(len(Q)):
            set_pose(bones, Q[i])
            el = palm_elevation(s)
            _, _, _, c = palm_frame(s)
            _, _, _, oc = palm_frame(o)
            band = head(P + "Hips").z - 0.05 <= c.z <= head(P + "Spine2").z + 0.03
            bad = el > 60.0 and band and (c - oc).length > C.PALM_GUARD["apart"]
            if band and (c - oc).length > C.PALM_GUARD["apart"]:
                top = max(top, el)
            run = run + 1 if bad else 0
            best = max(best, run)
        out[s] = (best / C.FPS, top)
    return out


# ------------------------------------------------------------------ içe geçme (zarf) -> üst kol dışarı
def shoulder_frame(side):
    pb = RIG.pose.bones[P + side + "Shoulder"]
    return (RIG.matrix_world @ pb.matrix).to_3x3().normalized()


def push_need(side, w):
    """İçe geçmeyi TARGET'a indirecek üst kol dönüşü (omuz çerçevesinde dönüş vektörü)."""
    d, p, n = w
    if d <= TARGET or p is None:
        return Vector((0, 0, 0))
    h = head(P + side + "Arm")
    r = p - h
    axis = r.cross(n)
    if axis.length < 1e-6:
        return Vector((0, 0, 0))
    axis.normalize()
    lever = (r - axis * r.dot(axis)).length
    ang = (d - TARGET + 0.002) / max(lever, 0.05)
    S = shoulder_frame(side)
    return S.inverted() @ (axis * ang)


def apply_push(side, rv):
    if rv.length < 1e-7:
        return
    S = shoulder_frame(side)
    v = S @ rv
    rotate_world(P + side + "Arm", Matrix.Rotation(v.length, 3, v.normalized()))


def push_pass(bones, Q, rounds=4):
    N = len(Q)
    first = None
    for rnd in range(rounds):
        W = []
        for i in range(N):
            W.append(envelope(bones, Q[i]))
        worst = {s: max(w[s][0] for w in W) for s in SIDES}
        if first is None:
            first = worst
        if all(worst[s] <= TARGET for s in SIDES):
            break
        for s in SIDES:
            if worst[s] <= TARGET:
                continue
            need = []
            for i in range(N):
                set_pose(bones, Q[i])
                need.append(push_need(s, W[i][s]))
            mag = np.array([v.length for v in need])
            # yön: kare başına; büyüklük genişletilip yumuşatılır (önceki/sonraki karelerde de biraz dışarıda)
            smooth_mag = widen_smooth(mag, half=4)
            dirs = [None] * N
            idx = [i for i in range(N) if mag[i] > 0]
            for i in range(N):
                if smooth_mag[i] < 1e-6:
                    continue
                j = min(idx, key=lambda j: abs(j - i))
                dirs[i] = need[j].normalized()
            for i in range(N):
                if dirs[i] is None:
                    continue
                set_pose(bones, Q[i])
                apply_push(s, dirs[i] * float(smooth_mag[i]))
                Q[i] = get_pose(bones)
    W = [envelope(bones, Q[i]) for i in range(N)]
    last = {s: max(w[s][0] for w in W) for s in SIDES}
    return first, last


# ------------------------------------------------------------------ A-poz uzayı <-> şimdiki dinlenme
def to_apose(bones, Qc):
    q = Qc.copy()
    for i, b in enumerate(bones):
        c = CORR.get(b)
        if c is None:
            continue
        ci = c.inverted()
        for f in range(q.shape[0]):
            q[f, i] = tuple(ci @ Quaternion(q[f, i]))
    for f in range(1, q.shape[0]):                   # işaret sürekliliği (kareler arası ara değer kısa yoldan)
        flip = np.sum(q[f] * q[f - 1], axis=1) < 0
        q[f, flip] *= -1
    return q


names = sorted(f[:-4] for f in os.listdir(CLIP_DIR) if f.endswith(".npz"))
for clip in names:
    d = np.load(os.path.join(CLIP_DIR, clip + ".npz"))
    data = {k: d[k] for k in d.files}
    if ONLY and clip not in ONLY:
        np.savez(os.path.join(OUT, clip + ".npz"), **data)
        continue
    bones = [str(b) for b in d["bones"]]
    Qa = d["quats"].astype(np.float64)
    Qc = apose.to_current(RIG, bones, Qa)
    orig = Qc.copy()
    rep = palm_pass(bones, Qc)
    first, last = push_pass(bones, Qc)
    tray = tray_seconds(bones, Qc)
    rep.append("tepsi (>60°) L %.2f sn R %.2f sn, ayrık ellerde en çok L %.0f° R %.0f°" % (
        tray["Left"][0], tray["Right"][0], tray["Left"][1], tray["Right"][1]))
    # yalnız düzeltilen kemikler (öbürleri Blender'ın float32 gidiş-dönüşünden geçmesin)
    changed = np.any(np.abs(Qc - orig) > 1e-5, axis=(0, 2)) & np.array(
        [any(b == P + s + k for s in SIDES for k in ("Arm", "ForeArm", "Hand")) for b in bones])
    if changed.any():
        Qa2 = Qa.copy()
        conv = to_apose(bones, Qc)
        Qa2[:, changed] = conv[:, changed]
        data["quats"] = Qa2.astype(d["quats"].dtype)
    np.savez(os.path.join(OUT, clip + ".npz"), **data)
    print("KORUMA %s %-13s %s | içe geçme zarfı (k=%s) önce L %.1f R %.1f mm, sonra L %.1f R %.1f mm | kemik: %s" % (
        NAME, clip, " ; ".join(rep) if rep else "avuç düzeltme yok", ",".join("%g" % k for k in KS),
        first["Left"] * 1000, first["Right"] * 1000, last["Left"] * 1000, last["Right"] * 1000,
        ", ".join(b[len(P):] for b, c in zip(bones, changed) if c) or "-"))
