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
import edge_repair as ER  # noqa: E402
import apose  # noqa: E402

P = "mixamorig:"
argv = sys.argv[sys.argv.index("--") + 1:]
RB_DIR, OUT_DIR = argv[0], argv[1]
ONLY = set(argv[2:])
os.makedirs(OUT_DIR, exist_ok=True)

RIG = bpy.data.objects["Armature"]


def wrist_angles(side, fore, hand, mid, index, pinky):
    """Faz 7c: (fleksiyon, sapma) derece: ön kol yönünün (dirsek->bilek) elin kendi çerçevesindeki açıları
    (Y = bilek->orta parmak kökü, a = serçe->işaret kökü, n = Y x a; sol el aynalı). Unity WristProbe.Angles ile aynı."""
    y = (mid - hand).normalized()
    a = index - pinky
    a = (a - y * a.dot(y)).normalized()
    n = a.cross(y) if side == "Left" else y.cross(a)
    f = (hand - fore).normalized()
    fy = f.dot(y)
    return math.degrees(math.atan2(f.dot(n), fy)), math.degrees(math.atan2(f.dot(a), fy))


# Faz 7c: bilek açılarının sıfırı ağların bağlı olduğu doğal dinlenme pozudur (Unity testi bağlama pozuna göre ölçer)
WRIST_REST = {}
for _s in ("Left", "Right"):
    _h = {k: RIG.data.bones["mixamorig:" + _s + k].head_local.copy()
          for k in ("ForeArm", "Hand", "HandMiddle1", "HandIndex1", "HandPinky1")}
    WRIST_REST[_s] = wrist_angles(_s, _h["ForeArm"], _h["Hand"], _h["HandMiddle1"], _h["HandIndex1"], _h["HandPinky1"])
print("BILEK DINLENME", {k: tuple(round(x, 1) for x in v) for k, v in WRIST_REST.items()})
# klipler Unity Humanoid referansı olan A-poz dinlenmesine göre üretilir (ağların bağlı olduğu doğal poz değil);
# gövde vekili yalnız gövde kemiklerine bağlı yüzleri kullanır, onların dinlenmesi iki pozda aynıdır
apose.restore(RIG)
for o in bpy.data.objects:
    if o.type == 'MESH':
        for m in o.modifiers:
            m.show_viewport = False

# ------------------------------------------------------------------ iskelet verisi (dinlenme)
ORDER = []


def _walk(b):
    if b.name.endswith("Twist"):        # kol yardımcı kemikleri kliplerde yok (Unity: ArmHelperBones)
        return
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
MOCAP_IDLE = source(ISRC)[IA].copy()   # mocap duruşu (kollar yanda): parmak kıvrımı ölçüsü
IDLE = MOCAP_IDLE.copy()                 # klip başı/sonu pozu: idle_breathe kurulunca onun ilk karesi olur
FINGERS = [n for n in ORDER if "Hand" in n and any(f in n for f in ("Thumb", "Index", "Middle", "Ring", "Pinky"))]


def keep_fixed_upright(q):
    """keep_fixed + omurga telafisi: kaynakta kalça öne/yana eğikse omurga bunu ters yönde telafi eder; kalça
    sabitlenince bu telafi gövdeyi geriye yatırıyordu. Spine'ın dünya yönü korunur (oyuncunun gerçek duruşu)."""
    W, _ = fk(q)
    want = W[P + "Spine"].copy()
    keep_fixed(q)
    W, _ = fk(q)
    set_world(q, W, P + "Spine", want)


def keep_fixed(q):
    """Hips, bacaklar, gözler, çene, başörtüsü kemikleri idle'da (kılavuz: pelvis sabit, yüz uygulamada)."""
    for n in ORDER:
        short = n[len(P):] if n.startswith(P) else n
        if short in ("Root", "Hips", "Jaw", "LeftEye", "RightEye") or "Leg" in short or "Foot" in short \
                or "Toe" in short or short.startswith("Scarf"):
            q[IDX[n]] = IDLE[IDX[n]]


# Örtüşen hareket (overlapping action): zincirde uca doğru gecikme (kare). Jeste girerken omuz önce, sonra dirsek,
# bilek ve parmaklar; dönüşte omuz önce yerine oturur, el ve parmaklar arkadan gelir. Baş gövdeyi izler.
def _lag_of(n):
    short = n[len(P):] if n.startswith(P) else n
    if any(f in short for f in ("Thumb", "Index", "Middle", "Ring", "Pinky")):
        return 4.0
    for key, v in (("ForeArm", 2.0), ("Hand", 3.0), ("Arm", 1.0), ("Shoulder", 0.0), ("Head", 2.0), ("Neck", 1.0)):
        if key in short:
            return v
    return 0.0


LAG = np.array([_lag_of(n) for n in ORDER])
MAXLAG = float(LAG.max())


def edge_blend(clip, n_edge, ref=None, lag=True):
    """Uçlarda ref pozuna (idle) yumuşak geçiş; lag: kemik başına gecikmeli (örtüşen) zamanlama."""
    ref = IDLE if ref is None else ref
    N = clip.shape[0] - 1
    for i in range(N + 1):
        if n_edge + MAXLAG <= i <= N - n_edge - MAXLAG:
            continue
        for b in range(len(ORDER)):
            L = LAG[b] if lag else 0.0
            w = 1.0
            w = min(w, smooth((i - L) / n_edge))
            w = min(w, smooth((N - i - ((MAXLAG - L) if lag else 0.0)) / n_edge))
            if w < 1.0:
                clip[i][b] = slerp_q(ref[b], clip[i][b], w)
    clip[0] = ref
    clip[N] = ref
    return clip


