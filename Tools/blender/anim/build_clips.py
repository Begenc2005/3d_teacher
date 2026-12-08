"""12 jest klibini üretir (kılavuz bölüm 6) -> <çıktı>/<klip>.npz (bones, quats[kare, kemik, 4], smile[kare]).

blender -b Art/Characters/TeacherMale/TeacherMale.blend -P Tools/blender/anim/build_clips.py -- <rocketbox_dir> <çıktı_dir> [klip ...]

  rocketbox_dir: Microsoft-Rocketbox/Assets/Animations/all_animations_max_motextr_static (MIT)
  Tarifler: clips_spec.py. Mocap klipleri retarget.py ile aktarılır; "keys" klipleri bu betikteki ileri
  kinematik + analitik iki kemikli IK ile (omuz-dirsek-bilek, dirsek kutup yönü) elle anahtarlanır.
  Tüm klipler: 30 fps, Hips sabit (konum ve döndürme), ilk ve son kare tam idle pozu.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clips_spec as C  # noqa: E402
import retarget as RT  # noqa: E402
import framing as FR  # noqa: E402

P = "mixamorig:"
argv = sys.argv[sys.argv.index("--") + 1:]
RB_DIR, OUT_DIR = argv[0], argv[1]
ONLY = set(argv[2:])
os.makedirs(OUT_DIR, exist_ok=True)

RIG = bpy.data.objects["Armature"]
for o in bpy.data.objects:
    if o.type == 'MESH':
        for m in o.modifiers:
            m.show_viewport = False

# ------------------------------------------------------------------ iskelet verisi (dinlenme)
ORDER = []


def _walk(b):
    ORDER.append(b.name)
    for c in b.children:
        _walk(c)


for _b in RIG.data.bones:
    if _b.parent is None:
        _walk(_b)
IDX = {n: i for i, n in enumerate(ORDER)}
MW = RIG.matrix_world
REST_W = {n: (MW @ RIG.data.bones[n].matrix_local).to_3x3().normalized() for n in ORDER}
REST_HEAD = {n: MW @ RIG.data.bones[n].head_local for n in ORDER}
PARENT = {n: (RIG.data.bones[n].parent.name if RIG.data.bones[n].parent else None) for n in ORDER}
TW = MW.to_3x3().normalized()
LOCAL_REST = {}
OFFSET = {}
for n in ORDER:
    p = PARENT[n]
    prest = REST_W[p] if p else TW
    LOCAL_REST[n] = prest.inverted() @ REST_W[n]
    base = REST_HEAD[p] if p else MW.translation
    OFFSET[n] = prest.inverted() @ (REST_HEAD[n] - base)


def fk(q):
    """q: [kemik, 4] -> (dünya döndürmeleri {ad: 3x3}, baş konumları {ad: Vector})."""
    W, Pz = {}, {}
    for n in ORDER:
        p = PARENT[n]
        pw = W[p] if p else TW
        pp = Pz[p] if p else MW.translation
        W[n] = pw @ LOCAL_REST[n] @ Quaternion(q[IDX[n]]).to_matrix()
        Pz[n] = pp + pw @ OFFSET[n]
    return W, Pz


def set_world(q, W, n, want):
    """Kemiğin dünya döndürmesini 'want' yap (çocuklar yerel olarak aynı kalır)."""
    p = PARENT[n]
    pw = W[p] if p else TW
    basis = LOCAL_REST[n].inverted() @ pw.inverted() @ want
    qq = basis.to_quaternion().normalized()
    q[IDX[n]] = qq[:]


def rot_world(q, n, R):
    W, _ = fk(q)
    set_world(q, W, n, R @ W[n])


def euler_world(pitch, yaw, roll):
    return (Matrix.Rotation(math.radians(yaw), 3, 'Z') @ Matrix.Rotation(math.radians(pitch), 3, 'X')
            @ Matrix.Rotation(math.radians(roll), 3, 'Y'))


def apply_spine(q, pyr, bones=("Spine", "Spine1", "Spine2"), weights=(0.3, 0.3, 0.4)):
    for b, w in zip(bones, weights):
        rot_world(q, P + b, euler_world(*(a * w for a in pyr)))


def apply_neck(q, pyr):
    apply_spine(q, pyr, ("Neck", "Head"), (0.4, 0.6))


def slerp_q(a, b, t):
    qa, qb = Quaternion(a), Quaternion(b)
    if qa.dot(qb) < 0:
        qb.negate()
    return qa.slerp(qb, t)[:]


def curl_q(idle, k):
    """Dinlenmeden (birim) idle kıvrımına k oranında; k > 1 aynı eksende açıyı büyütür."""
    if k <= 1.0:
        return slerp_q((1, 0, 0, 0), idle, k)
    qi = Quaternion(idle)
    if qi.w < 0:
        qi.negate()
    axis, ang = qi.to_axis_angle()
    return Quaternion(axis, ang * k)[:]


def blend_pose(qa, qb, t):
    out = qa.copy()
    for i in range(len(ORDER)):
        out[i] = slerp_q(qa[i], qb[i], t)
    return out


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


# ------------------------------------------------------------------ kaynaklar
_cache = {}


def source(name):
    if name not in _cache:
        order, quats = RT.retarget(os.path.join(RB_DIR, name + ".max.fbx"), RIG)
        assert list(order) == ORDER, "kemik sırası farklı"
        _cache[name] = quats.astype(np.float64)
    return _cache[name]


def sample(src, t):
    """Kesirli kaynak karesinde (kemik başına slerp)."""
    i0 = int(math.floor(t))
    i1 = min(i0 + 1, src.shape[0] - 1)
    u = t - i0
    if u < 1e-6:
        return src[i0].copy()
    return np.array([slerp_q(src[i0, b], src[i1, b], u) for b in range(src.shape[1])])


def resample(src, seg):
    frames = []
    for si, (a, b, n) in enumerate(seg):
        last = si == len(seg) - 1
        cnt = n + 1 if last else n
        for k in range(cnt):
            frames.append(sample(src, a + (b - a) * k / n))
    return np.array(frames)


ISRC, IA, IB = C.IDLE_SOURCE
IDLE = source(ISRC)[IA].copy()
FINGERS = [n for n in ORDER if "Hand" in n and any(f in n for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"))]


def keep_fixed(q):
    """Hips, bacaklar, gözler, çene, başörtüsü kemikleri idle'da (kılavuz: pelvis sabit, yüz uygulamada)."""
    for n in ORDER:
        short = n[len(P):] if n.startswith(P) else n
        if short in ("Root", "Hips", "Jaw", "LeftEye", "RightEye") or "Leg" in short or "Foot" in short \
                or "Toe" in short or short.startswith("Scarf"):
            q[IDX[n]] = IDLE[IDX[n]]


