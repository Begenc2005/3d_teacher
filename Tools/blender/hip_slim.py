"""Faz 8a2: kalçayı belin altında inceltir (elbise; LOD0 ve LOD1 aynı çözümsel alanla).

Alan yalnız z'ye ve köşenin konumuna bağlıdır, bu yüzden iki LOD aynı yüzeye gider:
  yanlar  x' = x * (1 - sx(z))                     (önden siluet; gövde orta düzlemi x = 0)
  arka    y' = y - sb(z) * g(y - cy)               (yandan arka hat; cy = Hips kemiği, g yumuşak rampa:
          g(u) = 0 (u <= 0), u²/(2a) (0 < u < a), u - a/2 (u >= a); önü ve yanların önü değişmez)
sx(z): kalça tepesinde (z_full ve altı) "sx"; etek ucuna doğru "sx_hem"e iner (kalçadan aşağı düz düşsün diye
etek ucu biraz az daralır); z_full'dan z_lock'a smoothstep ile 0'a gider. sb(z) aynı geçişle "sb"den 0'a.
Kilidin (bel) üstünde ve kol ağırlığı 0,5'in üstündeki köşelerde (kollar) hiçbir şey taşınmaz; arada kol ağırlığına
göre azalır. Eğimler (5 mm'de açı) bu düzgün ölçeklemeyle yalnız birkaç onda bir derece değişir.
"""
import numpy as np


def _smoothstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _ramp(u, a):
    u = np.maximum(u, 0.0)
    return np.where(u < a, u * u / (2 * a), u - a / 2)


def profile(z, spec):
    """(sx, sb) z'ye göre."""
    fade = 1.0 - _smoothstep(spec["z_full"], spec["z_lock"], z)
    hem = _smoothstep(spec["z_full"], spec["z_hem"], z)          # z_full -> 0, etek ucu -> 1
    sx = (spec["sx"] + (spec["sx_hem"] - spec["sx"]) * hem) * fade
    sb = spec["sb"] * fade
    return sx, sb


def deform(co, vert_w, cy, spec):
    z = co[:, 2]
    sx, sb = profile(z, spec)
    w = vert_w * (z < spec["z_lock"])
    out = co.copy()
    out[:, 0] = co[:, 0] * (1.0 - sx * w)
    out[:, 1] = co[:, 1] - sb * w * _ramp(co[:, 1] - cy, spec["back_soft"])
    return out


def apply_object(obj, rig, prefix, spec):
    """Blender nesnesine (dinlenme pozu) uygular; taşınan köşelerin maskesini döndürür."""
    import hip_fair as HF
    me = obj.data
    mw = np.array(obj.matrix_world)
    n = len(me.vertices)
    lc = np.empty(n * 3)
    me.vertices.foreach_get("co", lc)
    lc = lc.reshape(-1, 3)
    co = lc @ mw[:3, :3].T + mw[:3, 3]
    arm = HF.arm_weights(obj, prefix)
    vert_w = np.clip(1.0 - arm / 0.5, 0.0, 1.0)
    cy = (rig.matrix_world @ rig.data.bones[prefix + "Hips"].head_local).y
    new = deform(co, vert_w, cy, spec)
    mv = np.linalg.norm(new - co, axis=1)
    inv = np.linalg.inv(mw)
    me.vertices.foreach_set("co", (new @ inv[:3, :3].T + inv[:3, 3]).ravel())
    me.update()
    above = co[:, 2] >= spec["z_lock"]
    print("KALÇA İNCE %s: %d köşe taşındı, en çok %.1f mm; bel kilidi (z %.3f) üstünde en çok %.3f mm"
          % (obj.name, int((mv > 1e-7).sum()), mv.max() * 1000, spec["z_lock"],
             mv[above].max() * 1000 if above.any() else 0.0))
    return mv > 1e-7