def pchip(xs, ys, x):
    """Monoton kübik ara değer (Fritsch–Carlson): zaman eğrisi geri gitmez, düğümlerde hız sürekli."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h = np.diff(xs)
    d = np.diff(ys) / h
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    for k in range(1, len(xs) - 1):
        if d[k - 1] * d[k] > 0:
            w1, w2 = 2 * h[k] + h[k - 1], h[k] + 2 * h[k - 1]
            m[k] = (w1 + w2) / (w1 / d[k - 1] + w2 / d[k])
    k = int(np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2))
    t = (x - xs[k]) / h[k]
    h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
    return h00 * ys[k] + h10 * h[k] * m[k] + h01 * ys[k + 1] + h11 * h[k] * m[k + 1]


def warp_sample(src, knots):
    """knots: [(çıktı_karesi, kaynak_karesi)] -> kaynak, monoton kübik zaman eğrisiyle örneklenir."""
    xs, ys = zip(*knots)
    return np.array([sample(src, pchip(xs, ys, f)) for f in range(int(xs[-1]) + 1)])


def curve(keys, f, n=1):
    """[(kare, değer|demet)] yumuşak (smootherstep) eğri."""
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            u = smooth((f - f0) / max(1, f1 - f0))
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * u for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * u
    return keys[-1][1]


# ------------------------------------------------------------------ duruş ve canlı dinlenme katmanı
def posture(q, k=1.0):
    """Öğretmen duruşu: omuzlar hafif aşağı ve geride, göğüs açık, baş dik (kılavuz: güvenli, sıcak duruş)."""
    PO = C.POSTURE
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        # köprücük: dünya Y (ön-arka) ekseni çevresinde aşağı, Z çevresinde geriye
        rot_world(q, P + side + "Shoulder",
                  Matrix.Rotation(math.radians(sx * PO["shoulder_down"] * k), 3, 'Y')
                  @ Matrix.Rotation(math.radians(sx * PO["shoulder_back"] * k), 3, 'Z'))
    apply_spine(q, (PO["chest_open"] * k, 0, 0), ("Spine1", "Spine2"), (0.4, 0.6))
    apply_neck(q, (PO["head_level"] * k, 0, 0))


def micro(q, f, n):
    """Katmanlı mikro hareket (döngüyle tam örtüşen tam sayı periyotlar): gövde salınımı (ağırlık aktarımı hissi),
    omuz nefesi, küçük baş hareketleri. Genlikler derece."""
    MI = C.MICRO
    t = 2 * math.pi * f / n
    sway_roll = MI["sway_roll"] * math.sin(t + 0.4)
    sway_yaw = MI["sway_yaw"] * math.sin(t + 1.9)
    sway_pitch = MI["sway_pitch"] * math.sin(2 * t + 0.7)
    apply_spine(q, (sway_pitch, sway_yaw, sway_roll))
    breath = 0.5 - 0.5 * math.cos(2 * t)                       # iki nefes / döngü
    for side, sx in (("Left", 1.0), ("Right", -1.0)):
        rot_world(q, P + side + "Shoulder", Matrix.Rotation(math.radians(-sx * MI["shoulder_breath"] * breath), 3, 'Y'))
    apply_neck(q, (MI["head_pitch"] * math.sin(3 * t + 2.2) - 0.5 * sway_pitch,
                   MI["head_yaw"] * math.sin(t + 4.0) - 0.6 * sway_yaw,
                   MI["head_roll"] * math.sin(2 * t + 5.1) - 0.7 * sway_roll))


HEAD_FWD = REST_W[P + "Head"].inverted() @ Vector((0.0, -1.0, 0.0))   # yüzün önü, baş kemiği uzayında


def head_pitch(q):
    """Yüz yönünün yatayla açısı (derece; aşağı negatif)."""
    W, _ = fk(q)
    v = (W[P + "Head"] @ HEAD_FWD).normalized()
    return math.degrees(math.asin(max(-1.0, min(1.0, v.z))))


def gaze_lift(name, clip):
    """Faz 4c: baş öğrenciden (kameradan) fazla aşağı bakmasın: sınırın altındaki eğim sıkıştırılır."""
    g = C.GAZE_LIFT
    if name in g["skip"]:
        return
    before, after = [], []
    for f in range(len(clip)):
        p0 = head_pitch(clip[f])
        before.append(p0)
        for _ in range(3):
            p = head_pitch(clip[f])
            want = p0 if p0 >= g["limit"] else g["limit"] + (p0 - g["limit"]) * g["keep"]
            if abs(want - p) < 0.05:
                break
            apply_neck(clip[f], (p - want, 0.0, 0.0))   # + eğim = aşağı
        after.append(head_pitch(clip[f]))
    print("BAKIŞ %-13s baş eğimi en az %.1f -> %.1f, ortalama %.1f -> %.1f" %
          (name, min(before), min(after), sum(before) / len(before), sum(after) / len(after)))


def head_curve(keys, f):
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            u = smooth((f - f0) / max(1, f1 - f0))
            return tuple(a + (b - a) * u for a, b in zip(v0, v1))
    return keys[-1][1]


def build_idle(name, spec):
    """Dinlenme: mocap nefesi (gövde, omuz, baş) + duruş + katmanlı mikro hareket; eller önde, bel hizasında hafifçe
    birleşik (IK, göğüsle birlikte hareket eder), parmaklar gevşek."""
    clip = resample(source(spec["src"]), spec["seg"])
    clip = edge_blend(clip, 18, ref=MOCAP_IDLE, lag=False)
    n = clip.shape[0] - 1
    for f in range(n + 1):
        q = clip[f]
        keep_fixed_upright(q)
        for nm in ("Neck", "Head"):
            j = IDX[P + nm]
            q[j] = slerp_q(MOCAP_IDLE[j], q[j], spec.get("head_damp", 1.0))
        posture(q)
        micro(q, f, n)
        for key, side in SIDES.items():
            solve_arm(q, side, dict(spec["hands"][key]))
    clip[n] = clip[0]
    return clip, np.zeros(len(clip))


def lean_fix(src):
    """Kaynağın nötr ilk karesindeki göğüs yönünü erkek nötr duruşuna (MOCAP_IDLE) hizalayan dünya döndürmesi:
    farklı oyuncu iskeletinden (ör. kadın oyuncu) aktarılan kliplerde gövdenin sabit geriye yatıklığı kalkar."""
    q0 = src[0].copy()
    keep_fixed_upright(q0)
    W0, _ = fk(q0)
    Wm, _ = fk(MOCAP_IDLE)
    return Wm[P + "Spine2"] @ W0[P + "Spine2"].inverted()


def apply_arm_ik(name, spec, q, i):
    """Kol mocap zamanlamasıyla bir IK hedefine karışır ("side" = gövde yanında sarkan kol)."""
    for key, (tgt, wkeys) in spec.get("arm_ik", {}).items():
        w = curve(wkeys, i)
        if w > 1e-3:
            side = SIDES[key]
            cur = arm_spec_from_pose(q, side, (0.0, 0.0, 0.0))
            tg = arm_target(tgt, side)
            t = world_spec(q, dict(tg, space=tg.get("space", "world")))
            fk_ = t.get("fingers")
            t["fingers"] = None
            fj = [IDX[n] for n in FINGERS if n.startswith(P + side)]
            before = q[fj].copy()
            solve_arm_limited(q, side, interp_arm(cur, t, w))
            if os.environ.get("HAND_DEBUG") == name and i == 30:
                W_, P_ = fk(q)
                print("IK hedef", tuple(round(x, 3) for x in Vector(t["pos"]) + CHEST_REST), "w", round(w, 2),
                      "bilek", tuple(round(x, 3) for x in P_[P + side + "Hand"]),
                      "baş", tuple(round(x, 3) for x in P_[P + "Head"]),
                      "omuz", tuple(round(x, 3) for x in P_[P + side + "Arm"]))
            if fk_ is not None:
                tmp = q.copy()
                for n in FINGERS:
                    if n.startswith(P + side):
                        tmp[IDX[n]] = curl_q(MOCAP_IDLE[IDX[n]], min(fk_, 1.5) if "Thumb" in n else fk_)
                for k_, j_ in enumerate(fj):
                    q[j_] = slerp_q(before[k_], tmp[j_], w)


def build_mocap(name, spec):
    src = source(spec["src"])
    Rc = lean_fix(src)
    clip = warp_sample(src, spec["warp"]) if "warp" in spec else resample(src, spec["seg"])
    damp = spec.get("head_damp", 1.0)
    for i in range(len(clip)):
        keep_fixed_upright(clip[i])
        W_, _ = fk(clip[i])
        set_world(clip[i], W_, P + "Spine", Rc @ W_[P + "Spine"])
        if damp < 1.0:
            # kaynağın baş/boyun dönüşleri kısılır: öğrenciye bakış (GazeController) baskın kalsın
            for n in ("Neck", "Head"):
                j = IDX[P + n]
                clip[i][j] = slerp_q(IDLE[j], clip[i][j], damp)
        if "torso_damp" in spec:
            # kaynaktaki gövde dönüşü kısılır (öğretmen öğrenciden tamamen dönmesin)
            for nm in ("Spine", "Spine1", "Spine2"):
                j = IDX[P + nm]
                clip[i][j] = slerp_q(IDLE[j], clip[i][j], spec["torso_damp"])
        if "head" in spec:
            apply_neck(clip[i], head_curve(spec["head"], i))
        if "spine" in spec:
            apply_spine(clip[i], curve(spec["spine"], i))
        if "scale_arm" in spec:
            # kolun kaynakta fazla açılması (ör. tahtayı gösterirken tam uzanma) idle'a doğru kısılır
            for side in SIDES.values():
                for b in ("Arm", "ForeArm"):
                    j = IDX[P + side + b]
                    clip[i][j] = slerp_q(IDLE[j], clip[i][j], spec["scale_arm"].get(side, 1.0))
        posture(clip[i])
        # eller idle'daki gibi birleşik kalır (yalnız baş/gövde jesti: nod)
        if "hands" in spec:
            for key, side in SIDES.items():
                solve_arm(clip[i], side, dict(spec["hands"][key]))
    # Faz 4d: el kalça hizasına indiğinde kol, diğer el de alçaktaysa birleşik-el pozuna, diğer el jest yapıyorsa
    # gövde yanında sarkan kola karışır ("garson tepsisi" gibi tek başına avuç yukarı duran el olmasın). Diğer
    # elin alçaklığı IK hedefleri uygulanmış haliyle ölçülür ve zamanda yumuşatılır.
    N_ = len(clip)
    low_w = {side: np.zeros(N_) for side in SIDES.values()}
    for i in range(N_):
        tmp = clip[i].copy()
        apply_arm_ik(name, spec, tmp, i)
        _, P_ = fk(tmp)
        for side in SIDES.values():
            low_w[side][i] = smooth((C.LOW_Z[1] - P_[P + side + "Hand"].z) / (C.LOW_Z[1] - C.LOW_Z[0]))
    ker = np.exp(-0.5 * (np.arange(-9, 10) / 3.0) ** 2)
    ker /= ker.sum()
    both = {side: np.convolve(np.pad(low_w[SIDES[o]], 9, mode="edge"), ker, mode="valid")
            for side, o in (("Right", "L"), ("Left", "R"))}
    for i in range(N_):
        if spec.get("low_to_clasp"):
            for key, side in SIDES.items():
                W_, P_ = fk(clip[i])
                z = P_[P + side + "Hand"].z
                w = smooth((C.LOW_Z[1] - z) / (C.LOW_Z[1] - C.LOW_Z[0]))
                if w > 1e-3:
                    cur = arm_spec_from_pose(clip[i], side, (0.0, 0.0, 0.0))
                    fj = [IDX[n] for n in FINGERS if n.startswith(P + side)]
                    before = clip[i][fj].copy()
                    c = float(np.clip(both[side][i], 0.0, 1.0))
                    rest = interp_arm(world_spec(clip[i], SIDE_ARM[side]), world_spec(clip[i], C.CLASP[key]), c)
                    solve_arm(clip[i], side, interp_arm(cur, rest, w))
                    for k_, j_ in enumerate(fj):          # parmaklar da aynı oranda gevşek kıvrıma
                        clip[i][j_] = slerp_q(before[k_], clip[i][j_], w)
        apply_arm_ik(name, spec, clip[i], i)
    clip = edge_blend(clip, spec.get("edge", 12))
    if spec.get("ik_edge"):
        ik_edge(spec, clip)
    if spec.get("arm_smooth"):
        arm_smooth(spec["arm_smooth"], clip)
    smile = np.array([curve(spec["smile"], i) for i in range(len(clip))]) if "smile" in spec else np.zeros(len(clip))
    return clip, smile


def ik_edge(spec, clip):
    """Faz 7d: kemik başına idle'a karışan uçlarda (edge_blend) IK'li kol, eklem dönüşlerinin ara değeri yerine
    idle kol tarifinden IK hedefine (konum/kutup/el yönü) geçer: aradaki karelerde kol düzleşip gövdenin önünden
    çaprazlamasına uzanmaz, dirsek bükük kalır."""
    n_e = spec.get("edge", 12) + MAXLAG
    N = len(clip) - 1
    for i in range(1, N):
        e = min(smooth(i / n_e), smooth((N - i) / n_e))
        if e >= 1.0:
            continue
        for key, (tgt, wkeys) in spec["arm_ik"].items():
            side = SIDES[key]
            tg = arm_target(tgt, side)
            t = world_spec(clip[i], dict(tg, space=tg.get("space", "world")))
            a = world_spec(clip[i], IDLE_ARM[side])
            t["fingers"] = a["fingers"] = None
            solve_arm_limited(clip[i], side, interp_arm(a, t, curve(wkeys, i) * e))


def arm_smooth(cfg, clip):
    """Faz 7d: kolun (üst kol, ön kol, el) dönüşlerini bir kare aralığında zamanda yumuşatır (Gauss, aralığın
    uçlarına doğru yumuşak geçişle). Kaynakta avucun 2-3 karede ~50° döndüğü yerler (Unity'de ön kol burulma
    sıçraması) yavaşlar. cfg: {"L": (ilk, son, sigma)}."""
    N = clip.shape[0]
    for key, (a, b, sigma) in cfg.items():
        side = SIDES[key]
        r = int(3 * sigma)
        ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
        ker /= ker.sum()
        for name in ("Arm", "ForeArm", "Hand"):
            bi = ORDER.index(P + side + name)
            qs = clip[:, bi].copy()
            for f in range(1, N):
                if np.dot(qs[f], qs[f - 1]) < 0:
                    qs[f] = -qs[f]
            pad = np.pad(qs, ((r, r), (0, 0)), mode="edge")
            sm = np.stack([np.convolve(pad[:, c], ker, "valid") for c in range(4)], 1)
            sm /= np.linalg.norm(sm, axis=1, keepdims=True)
            for f in range(max(0, a), min(N, b + 1)):
                w = min(smooth((f - a) / max(r, 1)), smooth((b - f) / max(r, 1)))
                if w > 0.0:
                    clip[f, bi] = np.array(slerp_q(qs[f], sm[f], w))


def min_bend(cfg, clip, soft=3.0):
    """Faz 7d: dirsek en az mb derece bükük kalır (kol düz sarkmaz; yumuşak taban, mb'nin üstünde neredeyse
    değişmez). Düz kolda ön kol burulması tanımsız: Unity Humanoid burulmayı üst kol ile ön kol arasında başka
    dağıtır; kol düzden bükülürken Unity'de ölçülen (ve görünen) avuç dönüşü sıçrar (point_board sol, kare 82:
    16°). mb >= 25 iken Unity'deki ölçü geometrik menteşeyle Blender'dakiyle aynıdır. Ön kol dirsek menteşesi
    çevresinde döner; el ön kola göre aynı kalır. cfg: {"L": mb}."""
    if not HINGE:
        learn_hinge()
    for key, mb in cfg.items():
        side = SIDES[key]
        fa = P + side + "ForeArm"

        def arm(q):
            W, Pz = fk(q)
            S_, E_, Wr_ = Pz[P + side + "Arm"], Pz[fa], Pz[P + side + "Hand"]
            ua, d = (E_ - S_).normalized(), (Wr_ - E_).normalized()
            return W, S_, E_, Wr_, ua, d, math.degrees(ua.angle(d))

        for i in range(len(clip)):
            W, S_, E_, Wr_, ua, d, bend = arm(clip[i])
            x = (bend - mb) / soft
            target = mb + soft * (x + math.log1p(math.exp(-x)) if x > 0 else math.log1p(math.exp(x)))
            for _ in range(4):
                if target - bend < 0.05:
                    break
                h = hinge_axis(W, side, S_, E_, Wr_)
                h = (h - d * h.dot(d)).normalized()
                R = Matrix.Rotation(math.radians(target - bend), 3, h)
                if math.degrees(ua.angle(R @ d)) < bend:
                    R = Matrix.Rotation(-math.radians(target - bend), 3, h)
                rot_world(clip[i], fa, R)
                W, S_, E_, Wr_, ua, d, bend = arm(clip[i])


def world_spec(q, spec):
    """Göğüs uzayı kol tarifini o karedeki göğüse göre dünya tarifine çevirir (CHEST_REST'e göre konum)."""
    W, Pz = fk(q)
    s_ = dict(spec)
    if s_["space"] in ("chest", "head"):
        sp = s_["space"]
        s_["pos"] = tuple(chest_to_world(W, Pz, s_["pos"], sp) - CHEST_REST)
        for k in ("fwd", "palm", "pole"):
            s_[k] = tuple(chest_to_world(W, Pz, s_[k], "chest" if k == "pole" else sp, True))
    s_["space"] = "world"
    return s_


def palm_frame(Pz, side):
    """Elin eklem çerçevesi (f, a, u) ve avuç merkezi (bilek ile orta parmak kökü arası)."""
    wr, ix = Pz[P + side + "Hand"], Pz[P + side + "HandIndex1"]
    md, pk = Pz[P + side + "HandMiddle1"], Pz[P + side + "HandPinky1"]
    f = (md - wr).normalized()
    a = ix - pk
    a = (a - f * a.dot(f)).normalized()
    return f, a, f.cross(a), (wr + md) * 0.5


def palm_elevation(Pz, side):
    """Avuç normalinin yataydan yükselişi (derece), iki karakterin büyüğü (clips_spec.PALM_NF)."""
    f, a, u, _ = palm_frame(Pz, side)
    el = -90.0
    for nf in C.PALM_NF.values():
        x, y, z = nf[side]
        n = (f * x + a * y + u * z).normalized()
        el = max(el, math.degrees(math.asin(max(-1.0, min(1.0, n.z)))))
    return el


def palm_excess(Pz, side, other):
    """Korumanın düzeltmesi gereken açı (derece): karın hizasında, öbür elden ayrı ve sınırın üstündeyse."""
    g = C.PALM_GUARD
    _, _, _, c = palm_frame(Pz, side)
    _, _, _, oc = palm_frame(Pz, other)
    hz, sz = Pz[P + "Hips"].z, Pz[P + "Spine2"].z
    band = smooth((c.z - (hz - 0.08)) / 0.03) * smooth(((sz + 0.03) - c.z) / 0.03)
    # birleşik eller (avuç merkezleri <= apart, dinlenme pozu gibi üst üste) muaf: test ölçütüyle aynı sınır
    apart = smooth(((c - oc).length - g["apart"]) / 0.02)
    return max(0.0, palm_elevation(Pz, side) - g["max_deg"]) * band * apart


def palm_guard(name, clip):
    """Faz 4e: karın önünde tek başına avuç yukarı duran el ("tepsi") olmasın: ön kol kendi ekseni çevresinde
    içe döner (yarısı ön kolda, yarısı elde; bilek yerinde kalır). Düzeltme zamanda genişletilip yumuşatılır."""
    N = len(clip)
    pairs = (("Left", "Right"), ("Right", "Left"))
    ex = {s_: np.zeros(N) for s_, _ in pairs}
    for i in range(N):
        _, Pz = fk(clip[i])
        for s_, o_ in pairs:
            ex[s_][i] = palm_excess(Pz, s_, o_)
    ker = np.exp(-0.5 * (np.arange(-7, 8) / 2.5) ** 2)
    ker /= ker.sum()
    report = []
    for s_, o_ in pairs:
        if ex[s_].max() < 0.2:
            continue
        wide = np.array([ex[s_][max(0, i - 5):i + 6].max() for i in range(N)])
        need = np.convolve(np.pad(wide, 7, mode="edge"), ker, mode="valid")
        fa, hd = P + s_ + "ForeArm", P + s_ + "Hand"
        worst = 0.0
        for i in range(N):
            ang = float(need[i])
            for _ in range(3):
                if ang < 0.05:
                    break
                W, Pz = fk(clip[i])
                axis = (Pz[hd] - Pz[fa]).normalized()
                base = palm_elevation(Pz, s_)
                best = None
                for sg in (1.0, -1.0):
                    R = Matrix.Rotation(math.radians(sg * ang), 3, axis)
                    tq = clip[i].copy()
                    Rh = Matrix.Rotation(math.radians(sg * ang * 0.5), 3, axis)
                    rot_world(tq, fa, Rh)
                    rot_world(tq, hd, Rh)
                    el = palm_elevation(fk(tq)[1], s_)
                    if best is None or el < best[0]:
                        best = (el, tq)
                clip[i] = best[1]
                _, Pz = fk(clip[i])
                ang = palm_excess(Pz, s_, o_)          # kalan (ör. eksen avuç normaline dik değilse)
            worst = max(worst, palm_excess(fk(clip[i])[1], s_, o_))
        report.append("%s en çok %.0f° düzeltme, kalan %.1f°" % (s_[0], wide.max(), worst))
    print("AVUÇ %-13s %s" % (name, " | ".join(report) if report else "düzeltme yok"))


HAND_CAM = Vector(FR.camera(FR.PREVIEW_CAM)[0])
HINGE = {}


def learn_hinge():
    """Dirsek menteşe ekseni, üst kolun kendi çerçevesinde (idle pozundan; Unity HandSemantics.Rig.LearnHinge)."""
    W, Pz = fk(IDLE)
    for s_ in SIDES.values():
        u = (Pz[P + s_ + "ForeArm"] - Pz[P + s_ + "Arm"]).normalized()
        d = (Pz[P + s_ + "Hand"] - Pz[P + s_ + "ForeArm"]).normalized()
        HINGE[s_] = W[P + s_ + "Arm"].inverted() @ u.cross(d).normalized()


def hand_state(W, Pz, side):
    """Avuç normali n (eklem çerçevesi: parmak kökleri düzlemine dik, avuç içine), parmak yönü f, avuç merkezi c,
    ön kol ekseni d ve ön kol burulması (derece; pronasyon -, supinasyon +, avuç içe = 0)."""
    s = 1.0 if side == "Right" else -1.0
    f, a, u, c = palm_frame(Pz, side)
    S_, E_, Wr_ = Pz[P + side + "Arm"].copy(), Pz[P + side + "ForeArm"].copy(), Pz[P + side + "Hand"].copy()
    st = dict(n=-s * u, f=f, a=a, u=u, c=c, s=s, S=S_, E=E_, Wr=Wr_, h=hinge_axis(W, side, S_, E_, Wr_))
    return _twist(st)


def hinge_axis(W, side, S_, E_, Wr_):
    """Dirsek menteşesi: dirsek bükükken üst kol x ön kol (geometrik; Unity Humanoid dirseği saf menteşedir, Blender
    kolundaki menteşe dışı dönüşü üst kol burulmasına taşır, bu yüzden Unity'deki ölçü bununla aynı çıkar); kol
    düze yakınken (< 10-25°) üst kolun çerçevesinde idle'dan öğrenilmiş eksene geçer."""
    ua, d = (E_ - S_).normalized(), (Wr_ - E_).normalized()
    hl = W[P + side + "Arm"] @ HINGE[side]
    hl = (hl - d * hl.dot(d)).normalized()
    hg = ua.cross(d)
    w = smooth((math.degrees(ua.angle(d)) - 10.0) / 15.0) if hg.length > 1e-6 else 0.0
    if w <= 0.0:
        return hl
    h = hg.normalized() * w + hl * (1.0 - w)
    return h.normalized() if h.length > 1e-6 else hl


def _twist(st):
    s, n = st["s"], st["n"]
    d = (st["Wr"] - st["E"]).normalized()
    h = st["h"]
    ref = -s * (h - d * h.dot(d)).normalized()
    nn = (n - d * n.dot(d)).normalized()
    st["d"] = d
    st["tw"] = s * math.degrees(math.atan2(ref.cross(nn).dot(d), ref.dot(nn)))
    return st


def _body_dir(Pz, c):
    hips, neck = Pz[P + "Hips"], Pz[P + "Neck"]
    ax = neck - hips
    k = max(0.0, min(1.0, (c - hips).dot(ax) / ax.length_squared))
    return (hips + ax * k - c).normalized()


def _rotv(v, axis, ang):
    """v'yi axis (birim) çevresinde ang (radyan) döndür (Rodrigues)."""
    ca, sa = math.cos(ang), math.sin(ang)
    return v * ca + axis.cross(v) * sa + axis * axis.dot(v) * (1 - ca)


def contract_turn(st, kind, Pz, side, other, lim, still=True):
    """Sözleşmeyi sağlayan en küçük ön kol döndürmesi (derece, burulmaya eklenecek; |burulma| <= twist kalır).
    Döndürülen (açı, sağlandı mı, puan, (alt, üst)): alt/üst = açıyı içeren kesintisiz uygun döndürme aralığı.
    Sağlanamıyorsa puanı en yüksek olan açı ve (açı, açı). Yalnız open/present."""
    d, c, s = st["d"], st["c"], st["s"]
    cam = (HAND_CAM - c).normalized()
    body = _body_dir(Pz, c)
    board = (Vector(C.BOARD_POINT) - c).normalized()
    hz, sz = Pz[P + "Hips"].z, Pz[P + "Spine2"].z
    _, _, _, oc = palm_frame(Pz, other)
    # "tepsi" (palm_guard, TeacherPalmTests): karın hizasında, öbür elden ayrı ve DURAN el avucu fazla yukarı açmasın
    tray = still and (hz - 0.10 < c.z < sz + 0.05) and (c - oc).length > C.PALM_GUARD["apart"]
    tw = st["tw"]
    lo_t, hi_t = int(math.ceil(-lim["twist"] - tw)), int(math.floor(lim["twist"] - tw))
    cand = list(range(max(-180, lo_t), min(180, hi_t) + 1, 2))
    okv, scv = [], []
    for dt in cand:
        ang = math.radians(s * dt)          # burulma s*açı kadar değişir
        n = _rotv(st["n"], d, ang)
        if kind == "open":
            sc = n.z + n.dot(cam)
            ok = sc >= lim["open"] and n.dot(body) <= lim["body"] and n.z >= -lim["down"]
        elif kind == "offer":                   # encourage: avuç YUKARI, hafif öğrenciye
            sc = n.z + 0.5 * n.dot(cam)
            ok = n.z >= lim["offer_up"] and n.dot(cam) >= lim["offer_cam"] and n.dot(body) <= lim["body"]
        else:
            sc = max(n.dot(cam), n.dot(board))           # açık avuç öğrenciye ya da tahtaya sunar
            ok = sc >= lim["present"] and n.dot(body) <= lim["body"]
        if ok and tray:
            f, a, u = (_rotv(st[x], d, ang) for x in ("f", "a", "u"))
            el = max(math.degrees(math.asin(max(-1.0, min(1.0, (f * x + a * y + u * z).normalized().z))))
                     for x, y, z in (nf[side] for nf in C.PALM_NF.values()))
            ok = el <= lim["tray"]
        okv.append(ok)
        scv.append(sc - 0.5 * max(0.0, n.dot(body) - lim["body"]) - 0.5 * max(0.0, -n.z - lim["down"]))
    if not cand:
        return 0.0, False, -9.0, (0.0, 0.0)
    good = [i for i, ok in enumerate(okv) if ok]
    if not good:
        if os.environ.get("HC_WHY"):
            rows = []
            for dt in cand[::5]:
                n = _rotv(st["n"], d, math.radians(s * dt))
                rows.append("%+d:sc%.2f b%.2f z%.2f" % (dt, n.z + n.dot(cam), n.dot(body), n.z))
            print("HCW %s tw %+.0f tray %d cz %.3f sz %.3f | %s" % (side[0], tw, tray, c.z, sz, " ".join(rows)))
        i = int(np.argmax(scv))
        return float(cand[i]), False, scv[i], (float(cand[i]), float(cand[i]))
    i = min(good, key=lambda j: abs(cand[j]))
    lo = hi = i
    while lo > 0 and okv[lo - 1]:
        lo -= 1
    while hi < len(cand) - 1 and okv[hi + 1]:
        hi += 1
    return float(cand[i]), True, scv[i], (float(cand[lo]), float(cand[hi]))


def _flex_state(st, phi):
    """El bilekte kendi a ekseni (serçe->işaret) çevresinde phi derece döner (bilek fleksiyonu/ekstansiyonu)."""
    if phi == 0:
        return st
    out = dict(st)
    r = math.radians(phi)
    for k in ("n", "f", "u"):
        out[k] = _rotv(st[k], st["a"], r)
    return _twist(out)


def _flex_of(st):
    """Bilek fleksiyonu (derece, wrist_angles ile aynı tanım, doğal dinlenmeye göre)."""
    y, a, d = st["f"], st["a"], st["d"]
    nw = a.cross(y) if st["s"] < 0 else y.cross(a)
    return math.degrees(math.atan2(d.dot(nw), d.dot(y))) - WRIST_REST["Right" if st["s"] > 0 else "Left"][0]


def contract_flex(st, kind, Pz, side, other, lim, still):
    """Burulma sınırı içinde sağlanamayan tutuşta en küçük bilek fleks/ekstansiyon değişimi (|fleks| <= flex kalır):
    ör. avuç yukarı elde parmak uçları hafif kalkar, avuç öğrenciye döner."""
    f0 = _flex_of(st)
    fmax = lim["offer_flex"] if kind == "offer" else lim["flex"]   # encourage: bilek ekstansiyonu <= 20° kalsın (tutuşun kendi ekstansiyonu ~14°)
    for k in range(5, int(lim["flex_turn"]) + 1, 5):
        for sg in (1, -1):
            st2 = _flex_state(st, sg * k)
            if abs(_flex_of(st2)) > fmax and abs(_flex_of(st2)) > abs(f0):
                continue
            if contract_turn(st2, kind, Pz, side, other, lim, still)[1]:
                return float(sg * k)
    return 0.0


def _flex_hand(q, side, phi):
    if abs(phi) < 1e-4:
        return
    hd = P + side + "Hand"
    W, Pz = fk(q)
    _, a, _, _ = palm_frame(Pz, side)
    set_world(q, W, hd, Matrix.Rotation(math.radians(phi), 3, a) @ W[hd])


def _turn_forearm(q, side, deg):
    """Ön kol + el, ön kol ekseni çevresinde (yarısı ön kolda, yarısı elde; palm_guard gibi): burulma deg kadar
    değişir, el konumu, bilek fleks/sapması ve parmakların ele göre duruşu değişmez."""
    if abs(deg) < 1e-4:
        return
    fa, hd = P + side + "ForeArm", P + side + "Hand"
    s = 1.0 if side == "Right" else -1.0
    _, Pz = fk(q)
    axis = (Pz[hd] - Pz[fa]).normalized()
    R = Matrix.Rotation(math.radians(s * deg * 0.5), 3, axis)
    rot_world(q, fa, R)
    rot_world(q, hd, R)


def _spread(want, full, N):
    """İşaretli istek dizisini zamanda genişletir ve yumuşatır; tam ağırlıklı karelerde isteğin tamamı kalır."""
    wide = np.array([max(want[max(0, i - 5):i + 6], key=abs) for i in range(N)])
    ker = np.exp(-0.5 * (np.arange(-7, 8) / 2.5) ** 2)
    ker /= ker.sum()
    out = np.convolve(np.pad(wide, 7, mode="edge"), ker, mode="valid")
    out[full] = np.where(np.abs(want[full]) > np.abs(out[full]), want[full], out[full])
    return out


def fade_weights(N, lim):
    """GestureController'ın jest katmanı ağırlığı (kare başına): açılışta layer_fade sn smoothstep ile 0 -> 1, klibin
    sonuna cross_fade sn kala (IsFinished) yine layer_fade sn'de 1 -> 0; klip son karesinde bekler. Sonuna eklenen
    kareler katman kapanırken son karenin çizdiği yoldur."""
    lf = lim["layer_fade"] * C.FPS
    L = (N - 1) / C.FPS
    kE = int(math.ceil((1.0 - min(0.5, lim["cross_fade"] / max(L, 1e-3))) * (N - 1)))
    M = max(N, kE + int(math.ceil(lf)) + 2)
    w = np.zeros(M)
    for k in range(M):
        a = min(1.0, k / lf)
        if k >= kE:
            a = min(a, max(0.0, 1.0 - (k - kE) / lf))
        w[k] = a * a * (3 - 2 * a)
    return w


def plan_twist(target, lo, hi, idle, lim, soft):
    """Kareden kareye burulma planı (Viterbi, 1° ızgara): |burulma| <= twist ve klipte adım <= step (sert); Unity'de
    çalışırken katman ağırlığıyla karışmış burulma idle + w*(x - idle) de adım <= runtime_step (sert; açılış/kapanış
    geçişi hareketi hızlandırır); sözleşme aralıkları [lo, hi] ve uçlar yumuşak (çok büyük ağırlık), hedefe yakınlık
    ve yumuşaklık küçük ağırlık."""
    N = len(target)
    tw_lim, sc, sr = lim["twist"], lim["step"], lim["runtime_step"]
    g = np.arange(-int(tw_lim), int(tw_lim) + 1, dtype=float)
    G = len(g)
    w = fade_weights(N, lim)
    D = g[None, :] - g[:, None]                       # [önceki, sonraki]
    def node(i):
        c = 0.02 * (g - target[i]) ** 2
        out = np.maximum(0.0, lo[i] - g) + np.maximum(0.0, g - hi[i])
        return c + soft[i] * out ** 2
    cost = node(0)
    back = np.zeros((N, G), dtype=np.int32)
    for i in range(1, N):
        yr = idle + w[i - 1] * (g - idle)             # önceki karenin Unity'deki burulması
        yn = idle + w[i] * (g - idle)
        ok = (np.abs(D) <= sc + 1e-6) & (np.abs(yn[None, :] - yr[:, None]) <= sr + 1e-6)
        tot = np.where(ok, cost[:, None] + 0.3 * D ** 2, np.inf)
        back[i] = np.argmin(tot, axis=0)
        cost = tot[back[i], np.arange(G)] + node(i)
    if not np.isfinite(cost).any():
        return None
    j = int(np.argmin(cost))
    path = np.zeros(N, dtype=np.int32)
    for i in range(N - 1, -1, -1):
        path[i] = j
        j = back[i, j]
    return g[path]


def rate_limit(x, lo, hi, step, iters=600):
    """x: istenen dizi; lo/hi: kare başına izinli aralık. Kareden kareye |fark| <= step olan, aralıklar içinde, x'e yakın
    dizi: aralıklardan türeyen alt/üst zarfa kırpılır (zarflar step-Lipschitz), sonra aşan komşu çiftler ortalamaya
    çekilir (zarf içinde kalır). Aralıklar birbiriyle çelişirse zarfların ortası."""
    x = np.array(x, float)
    N = len(x)
    dist = np.abs(np.arange(N)[:, None] - np.arange(N)[None, :]) * step
    up = (np.asarray(hi, float)[None, :] + dist).min(1)
    dn = (np.asarray(lo, float)[None, :] - dist).max(1)
    mid = 0.5 * (up + dn)
    up, dn = np.maximum(up, mid), np.minimum(dn, mid)
    x = np.clip(x, dn, up)
    for _ in range(iters):
        if np.abs(np.diff(x)).max() <= step + 1e-3:
            break
        for par in (0, 1):
            j = np.arange(par, N - 1, 2)
            dl = x[j + 1] - x[j]
            ex = np.maximum(0.0, np.abs(dl) - step) * np.sign(dl) * 0.5
            x[j] += ex
            x[j + 1] -= ex
    return x


def hand_contract(name, clip, lim=None):
    """Faz 7d: el yönü sözleşmesi (C.HAND_CONTRACT; Unity TeacherWristHandSemanticsTests aynı ölçüyle denetler).
    (1) Jest karelerinde (el idle konumundan uzakta ve dinlenme yüksekliğinin üstünde) avuç sözleşmeye gelir:
    open = avuç yukarı/öğrenciye, gövdeye ve aşağı değil; present = kameraya/tahtaya; ön kol ekseni çevresinde (yarısı
    ön kolda, yarısı elde) burulma sınırı içinde kalan en küçük döndürmeyle. Döndürme zamanda genişletilip yumuşatılır
    (avuç el yola çıkarken döner, varınca hazır). (2) Tüm karelerde |burulma| <= twist (ters dönmüş el en kısa yoldan
    geri), (3) kareden kareye burulma adımı <= step: jest karelerinin uygun burulma aralıklarından türeyen zarf + komşu
    ortalaması. El konumu, bilek fleks/sapması ve parmakların ele göre duruşu değişmez. Burulma sınırı içinde
    sağlanamayan tutuşta önce bilek fleks/ekstansiyonu en az değişir (insan sınırı içinde: ör. avuç yukarı elde parmak
    uçları hafif kalkar, avuç öğrenciye döner); yine sağlanamayanlar raporlanır."""
    lim = lim or C.HAND_LIMIT
    if not HINGE:
        learn_hinge()
    kind = C.HAND_CONTRACT.get(name.split("/")[0], "rest")
    N = len(clip)
    Wi, Pi = fk(IDLE)
    taper = np.array([smooth(min(i, N - 1 - i) / 6.0) for i in range(N)])
    report = []
    for side, other in (("Right", "Left"), ("Left", "Right")):
        rest_st = hand_state(Wi, Pi, side)
        rest_c, idle_tw = rest_st["c"], rest_st["tw"]
        poses = [fk(clip[i]) for i in range(N)]
        sts = [hand_state(W, Pz, side) for W, Pz in poses]
        dist = np.array([(st["c"] - rest_c).length for st in sts])
        dmax = dist.max()
        gw = np.zeros(N)
        cs = np.array([tuple(st["c"]) for st in sts])
        vel = np.linalg.norm(np.gradient(cs, axis=0), axis=1) * C.FPS
        # duran el: hızı tray_v'nin altında kalan en az tray_n karelik dizinin (+-2 kare) içinde
        slow = vel < lim["tray_v"]
        still = np.zeros(N, bool)
        i = 0
        while i < N:
            j = i
            while j < N and slow[j]:
                j += 1
            if j - i >= lim["tray_n"]:
                still[max(0, i - 2):min(N, j + 2)] = True
            i = max(j, i + 1)
        if kind in ("open", "offer", "present") and dmax >= 0.12:
            for i in range(N):
                # jest karesi = tutuş: el idle'dan uzakta (>= hold_d * en uzak), dinlenme yüksekliğinin üstünde ve
                # yavaş (<= hold_v m/s); burada paylı (Unity testi sınırın kendisini denetler)
                h = smooth((sts[i]["c"].z - (rest_c.z - lim["hold_z"] - 0.05)) / 0.03)
                v = smooth((lim["hold_v"] + 0.25 - vel[i]) / 0.15)
                gw[i] = smooth((dist[i] / dmax - lim["hold_d"] + 0.15) / 0.1) * h * v
        full = gw >= 1.0
        # Unity'de örnekleme bir kare kayabilir: tutuşun iki yanındaki 2 kare de (el yola çıkmışsa) tam sayılır
        near = full.copy()
        for k in (1, 2):
            near[k:] |= full[:-k]
            near[:-k] |= full[k:]
        full = full | (near & (gw > 0.0))
        flex = np.zeros(N)
        for i in np.nonzero(full)[0]:
            if not contract_turn(sts[i], kind, poses[i][1], side, other, lim, still[i])[1]:
                flex[i] = contract_flex(sts[i], kind, poses[i][1], side, other, lim, still[i])
        if np.abs(flex).max() > 0:
            flex = _spread(flex, full, N) * taper
            for i in range(N):
                _flex_hand(clip[i], side, float(flex[i]))
            poses = [fk(clip[i]) for i in range(N)]
            sts = [hand_state(W, Pz, side) for W, Pz in poses]
        want = np.zeros(N)
        miss = 0
        tw0 = np.array([st["tw"] for st in sts])      # (-180, 180]: anatomik aralık dışı = ters dönmüş el
        lo = np.full(N, -lim["twist"])
        hi = np.full(N, lim["twist"])
        for i in np.nonzero(gw > 0.0)[0]:
            dt, ok, _, (a_, b_) = contract_turn(sts[i], kind, poses[i][1], side, other, lim, still[i])
            want[i] = dt
            if full[i]:
                lo[i], hi[i] = tw0[i] + a_, tw0[i] + b_
                miss += not ok
        turn = _spread(want, full, N) * taper
        tw = np.clip(tw0 + turn, -lim["twist"], lim["twist"])
        tw[0], tw[-1] = tw0[0], tw0[-1]       # uçlar idle'a yakın (sözleşme aralıkları önce gelir)
        soft = np.where(full, 50.0, 0.0)
        soft[0] = soft[-1] = 50.0
        lo[0] = hi[0] = tw[0]
        lo[-1] = hi[-1] = tw[-1]
        plan = plan_twist(tw, lo, hi, idle_tw, lim, soft)
        tw = plan if plan is not None else rate_limit(tw, lo, hi, lim["step"])
        delta = (tw - tw0 + 180.0) % 360.0 - 180.0      # en kısa döndürme (ters dönmüş el en kısa yoldan geri)
        for i in range(N):
            _turn_forearm(clip[i], side, float(delta[i]))
        after = np.array([hand_state(*fk(clip[i]), side)["tw"] for i in range(N)])
        if os.environ.get("HC_DEBUG"):
            for i in range(N):
                print("HCD %s %s %3d gw %.2f v %.2f want %+6.1f tw0 %+6.1f plan %+6.1f after %+6.1f" % (
                    name, side[0], i, gw[i], vel[i], want[i], tw0[i], tw[i], after[i]))
        wf = fade_weights(N, lim)
        rt = idle_tw + wf * (np.concatenate([after, np.full(len(wf) - N, after[-1])]) - idle_tw)
        report.append("%s bilek en çok %.0f°, döndürme en çok %.0f°, burulma %+.0f..%+.0f, adım %.1f (Unity %.1f)%s" % (
            side[0], np.abs(flex).max(), np.abs(delta).max(), after.min(), after.max(), np.abs(np.diff(after)).max(),
            np.abs(np.diff(rt)).max(),
            (", sağlanamayan %d kare" % miss) if miss else ""))
    print("EL %-15s %-7s %s" % (name, kind, " | ".join(report)))


def flow(clip, sigma=1.6):
    """Anahtarlı klipleri akıcılaştırır: (1) kemik başına zamanda Gauss yumuşatma (anahtarlarda tam durma olmasın),
    (2) zincir boyunca gecikme (örtüşen hareket), (3) uçlar yine idle."""
    N = clip.shape[0]
    out = clip.copy()
    r = int(3 * sigma)
    ker = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    ker /= ker.sum()
    for b in range(len(ORDER)):
        qs = clip[:, b].copy()
        for f in range(1, N):
            if np.dot(qs[f], qs[f - 1]) < 0:
                qs[f] = -qs[f]
        pad = np.pad(qs, ((r, r), (0, 0)), mode="edge")
        sm = np.stack([np.convolve(pad[:, c], ker, "valid") for c in range(4)], 1)
        sm /= np.linalg.norm(sm, axis=1, keepdims=True)
        L = LAG[b]
        if L > 0:
            sm = np.array([_qsample(sm, max(0.0, f - L)) for f in range(N)])
        out[:, b] = sm
    return edge_blend(out, 4, lag=False)


def _qsample(qs, t):
    i0 = int(math.floor(t))
    i1 = min(i0 + 1, len(qs) - 1)
    return np.array(slerp_q(qs[i0], qs[i1], t - i0))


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

# Faz 7d (inceleme): eklem açısıyla tanımlı el pozları (C.HAND_POSES). Parmak bükümü (fleksiyon) her eklemde, o
# parmağın kendi bükülme ekseninde (proksimal falanks x avuç normali; yana açılma hariç) ölçülür: MCP = metakarp
# çizgisi (bilek -> parmak kökü) ile proksimal falanks, PIP = proksimal ile orta, DIP = orta ile uç falanks
# (uç yönü kemiğin kendi ekseni). + avuca doğru. Unity HandSemantics.FingerFlex aynı tanımı kullanır.
FINGER_NAMES = ("Index", "Middle", "Ring", "Pinky")


def _finger_chain(side, W, Pz, fn):
    """Parmağın eklem noktaları ve uç: [bilek, kök, orta, uç eklem, parmak ucu]."""
    b = [P + side + "Hand" + fn + str(k) for k in (1, 2, 3)]
    tip = Pz[b[2]] + W[b[2]] @ Vector((0.0, FINGER_TIP[side][fn], 0.0))
    return [Pz[P + side + "Hand"]] + [Pz[n] for n in b] + [tip]


def finger_flex(side, W, Pz):
    """{parmak: (MCP, PIP, DIP)} derece, avuca doğru +."""
    _, palm = rest_hand_axes(side, W, Pz)
    out = {}
    for fn in FINGER_NAMES:
        c = _finger_chain(side, W, Pz, fn)
        seg = [c[i + 1] - c[i] for i in range(4)]
        k = seg[1].cross(palm).normalized()     # bükülme ekseni: + dönüş parmağı avuca doğru götürür
        fl = []
        for i in range(3):
            a, b = seg[i] - k * seg[i].dot(k), seg[i + 1] - k * seg[i + 1].dot(k)
            fl.append(math.degrees(math.atan2(a.cross(b).dot(k), a.dot(b))))
        out[fn] = tuple(fl)
    return out


FINGER_TIP = {s: {fn: ((MW @ RIG.data.bones[P + s + "Hand" + fn + "3"].tail_local)
                       - (MW @ RIG.data.bones[P + s + "Hand" + fn + "3"].head_local)).length for fn in FINGER_NAMES}
              for s in SIDES.values()}
FLEX_REST = {s: finger_flex(s, _W0, _P0) for s in SIDES.values()}
print("PARMAK DINLENME", {s: {f: tuple(round(x, 1) for x in v) for f, v in d.items()} for s, d in FLEX_REST.items()})


def hand_pose(side, spec):
    """C.HAND_POSES tarifi -> {kemik: yerel dönüş}. flex: {parmak: (MCP, PIP, DIP)} hedef bükümleri (dinlenme
    iskeletinden her eklem kendi bükülme ekseninde döndürülür), spread: parmakların orta parmağa göre yana açılma
    açısının dinlenmeye oranı (1 = dinlenme iskeleti, 0 = bitişik), thumb:
    başparmağın idle kıvrımına oranı (curl_q)."""
    _, palm = rest_hand_axes(side, _W0, _P0)
    out = {}
    cm = _finger_chain(side, _W0, _P0, "Middle")
    m = cm[2] - cm[1]
    m = (m - palm * m.dot(palm)).normalized()
    for fn in FINGER_NAMES:
        c = _finger_chain(side, _W0, _P0, fn)
        k = (c[2] - c[1]).cross(palm).normalized()
        # yana açılma: proksimal falanksın orta parmağa göre açısı (avuç düzleminde) spread oranına iner
        p_ = c[2] - c[1]
        p_ = (p_ - palm * p_.dot(palm)).normalized()
        abd = math.atan2(m.cross(p_).dot(palm), m.dot(p_))
        for j in range(3):
            n = P + side + "Hand" + fn + str(j + 1)
            d = math.radians(spec["flex"][fn][j] - FLEX_REST[side][fn][j])
            R = Matrix.Rotation(d, 3, k)
            if j == 0:
                R = Matrix.Rotation(-(1.0 - spec["spread"]) * abd, 3, palm) @ R
            out[n] = (_W0[n].inverted() @ R @ _W0[n]).to_quaternion()[:]
    for n in FINGERS:
        if n.startswith(P + side + "HandThumb"):
            out[n] = curl_q(MOCAP_IDLE[IDX[n]], spec["thumb"])
    return out


HAND_POSE = {name: {s: hand_pose(s, sp) for s in SIDES.values()} for name, sp in C.HAND_POSES.items()}


def finger_quats(k, side):
    """Kol tarifindeki parmak değeri -> {kemik: yerel dönüş}. k: sayı (0 = dinlenme iskeleti, 1 = idle gevşek, >1
    yumruk; başparmak en çok 1,5), C.HAND_POSES adı ya da iki değerin karışımı ("mix", a, b, u)."""
    if isinstance(k, tuple):
        qa, qb = finger_quats(k[1], side), finger_quats(k[2], side)
        return {n: slerp_q(qa[n], qb[n], k[3]) for n in qa}
    if isinstance(k, str):
        return HAND_POSE[k][side]
    return {n: curl_q(MOCAP_IDLE[IDX[n]], min(k, 1.5) if "Thumb" in n else k)
            for n in FINGERS if n.startswith(P + side)}


def chest_to_world(W, Pz, v, space, is_dir=False):
    v = Vector(v)
    if space == "head":
        # baş uzayı (Head kemiğinin başına ve dönüşüne göre): çeneye el gibi yüze bağlı hedefler
        d = W[P + "Head"] @ REST_W[P + "Head"].inverted()
        return d @ v if is_dir else Pz[P + "Head"] + d @ v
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


def side_arm_spec(side):
    """Faz 4d: boşta kalan kol (diğer el jest yaparken): Rocketbox mocap duruşundaki gibi gövde yanında sarkar,
    avuç içe (uyluğa) dönük, parmaklar idle'daki gibi gevşek kıvrık. Duruş (omuz aşağı/geri) uygulanır;
    C.SIDE_OFS ile kıyafetten biraz uzak tutulur (x dışa, y öne, z yukarı; göğüs uzayı)."""
    q = MOCAP_IDLE.copy()
    keep_fixed_upright(q)
    posture(q)
    W, Pz = fk(q)
    d = W[P + "Spine2"] @ REST_W[P + "Spine2"].inverted()
    di = d.inverted()
    M = W[P + side + "Hand"] @ HAND_OFS[side].inverted()
    fwd, palm = M.col[1], M.col[2]
    palm_c = Pz[P + side + "Hand"] + fwd * PALM_D[side]
    elbow = Pz[P + side + "ForeArm"] - Pz[P + side + "Arm"]
    pos = di @ (palm_c - Pz[P + "Spine2"])
    ox, oy, oz = C.SIDE_OFS
    pos += Vector(((ox if side == "Left" else -ox), oy, oz))
    return dict(pos=tuple(pos), fwd=tuple(di @ fwd), palm=tuple(di @ palm), pole=tuple(di @ elbow),
                fingers=C.SIDE_FINGERS, space="chest")


SIDE_ARM = {s: side_arm_spec(s) for s in SIDES.values()}
print("YAN KOL", {k: {f: tuple(round(x, 3) for x in v[f]) for f in ("pos", "fwd", "palm", "pole")} for k, v in SIDE_ARM.items()})


def arm_target(t, side):
    """Klip tarifindeki kol hedefi: dict ya da "side" (gövde yanında sarkan kol)."""
    if isinstance(t, str) and t == "side":
        return dict(SIDE_ARM[side])
    if t.get("space") == "abs":
        # Faz 7: mutlak dünya konumu (tahtadaki nokta): "world" uzayı göğüs dinlenme başına göredir
        return dict(t, space="world", pos=tuple(Vector(t["pos"]) - CHEST_REST))
    return dict(t)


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
    fa, fb = a.get("fingers"), b.get("fingers")
    if fa is None or fb is None:
        out["fingers"] = fb if fa is None else fa
    elif isinstance(fa, (int, float)) and isinstance(fb, (int, float)):
        out["fingers"] = fa + (fb - fa) * u
    else:   # eklem açılı el pozu (C.HAND_POSES) ile karışım
        out["fingers"] = ("mix", fa, fb, u)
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
    for n, v in finger_quats(k, side).items():
        q[IDX[n]] = v


def solve_arm_limited(q, side, spec, iters=4):
    """Faz 7c: IK hedefli kol (jest anahtarları, arm_ik): tarifteki el yönü bileği insan dışı açıya zorlarsa (ör.
    çeneye dokunan elde 60-80° sapma) el bilek sınırına (C.WRIST_LIMIT) çekilir ve kol, AVUÇ MERKEZİ hedefte kalacak
    şekilde yeniden çözülür: bilek kırılmaz, el ön kolun devamı olur, temas noktası (çene, göğüs) yerinde kalır.
    Çakışma itmesi ve kadraj düz solve_arm kullanır (yakınsar); bilek sınırı onlardan sonra wrist_limit ile gelir."""
    lim = C.WRIST_LIMIT
    solve_arm(q, side, spec)
    sp = "chest" if spec["space"] == "chest" else "world"
    for _ in range(iters):
        (f0, d0), (f1, d1) = wrist_limit_frame(q, side, lim)
        if abs(f0 - f1) < 0.5 and abs(d0 - d1) < 0.5:
            break
        W, Pz = fk(q)
        M = W[P + side + "Hand"] @ HAND_OFS[side].inverted()
        fwd, palm = M.col[1], M.col[2]
        if sp == "chest":
            di = (W[P + "Spine2"] @ REST_W[P + "Spine2"].inverted()).inverted()
            fwd, palm = di @ fwd, di @ palm
        s2 = dict(spec, fwd=tuple(fwd), palm=tuple(palm), fingers=None)
        solve_arm(q, side, s2)
    wrist_limit_frame(q, side, lim)


def _soft(x, limit, knee):
    """Yumuşak sınır: |x| <= knee aynen, üstü limit'e asimptotik yaklaşır (sürekli ve türevi sürekli)."""
    ax = abs(x)
    if ax <= knee:
        return x
    if limit <= knee:
        return math.copysign(limit, x)   # sert sınır (diz = sınır)
    return math.copysign(knee + (limit - knee) * math.tanh((ax - knee) / (limit - knee)), x)


def wrist_now(W, Pz, side):
    g = lambda k: Pz[P + side + k]  # noqa: E731
    fl, dv = wrist_angles(side, g("ForeArm"), g("Hand"), g("HandMiddle1"), g("HandIndex1"), g("HandPinky1"))
    r = WRIST_REST[side]
    return fl - r[0], dv - r[1]


def wrist_limit_frame(q, side, lim):
    """Elin ön kola göre fleksiyon/sapmasını yumuşak sınıra çeker. Döndürülen: (önce, sonra).
    Faz 7d: el, ön kol yönünü (dirsek->bilek) kendi çerçevesinde hedef açılara getiren EN KÜÇÜK döndürmeyle döner:
    döndürme ekseni ön kola diktir, ön kol çevresindeki burulma (pronasyon/supinasyon) değişmez. Faz 7c'deki çözüm
    elin a ve n eksenleri çevresinde Newton adımlarıydı; fleks/sapma yalnız iki serbestlik derecesini bağladığından
    üçüncüsü (burulma) serbest kalıyor, büyük sapmada (encourage anahtarı: 76°) ilk adım eli ön kol çevresinde 208°
    çeviriyordu (supinasyon +86° -> pronasyon -122°: el sırtı öğrenciye, parmaklar gövdeye). Konum, ön kol ve
    parmakların ele göre duruşu değişmez."""
    hand = P + side + "Hand"
    W, Pz = fk(q)
    f0, d0 = wrist_now(W, Pz, side)
    r = WRIST_REST[side]
    tf = math.radians(_soft(f0, lim["flex"], lim["flex_knee"]) + r[0])
    td = math.radians(_soft(d0, lim["dev"], lim["dev_knee"]) + r[1])
    for _ in range(3):
        fl, dv = wrist_now(W, Pz, side)
        if abs(fl + r[0] - math.degrees(tf)) < 0.05 and abs(dv + r[1] - math.degrees(td)) < 0.05:
            break
        y = (Pz[P + side + "HandMiddle1"] - Pz[hand]).normalized()
        a = Pz[P + side + "HandIndex1"] - Pz[P + side + "HandPinky1"]
        a = (a - y * a.dot(y)).normalized()
        n = a.cross(y) if side == "Left" else y.cross(a)
        fw = (Pz[hand] - Pz[P + side + "ForeArm"]).normalized()
        # hedef açılardaki ön kol yönü, elin şimdiki çerçevesinde (wrist_angles'ın tersi)
        want = (y + a * math.tan(td) + n * math.tan(tf)).normalized()
        R = want.rotation_difference(fw).to_matrix()   # want -> fw: el döner, ön kol yönü hedef açıya gelir
        set_world(q, W, hand, R @ W[hand])
        W, Pz = fk(q)
    return (f0, d0), wrist_now(W, Pz, side)


def wrist_limit(name, clip, lim=None):
    """Faz 7c: bütün karelerde iki bilek insan sınırında (C.WRIST_LIMIT; Unity TeacherWristRuntimeTests)."""
    lim = lim or C.WRIST_LIMIT
    worst = {s: [0.0, 0.0, 0.0, 0.0] for s in SIDES.values()}
    for i in range(clip.shape[0]):
        for s_ in SIDES.values():
            (f0, d0), (f1, d1) = wrist_limit_frame(clip[i], s_, lim)
            w = worst[s_]
            w[0], w[1] = max(w[0], abs(f0)), max(w[1], abs(d0))
            w[2], w[3] = max(w[2], abs(f1)), max(w[3], abs(d1))
    print("BILEK %-13s " % name + "  ".join("%s fleks %.1f->%.1f sapma %.1f->%.1f" % (s_[0], w[0], w[2], w[1], w[3]) for s_, w in worst.items()))


def wrist_report(name, clip):
    """Yalnız ölçer (değiştirmez): kaydedilen klipte iki bileğin en büyük |fleksiyon| / |sapma|'sı."""
    worst = {s_: [0.0, 0.0] for s_ in SIDES.values()}
    for q in clip:
        W, Pz = fk(q)
        for s_ in SIDES.values():
            fl, dv = wrist_now(W, Pz, s_)
            worst[s_][0] = max(worst[s_][0], abs(fl))
            worst[s_][1] = max(worst[s_][1], abs(dv))
    print("BILEK %-13s " % name + "  ".join("%s fleks %.1f sapma %.1f" % (s_[0], w[0], w[1]) for s_, w in worst.items()))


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
            # arm_keys: bu kolun kendi anahtarları (diğer anahtar karelerinden bağımsız; None = idle)
            ak = spec.get("arm_keys", {}).get(key)
            if ak is not None:
                a, b, u = key_value([(f_, {key: v_}) for f_, v_ in ak], f, key, None)
            else:
                a, b, u = key_value(keys, f, key, None)
            if a is None and b is None:
                continue
            a = IDLE_ARM[side] if a is None else arm_target(a, side)
            b = IDLE_ARM[side] if b is None else arm_target(b, side)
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
            solve_arm_limited(q, side, interp_arm(a, b, u))
        a, b, u = key_value(keys, f, "smile", 0.0)
        smile[f] = a + (b - a) * u
        keep_fixed(q)
        clip[f] = q
    return flow(edge_blend(clip, 3, lag=False)), smile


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
        for _ in range(4):
            need = np.array([overflow_shift(*fk(clip[f]), side) for f in range(N)])
            if os.environ.get("FIT_DEBUG"):
                print("FIT", name, side, "en çok %.3f" % np.abs(need).max(), "kare", int(np.argmax(np.abs(need))))
            if not np.any(need):
                break
            # zarf: ±8 kare içindeki en büyük kaydırma, sonra yumuşatma (titreme olmasın)
            env = np.zeros(N)
            for f in range(N):
                w = need[max(0, f - 8):f + 9]
                env[f] = w[np.argmax(np.abs(w))]
            ker = np.exp(-0.5 * (np.arange(-8, 9) / 4.0) ** 2)
            ker /= ker.sum()
            env = 1.1 * np.convolve(np.pad(env, 8, mode="edge"), ker, mode="valid") * edge_taper(N)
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


# Faz 4b: gerçek ağlarla ölçüm (iki öğretmen; mesh_pen.py). PEN_MESH=0 ile yalnız vekil (hızlı deneme).
PROBE = None
if os.environ.get("PEN_MESH", "1") == "1":
    import mesh_pen  # noqa: E402
    _ART = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "Art", "Characters")
    for _o in bpy.context.scene.objects:          # bu dosyanın ağları (A-poza dönen iskelette bozuk) hesaplanmasın
        if _o.type == 'MESH':
            _o.hide_viewport = True
    PROBE = mesh_pen.Probe([os.path.join(_ART, w, w + ".blend") for w in ("TeacherMale", "TeacherFemale")], ORDER)