def edge_blend(clip, n_edge):
    N = clip.shape[0] - 1
    for i in range(N + 1):
        w = 1.0
        if i < n_edge:
            w = smooth(i / n_edge)
        if N - i < n_edge:
            w = min(w, smooth((N - i) / n_edge))
        if w < 1.0:
            clip[i] = blend_pose(IDLE, clip[i], w)
    clip[0] = IDLE
    clip[N] = IDLE
    return clip


def head_curve(keys, f):
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            u = smooth((f - f0) / max(1, f1 - f0))
            return tuple(a + (b - a) * u for a, b in zip(v0, v1))
    return keys[-1][1]


def build_mocap(name, spec):
    clip = resample(source(spec["src"]), spec["seg"])
    damp = spec.get("head_damp", 1.0)
    for i in range(len(clip)):
        keep_fixed(clip[i])
        if damp < 1.0:
            # kaynağın baş/boyun dönüşleri kısılır: öğrenciye bakış (GazeController) baskın kalsın
            for n in ("Neck", "Head"):
                j = IDX[P + n]
                clip[i][j] = slerp_q(IDLE[j], clip[i][j], damp)
        if "head" in spec:
            apply_neck(clip[i], head_curve(spec["head"], i))
    clip = edge_blend(clip, 12 if name != "idle_breathe" else 18)
    return clip, np.zeros(len(clip))


