"""Faz 8a: kadın gövdesinde bel, alt karın, yanlar, kalça ve popo hafifçe inceltilir (göğüs altının üstü sabit).

Aşama A'da (build_a_assemble.py) rig taban mesh'e oturtulduktan sonra, kıyafetler (MHCLO) oturtulmadan önce
taban mesh'in köşeleri taşınır: elbise yeni gövdeye MPFB'nin kendi oturtmasıyla uyar. Eklem küpleri (joint-*)
taşınmaz: iskelet, boy ve bütün hareketler aynı kalır.

Yükseklik profilleri (teacher_spec.BODY_SHAPE) leğen eklemi (joint-pelvis) ile göğüs omuru (joint-spine-2)
arasındaki oranla verilir: u = (z - pelvis) / (spine2 - pelvis); u = top göğüs altı hizasıdır. Her profil
(u, değer) noktalarından parça parça smoothstep ile aradeğerlenir (düğümlerde eğim 0, C1 sürekli) ve
`top`un (göğüs altı) üstünde tam olarak 0'dır:
  side   yanlardan daralma oranı: x -> x * (1 - side)      (önden siluet: bel, yanlar, kalça)
  front  ön hattın geri çekilmesi (m): gövdenin ön yarısı kesit merkezine doğru ölçeklenir; en öndeki nokta
         tam bu kadar, kesit merkezindeki (yanlardaki) nokta hiç taşınmaz (alt karın düzleşir)
  back   arka hattın öne çekilmesi (m), aynı biçimde arka yarıda (popo, bel arkası)
Kesit merkezi ve ön/arka derinlik her 1 cm'lik dilimde gövde derisinden (body grubu, kol dışı) ölçülür ve
yumuşatılır. Kol ağırlığı olan köşeler (A-pozunda kalçanın yanında duran eller/ön kollar) taşınmaz.
"""
import numpy as np

ARM_KEYS = ("Shoulder", "Arm", "ForeArm", "Hand")


def _group_mask(obj, name, thr=0.5):
    g = obj.vertex_groups.get(name)
    out = np.zeros(len(obj.data.vertices), bool)
    if g is None:
        return out
    for v in obj.data.vertices:
        for x in v.groups:
            if x.group == g.index and x.weight > thr:
                out[v.index] = True
    return out


def _centre(obj, name):
    co = np.array([v.co for v in obj.data.vertices])
    m = _group_mask(obj, name)
    return co[m].mean(axis=0)


def profile(u, knots, top):
    """knots: [(u, değer), ...] artan u; u >= top -> 0; düğümler arası smoothstep."""
    ks = sorted(knots) + [(top, 0.0)]
    u = np.asarray(u, float)
    out = np.full(u.shape, ks[0][1])
    for (u0, a), (u1, b) in zip(ks, ks[1:]):
        t = np.clip((u - u0) / (u1 - u0), 0.0, 1.0)
        s = t * t * (3 - 2 * t)
        m = (u >= u0) & (u <= u1)
        out[m] = a + (b - a) * s[m]
    out[u >= top] = 0.0
    return out


def apply(basemesh, rig_prefix, cfg):
    """Taban mesh köşelerini cfg'ye göre taşır (yerinde). Döndürür: köşe başına taşıma (m)."""
    me = basemesh.data
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    z_p = _centre(basemesh, "joint-pelvis")[2]
    z_s = _centre(basemesh, "joint-spine-2")[2]
    u = (co[:, 2] - z_p) / (z_s - z_p)
    top = cfg["top"]
    # taşınmayanlar: eklem küpleri ve kol ağırlıklı köşeler
    joint = np.zeros(n, bool)
    for g in basemesh.vertex_groups:
        if g.name.startswith("joint-") or g.name == "JointCubes":
            joint |= _group_mask(basemesh, g.name, 0.0)
    arm_idx = {g.index for g in basemesh.vertex_groups if g.name.startswith(rig_prefix) and
               any(k in g.name for k in ARM_KEYS)}
    arm = np.zeros(n)
    for v in me.vertices:
        arm[v.index] = sum(x.weight for x in v.groups if x.group in arm_idx)
    keep = np.clip(1.0 - arm, 0.0, 1.0) * (~joint)
    # kesit merkezi ve ön/arka yarı derinlik: gövde derisi (kol dışı), 1 cm dilimler, sonra 3 dilim yumuşatma
    body = _group_mask(basemesh, "body") & (arm < 0.3) & (np.abs(co[:, 0]) < cfg.get("torso_halfwidth", 0.25))
    zs = np.arange(co[body, 2].min(), co[body, 2].max() + 0.01, 0.01)
    yc, hf, hb = [], [], []
    for z in zs:
        m = body & (np.abs(co[:, 2] - z) < 0.005)
        if m.sum() < 6:
            yc.append(np.nan), hf.append(np.nan), hb.append(np.nan)
            continue
        f, b = co[m, 1].min(), co[m, 1].max()
        yc.append((f + b) / 2), hf.append((b - f) / 2), hb.append((b - f) / 2)
    yc, hf, hb = (np.array(a) for a in (yc, hf, hb))
    ok = ~np.isnan(yc)
    yc, hf, hb = (np.interp(zs, zs[ok], a[ok]) for a in (yc, hf, hb))
    k = np.ones(3) / 3
    yc, hf, hb = (np.convolve(np.pad(a, 1, mode="edge"), k, "valid") for a in (yc, hf, hb))
    vyc = np.interp(co[:, 2], zs, yc)
    vh = np.interp(co[:, 2], zs, hf)
    side = profile(u, cfg["side"], top)
    front = profile(u, cfg["front"], top)
    back = profile(u, cfg["back"], top)
    new = co.copy()
    new[:, 0] = co[:, 0] * (1.0 - side)
    rel = co[:, 1] - vyc                       # < 0: ön yarı (karakter -Y'ye bakar)
    sf = 1.0 - front / np.maximum(vh, 1e-3)
    sb = 1.0 - back / np.maximum(vh, 1e-3)
    new[:, 1] = vyc + np.where(rel < 0, rel * sf, rel * sb)
    d = (new - co) * keep[:, None]
    co += d
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    mv = np.linalg.norm(d, axis=1)
    print("GÖVDE ŞEKLİ: pelvis z %.3f, spine-2 z %.3f, göğüs altı (u=%.2f) z %.3f; taşınan köşe %d, en çok %.1f mm, "
          "u >= %.2f üstünde en çok %.3f mm"
          % (z_p, z_s, top, z_p + top * (z_s - z_p), int((mv > 1e-6).sum()), mv.max() * 1000, top,
             mv[u >= top].max() * 1000 if (u >= top).any() else 0.0))
    return d