def push_out(name, clip, iters=int(os.environ.get("PUSH_ITERS", "4"))):
    N = clip.shape[0]
    total = 0
    for _ in range(iters):
        need = {s: np.zeros((N, 3)) for s in SIDES.values()}
        for f in range(1, N - 1):
            W, Pz = fk(clip[f])
            bvh = torso_bvh(W, Pz)
            mesh = PROBE.needs(clip[f], step=1) if PROBE is not None else {}
            for side in SIDES.values():
                v = penetration(W, Pz, bvh, side)
                if side in mesh and mesh[side][0].length > v.length:
                    v = mesh[side][0]
                need[side][f] = tuple(v)
        done = True
        for side in SIDES.values():
            mag = np.linalg.norm(need[side], axis=1)
            if mag.max() < 0.002:
                continue
            done = False
            total += int((mag > 0.002).sum())
            env = np.zeros((N, 3))
            for f in range(N):
                lo, hi = max(0, f - 5), f + 6
                k = lo + int(np.argmax(mag[lo:hi]))
                env[f] = need[side][k]
            ker = np.exp(-0.5 * (np.arange(-5, 6) / 2.5) ** 2)
            ker /= ker.sum()
            env = np.stack([np.convolve(np.pad(env[:, c], 5, mode="edge"), ker, mode="valid") for c in range(3)], 1)
            env *= 1.15 * edge_taper(N, 2)[:, None]   # tepe kaybını telafi; uç kareler idle (idle temiz)
            for f in range(1, N - 1):
                if np.linalg.norm(env[f]) > 1e-4:
                    solve_arm(clip[f], side, arm_spec_from_pose(clip[f], side, tuple(env[f])))
        if os.environ.get("PEN_DEBUG"):
            print("  itme turu", _, {s_: (round(float(np.linalg.norm(need[s_], axis=1).max()), 4),
                                          int(np.argmax(np.linalg.norm(need[s_], axis=1)))) for s_ in need})
        if done:
            break
    if total:
        print("İTME %-13s %d kare-kol düzeltildi" % (name, total))
    return clip