# ------------------------------------------------------------------ elle anahtarlanan klipler (IK)
SIDES = {"R": "Right", "L": "Left"}


def hand_frame(fwd, palm):
    y = Vector(fwd).normalized()
    z = Vector(palm)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def rest_hand_axes(side, W, Pz):
    h = P + side + "Hand"
    fwd = (Pz[P + side + "HandMiddle1"] - Pz[h]).normalized()
    across = (Pz[P + side + "HandIndex1"] - Pz[P + side + "HandPinky1"]).normalized()
    palm = across.cross(fwd) if side == "Right" else fwd.cross(across)
    return fwd, palm


_W0, _P0 = fk(np.array([[1, 0, 0, 0]] * len(ORDER), np.float64))
HAND_OFS = {}
PALM_D = {}
ARM_LEN = {}
for _s in SIDES.values():
    f, pm = rest_hand_axes(_s, _W0, _P0)
    HAND_OFS[_s] = hand_frame(f, pm).inverted() @ _W0[P + _s + "Hand"]
    PALM_D[_s] = 0.55 * (_P0[P + _s + "HandMiddle1"] - _P0[P + _s + "Hand"]).length
    ARM_LEN[_s] = ((_P0[P + _s + "ForeArm"] - _P0[P + _s + "Arm"]).length,
                   (_P0[P + _s + "Hand"] - _P0[P + _s + "ForeArm"]).length)
CHEST_REST = _P0[P + "Spine2"]


def chest_to_world(W, Pz, v, space, is_dir=False):
    v = Vector(v)
    if space == "chest":
        d = W[P + "Spine2"] @ REST_W[P + "Spine2"].inverted()
        return d @ v if is_dir else Pz[P + "Spine2"] + d @ v
    return v if is_dir else CHEST_REST + v


def idle_arm_spec(side):
    """Idle pozundaki kolu IK tarifine çevirir (göğüs uzayında): geçişler idle'dan başlar."""
    W, Pz = fk(IDLE)
    d = W[P + "Spine2"] @ REST_W[P + "Spine2"].inverted()
    di = d.inverted()
    Rh = W[P + side + "Hand"]
    M = Rh @ HAND_OFS[side].inverted()
    fwd, palm = M.col[1], M.col[2]
    palm_c = Pz[P + side + "Hand"] + fwd * PALM_D[side]
    elbow = Pz[P + side + "ForeArm"] - Pz[P + side + "Arm"]
    return dict(pos=tuple(di @ (palm_c - Pz[P + "Spine2"])), fwd=tuple(di @ fwd), palm=tuple(di @ palm),
                pole=tuple(di @ elbow), fingers=1.0, space="chest", idle=True)


IDLE_ARM = {s: idle_arm_spec(s) for s in SIDES.values()}


def to_chest(spec):
    """world_chest tarifini göğüs uzayına çevir (dinlenme göğsüne göre; dönüşsüz) -> enterpolasyon için."""
    if spec.get("space") == "chest":
        return spec
    s = dict(spec)
    s["space"] = "chest_static"
    return s


def interp_arm(a, b, u):
    out = {}
    for k in ("pos", "pole"):
        out[k] = tuple(x + (y - x) * u for x, y in zip(a[k], b[k]))
    qa = hand_frame(a["fwd"], a["palm"]).to_quaternion()
    qb = hand_frame(b["fwd"], b["palm"]).to_quaternion()
    if qa.dot(qb) < 0:
        qb.negate()
    m = qa.slerp(qb, u).to_matrix()
    out["fwd"], out["palm"] = tuple(m.col[1]), tuple(m.col[2])
    out["fingers"] = a["fingers"] + (b["fingers"] - a["fingers"]) * u
    # uzay: iki uç farklıysa göğüs uzayı ağırlıklı (dönüş başlarken el gövdeyle gelir)
    out["space"] = a["space"] if a["space"] == b["space"] else ("chest" if u < 0.5 else b["space"])
    return out


def solve_arm(q, side, spec):
    W, Pz = fk(q)
    space = spec["space"]
    sp = "chest" if space == "chest" else "world"
    fwd = chest_to_world(W, Pz, spec["fwd"], sp, True).normalized()
    palm = chest_to_world(W, Pz, spec["palm"], sp, True).normalized()
    target = chest_to_world(W, Pz, spec["pos"], sp)
    wrist = target - fwd * PALM_D[side]
    pole = chest_to_world(W, Pz, spec["pole"], sp, True)
    S = Pz[P + side + "Arm"]
    a, b = ARM_LEN[side]
    dvec = wrist - S
    d = min(dvec.length, (a + b) * 0.995)
    u = dvec.normalized()
    x = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - x * x, 0.0))
    v = (pole - u * pole.dot(u))
    v = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))
    E = S + u * x + v * h
    Wr = S + u * d
    # üst kol: Y ekseni dirseğe (en küçük döndürme)
    up = P + side + "Arm"
    cur = W[up].col[1]
    set_world(q, W, up, cur.rotation_difference((E - S).normalized()).to_matrix() @ W[up])
    W, Pz = fk(q)
    fa = P + side + "ForeArm"
    cur = W[fa].col[1]
    set_world(q, W, fa, cur.rotation_difference((Wr - E).normalized()).to_matrix() @ W[fa])
    W, Pz = fk(q)
    hand = P + side + "Hand"
    want = hand_frame(fwd, palm) @ HAND_OFS[side]
    # bilek bükümünün %50'si ön kola (şeker kâğıdı bükülmesi olmasın)
    local = W[fa].inverted() @ want
    lq = local.to_quaternion()
    tw = math.atan2(lq.y, lq.w) * 2.0
    set_world(q, W, fa, W[fa] @ Matrix.Rotation(0.5 * tw, 3, 'Y'))
    W, Pz = fk(q)
    set_world(q, W, hand, want)
    # parmaklar: 0 = dinlenme iskeleti (açık), 1 = idle (gevşek), >1 = idle kıvrımının katı (yumruk; başparmak
    # en çok 1,5 kat)
    k = spec["fingers"]
    if k is None:
        return
    for n in FINGERS:
        if n.startswith(P + side):
            q[IDX[n]] = curl_q(IDLE[IDX[n]], min(k, 1.5) if "Thumb" in n else k)