def mesh_report(name, clip, step=2):
    """İki öğretmende en derin kol-gövde içe geçmesi (mm), gerçek ağlarla."""
    if PROBE is None:
        return
    worst = {}
    for f in range(0, clip.shape[0], step):
        for k, d in PROBE.depth(clip[f]).items():
            if d > worst.get(k, (0.0, -1))[0]:
                worst[k] = (d, f)
    print("İÇE GEÇME %-13s " % name + "  ".join("%s %.1f mm (kare %d)" % (k, 1000 * d, f) for k, (d, f) in worst.items()))


# ------------------------------------------------------------------ çalıştır
results = {}
order_names = ["idle_breathe"] + [n for n in C.CLIPS if n != "idle_breathe"]
for name in order_names:
    spec = C.CLIPS[name]
    if spec["kind"] == "idle":
        results[name] = build_idle(name, spec)
        # Faz 7c: birleşik ellerin dinlenme pozu da bilek sınırında (sağ el ulnar sapması 27,7° idi); bütün klipler
        # bu pozda başlar ve biter
        wrist_limit(name, results[name][0])
        # klipler bu pozda başlar ve biter
        IDLE = results[name][0][0].copy()
        IDLE_ARM = {s: idle_arm_spec(s) for s in SIDES.values()}
    elif spec["kind"] == "mocap":
        results[name] = build_mocap(name, spec)
    else:
        results[name] = build_keys(name, spec, results["idle_breathe"][0])
    if name == "idle_breathe" and PROBE is not None:
        for f in (0, 67):
            nd = PROBE.needs(results[name][0][f], step=1)
            print("IDLE PEN", f, {k: (tuple(round(x, 3) for x in v), round(1000 * d, 1)) for k, (v, d) in nd.items()})
            PROBE.depth(results[name][0][f])
    if name == "idle_breathe" and os.environ.get("PEN_DEBUG"):
        for f in (0, 34, 67, 100):
            W_, P_ = fk(results[name][0][f])
            for sd_ in SIDES.values():
                v_ = penetration(W_, P_, torso_bvh(W_, P_), sd_)
                E_, H_ = P_[P + sd_ + "ForeArm"], P_[P + sd_ + "Hand"]
                print("PEN", f, sd_, "itme %.3f" % v_.length, tuple(round(x, 3) for x in v_),
                      "dirsek", tuple(round(x, 3) for x in E_), "bilek", tuple(round(x, 3) for x in H_))
    if os.environ.get("HEAD_DEBUG"):
        cl_ = results[name][0]
        ys_ = [fk(cl_[f])[1][P + "Head"].y for f in range(0, len(cl_), 5)]
        print("BAŞ %-13s y en çok %.3f en az %.3f (idle %.3f)" % (name, max(ys_), min(ys_), fk(IDLE)[1][P + "Head"].y))
    if os.environ.get("HAND_DEBUG") == name:
        W_, P_ = fk(results[name][0][30])
        print("EL önce", tuple(round(x, 3) for x in P_[P + "RightHand"]))
    if name != "idle_breathe" and (not ONLY or name in ONLY):
        # kadraj ile gövdeye girmeme çelişirse önce kadraj (kılavuz: eller pencerede); kalan küçük
        # temaslar check_clips raporunda izlenir
        fit = C.CLIPS[name].get("fit", True)    # Faz 7: point_board tahtaya uzanır, kadraj ona uyar
        wrist_limit(name + "/ilk", results[name][0])   # Faz 7c: gövde itmesi sınırlı bilekle ölçsün
        for _ in range(2):
            push_out(name, results[name][0])
            if fit:
                fit_frame(name, results[name][0])
        # son söz gövdenin: kadraj itmesi kolu yeniden gövdeye sokmuş olabilir (itme öne eğik: kadraj korunur)
        if PROBE is not None:                      # son itmeler daha çok öne: kadraj kenarına itmesin
            for c_ in PROBE.chars:
                c_.fwd_bias = 2.0
        push_out(name, results[name][0], iters=6)
        if fit:
            fit_frame(name, results[name][0])
        push_out(name, results[name][0], iters=6)
        if PROBE is not None:
            for c_ in PROBE.chars:
                c_.fwd_bias = 0.8
        palm_guard(name, results[name][0])
        wrist_limit(name, results[name][0])
        push_out(name, results[name][0], iters=6)   # bilek döndüyse parmaklar gövdeye girmesin
        mesh_report(name, results[name][0])
    if os.environ.get("HAND_DEBUG") == name:
        W_, P_ = fk(results[name][0][30])
        print("EL sonra", tuple(round(x, 3) for x in P_[P + "RightHand"]))
    if ONLY and name not in ONLY:
        continue
    clip, smile = results[name]
    if name != "idle_breathe":
        # Faz 7: IK dal değişimi burulmaları ve uçlardaki ön kol sıçraması (edge_repair.py)
        clip, _ = ER.despike(clip, ORDER)
        clip = ER.repair(clip, IDLE, ORDER, ER.EDGE_BY_CLIP.get(name, ER.EDGE))
    gaze_lift(name, clip)
    if name != "idle_breathe":
        # Faz 7c: itme (düz kol IK'sı, yakınsıyor) ile bilek sınırı dönüşümlü; son söz bilek sınırının, ardından
        # gerçek ağlarla çakışma ölçülür (check_clips her karede ayrıca denetler)
        for k_ in range(3):
            wrist_limit(name + "/son%d" % k_, clip)
            if PROBE is not None:
                push_out(name + "/son%d" % k_, clip, iters=6)
        if C.CLIPS[name].get("min_bend"):
            min_bend(C.CLIPS[name]["min_bend"], clip)   # sözleşme planı bükük kolun burulmasını görsün
        # Faz 7d: el yönü sözleşmesi (ön kol ekseni çevresinde; bilek açıları değişmez), itme ile dönüşümlü
        for k_ in range(2):
            hand_contract(name + "/el%d" % k_, clip)
            if PROBE is not None:
                push_out(name + "/el%d" % k_, clip, iters=6)
            wrist_limit(name + "/el%d" % k_, clip)
        hand_contract(name + "/el", clip)
        wrist_limit(name + "/son", clip)
        if C.CLIPS[name].get("min_bend"):
            # Faz 7d: itme kolu yeniden düzleştirebildiği için taban en sonda (ön kol menteşe çevresinde döner;
            # burulma ve bilek açıları değişmez); çakışma hemen aşağıda ve check_clips'te ölçülür
            min_bend(C.CLIPS[name]["min_bend"], clip)
        mesh_report(name + "/son", clip, step=1)
    wrist_report(name + "/kayıt", clip)          # kaydedilen klip: itme bilek sınırlı IK ile (solve_arm_limited)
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