def key_value(keys, f, field, default):
    for (f0, k0), (f1, k1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            u = smooth((f - f0) / max(1, f1 - f0))
            a, b = k0.get(field, default), k1.get(field, default)
            return a, b, u
    return keys[-1][1].get(field, default), keys[-1][1].get(field, default), 1.0


def build_keys(name, spec, breath):
    N = spec["frames"]
    keys = spec["keys"]
    clip = np.zeros((N + 1, len(ORDER), 4))
    smile = np.zeros(N + 1)
    for f in range(N + 1):
        q = breath[f % (len(breath) - 1)].copy()
        a, b, u = key_value(keys, f, "spine", (0, 0, 0))
        apply_spine(q, tuple(x + (y - x) * u for x, y in zip(a, b)))
        a, b, u = key_value(keys, f, "neck", (0, 0, 0))
        apply_neck(q, tuple(x + (y - x) * u for x, y in zip(a, b)))
        for key, side in SIDES.items():
            a, b, u = key_value(keys, f, key, None)
            if a is None and b is None:
                continue
            a = IDLE_ARM[side] if a is None else dict(a)
            b = IDLE_ARM[side] if b is None else dict(b)
            # dünya-göğüs uzayı: ara değerde gövdeye göre (dinlenme) sabit nokta
            for s_ in (a, b):
                if s_["space"] == "world_chest":
                    s_["space"] = "world"
            if a["space"] != b["space"]:
                # idle (göğüs) <-> dünya: idle tarifini o anki göğüsten dünyaya çevirerek enterpole et
                W, Pz = fk(q)
                for s_ in (a, b):
                    if s_["space"] == "chest":
                        s_["pos"] = tuple(chest_to_world(W, Pz, s_["pos"], "chest") - CHEST_REST)
                        s_["fwd"] = tuple(chest_to_world(W, Pz, s_["fwd"], "chest", True))
                        s_["palm"] = tuple(chest_to_world(W, Pz, s_["palm"], "chest", True))
                        s_["pole"] = tuple(chest_to_world(W, Pz, s_["pole"], "chest", True))
                        s_["space"] = "world"
            solve_arm(q, side, interp_arm(a, b, u))
        a, b, u = key_value(keys, f, "smile", 0.0)
        smile[f] = a + (b - a) * u
        keep_fixed(q)
        clip[f] = q
    return edge_blend(clip, 3), smile


# ------------------------------------------------------------------ kadraja sığdırma
FIT_LIMIT = 0.95          # pencere kenarına göre (1 = kenar); parmak uçları dahil
HAND_PTS = ["Hand", "HandIndex3", "HandMiddle3", "HandPinky3", "HandThumb3"]


def hand_points(W, Pz, side):
    out = []
    for h in HAND_PTS:
        n = P + side + h
        out.append(Pz[n] + W[n].col[1] * (0.025 if h != "Hand" else 0.0))
    return out


def overflow_shift(W, Pz, side):
    """Elin pencereye sığması için gereken yatay kaydırma (m, dünya X); 0 = sığıyor."""
    need = 0.0
    for fname in FR.FRAMES:
        for p in hand_points(W, Pz, side):
            x, y = FR.project(p, fname)
            if -1.05 < y < 1.05 and abs(x) > FIT_LIMIT:
                # x ∝ p.x / derinlik: doğrusal yaklaşım, sonra bir tur daha düzeltilir
                dx = p.x * (1.0 - FIT_LIMIT / abs(x))
                if abs(dx) > abs(need):
                    need = dx
    return need


def arm_spec_from_pose(q, side, shift):
    """Şu anki kol pozunu IK tarifine çevirir; shift = avuç merkezinin taşınacağı miktar (sayı: -X yönünde, vektör)."""
    W, Pz = fk(q)
    Rh = W[P + side + "Hand"]
    M = Rh @ HAND_OFS[side].inverted()
    fwd, palm = M.col[1], M.col[2]
    move = Vector((-shift, 0, 0)) if isinstance(shift, float) else Vector(shift)
    palm_c = Pz[P + side + "Hand"] + fwd * PALM_D[side] + move
    elbow = Pz[P + side + "ForeArm"] - Pz[P + side + "Arm"]
    return dict(pos=tuple(palm_c - CHEST_REST), fwd=tuple(fwd), palm=tuple(palm), pole=tuple(elbow),
                fingers=None, space="world")


def edge_taper(N, n=6):
    """İlk ve son karede 0 (klip idle pozunda başlar/biter), n karede 1'e çıkar."""
    return np.array([smooth(min(f, N - 1 - f) / n) for f in range(N)])


def fit_frame(name, clip):
    """Pencereden taşan elleri içeri çeker (IK; el yönü, dirsek yönü ve parmaklar korunur), zamanda yumuşatılır."""
    N = clip.shape[0]
    for side in SIDES.values():
        for _ in range(2):
            need = np.array([overflow_shift(*fk(clip[f]), side) for f in range(N)])
            if not np.any(need):
                break
            # zarf: ±8 kare içindeki en büyük kaydırma, sonra yumuşatma (titreme olmasın)
            env = np.zeros(N)
            for f in range(N):
                w = need[max(0, f - 8):f + 9]
                env[f] = w[np.argmax(np.abs(w))]
            ker = np.exp(-0.5 * (np.arange(-8, 9) / 4.0) ** 2)
            ker /= ker.sum()
            env = np.convolve(np.pad(env, 8, mode="edge"), ker, mode="valid") * edge_taper(N)
            for f in range(1, N - 1):
                if abs(env[f]) > 1e-4:
                    # alçaktaki el (kalça hizası) içeri çekilirken öne de alınır: kalçaya/ceket eteğine girmesin
                    hz = fk(clip[f])[1][P + side + "Hand"].z
                    fwd = 1.0 if hz < 1.05 else (0.3 if hz > 1.2 else 0.3 + 0.7 * (1.2 - hz) / 0.15)
                    move = (-float(env[f]), -abs(float(env[f])) * fwd, 0.0)
                    solve_arm(clip[f], side, arm_spec_from_pose(clip[f], side, move))
    return clip


# ------------------------------------------------------------------ gövdeye girmeyi önleme
# Gövde vekili: LOD0 Body + Outfit'in gövde kemiklerine (Hips/Spine/Neck) bağlı yüzleri, kare başına kemiklerle
# doğrusal olarak taşınır. Ön kol ve elin örnek noktaları (kol kalınlığı + 5 mm pay) bu yüzeyin dışında kalmalı;
# girerse avuç merkezi yüzey normali yönünde itilir (IK), itme zamanda yumuşatılır.
CLEAR = 0.005
ARM_RADII = [(0.25, 0.050), (0.5, 0.045), (0.75, 0.040), (1.0, 0.035)]   # (dirsek->bilek oranı, yarıçap)
HAND_RADII = [("HandMiddle1", 0.022), ("HandIndex2", 0.012), ("HandPinky2", 0.012), ("HandThumb2", 0.014),
              ("HandMiddle3", 0.010)]


def _torso_proxy():
    verts, polys, bones = [], [], []
    for c in bpy.data.collections:
        if not c.name.endswith("LOD0"):
            continue
        for o in c.objects:
            if o.type != 'MESH' or o.name.split(".")[0] not in ("Body", "Outfit"):
                continue
            gname = {g.index: g.name for g in o.vertex_groups}
            dom = []
            for v in o.data.vertices:
                best, bw = "", 0.0
                for g in v.groups:
                    if g.weight > bw:
                        best, bw = gname.get(g.group, ""), g.weight
                dom.append(best)
            keep = [d.startswith(P) and d[len(P):].startswith(("Hips", "Spine", "Neck")) for d in dom]
            base = len(verts)
            remap = {}
            mw = o.matrix_world
            for i, v in enumerate(o.data.vertices):
                if keep[i]:
                    remap[i] = len(verts)
                    verts.append(mw @ v.co)
                    bones.append(dom[i])
            for poly in o.data.polygons:
                if all(keep[i] for i in poly.vertices):
                    polys.append([remap[i] for i in poly.vertices])
            del base
    return np.array([tuple(v) for v in verts]), polys, bones


T_VERTS, T_POLYS, T_BONES = _torso_proxy()
# boyun yüzleri: el (ön kol değil) çeneye/yakaya dokunabilir (think: el çenenin altında); el yalnız gövdeden itilir
T_NECK = np.array([all(T_BONES[i].endswith("Neck") for i in poly) for poly in T_POLYS])
T_GROUPS = {}
for _i, _b in enumerate(T_BONES):
    T_GROUPS.setdefault(_b, []).append(_i)
T_GROUPS = {b: np.array(ix) for b, ix in T_GROUPS.items()}


def torso_bvh(W, Pz):
    from mathutils.bvhtree import BVHTree
    v = T_VERTS.copy()
    for b, ix in T_GROUPS.items():
        R = np.array(W[b] @ REST_W[b].inverted())
        v[ix] = (T_VERTS[ix] - np.array(REST_HEAD[b])) @ R.T + np.array(Pz[b])
    return BVHTree.FromPolygons([tuple(x) for x in v], T_POLYS)


def penetration(W, Pz, bvh, side):
    """Avuç merkezinin itilmesi gereken vektör (dünya), en kötü örnek noktaya göre."""
    E, Wr = Pz[P + side + "ForeArm"], Pz[P + side + "Hand"]
    pts = [(E + (Wr - E) * t, r, t, False) for t, r in ARM_RADII]
    for h, r in HAND_RADII:
        n = P + side + h
        pts.append((Pz[n] + W[n].col[1] * 0.01, r, 1.0, True))
    best = Vector((0, 0, 0))
    for p, r, t, is_hand in pts:
        loc, nrm, idx, _ = bvh.find_nearest(p, r + 0.06)
        if loc is None or (is_hand and T_NECK[idx]):
            continue
        out = loc - Vector((0.0, 0.0, loc.z))
        if nrm.dot(out) <= 0.0:
            continue
        sd = (p - loc).dot(nrm)
        need = r + CLEAR - sd
        if need > 0:
            # yana itmek eli kadrajdan çıkarır: itme yönü öne (kameraya) eğilir
            d = (nrm + Vector((0.0, -0.8, 0.0))).normalized()
            v = d * (need / max(d.dot(nrm), 0.35) / max(t, 0.4))
            if v.length > best.length:
                best = v
    if best.length > 0.10:
        best = best.normalized() * 0.10
    return best


def push_out(name, clip):
    N = clip.shape[0]
    total = 0
    for side in SIDES.values():
        for _ in range(3):
            need = np.zeros((N, 3))
            for f in range(1, N - 1):
                W, Pz = fk(clip[f])
                need[f] = tuple(penetration(W, Pz, torso_bvh(W, Pz), side))
            mag = np.linalg.norm(need, axis=1)
            if mag.max() < 0.002:
                break
            total += int((mag > 0.002).sum())
            env = np.zeros((N, 3))
            for f in range(N):
                lo, hi = max(0, f - 5), f + 6
                k = lo + int(np.argmax(mag[lo:hi]))
                env[f] = need[k]
            ker = np.exp(-0.5 * (np.arange(-5, 6) / 2.5) ** 2)
            ker /= ker.sum()
            env = np.stack([np.convolve(np.pad(env[:, c], 5, mode="edge"), ker, mode="valid") for c in range(3)], 1)
            env *= 1.15 * edge_taper(N)[:, None]      # yumuşatmanın tepe kaybını telafi; uçlar idle kalır
            for f in range(1, N - 1):
                if np.linalg.norm(env[f]) > 1e-4:
                    solve_arm(clip[f], side, arm_spec_from_pose(clip[f], side, tuple(env[f])))
    if total:
        print("İTME %-13s %d kare-kol düzeltildi" % (name, total))
    return clip


# ------------------------------------------------------------------ çalıştır
results = {}
order_names = ["idle_breathe"] + [n for n in C.CLIPS if n != "idle_breathe"]
for name in order_names:
    spec = C.CLIPS[name]
    if spec["kind"] == "mocap":
        results[name] = build_mocap(name, spec)
    else:
        results[name] = build_keys(name, spec, results["idle_breathe"][0])
    if name != "idle_breathe" and (not ONLY or name in ONLY):
        # kadraj ile gövdeye girmeme çelişirse son söz gövdenin (kadraj raporu sonra yine denetlenir)
        for _ in range(2):
            push_out(name, results[name][0])
            fit_frame(name, results[name][0])
        push_out(name, results[name][0])
    if ONLY and name not in ONLY:
        continue
    clip, smile = results[name]
    np.savez_compressed(os.path.join(OUT_DIR, name + ".npz"), bones=np.array(ORDER), quats=clip.astype(np.float32),
                        smile=smile.astype(np.float32), fps=np.array(C.FPS), loop=np.array(name in C.LOOPING))
    print("KLIP %-13s kare %4d  süre %.2f sn" % (name, clip.shape[0], (clip.shape[0] - 1) / C.FPS))


# ------------------------------------------------------------------ kadraj denetimi (kılavuz bölüm 7)
# Kamera Unity sahnesindeki gibi (framing.py = TeacherFraming.cs): göz hizasında, pencereye göre uzaklık.


def framing_report(name, clip):
    rep = {}
    for fname in FR.FRAMES:
        worst = 0.0
        for q in clip:
            W, Pz = fk(q)
            for side in SIDES.values():
                for h in HAND_PTS:
                    n = P + side + h
                    p = Pz[n] + W[n].col[1] * (0.025 if h != "Hand" else 0.0)
                    x, y = FR.project(p, fname)
                    if -1.0 < y < 1.0:
                        worst = max(worst, abs(x))
        rep[fname] = round(worst, 2)
    print("KADRAJ %-13s en dış el noktası |x| (1 = kenar): %s" % (name, rep))
    return rep


for name in order_names:
    if ONLY and name not in ONLY:
        continue
    framing_report(name, results[name][0])
