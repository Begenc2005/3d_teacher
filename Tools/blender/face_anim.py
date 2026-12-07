"""Video betiğinin yüz canlandırma mantığı (bpy gerektirmez; test edilebilir).

Göz kırpma Unity'deki BlinkController ile aynıdır: tek bir ağırlık hesaplanır ve iki göze
(eyeBlinkLeft, eyeBlinkRight) birlikte yazılır. Kapanma 60 ms (hızlanarak), kapalı 30 ms,
açılma 120 ms (yumuşak); aralık 2–4,5 sn.
"""
import random

CLOSE, HOLD, OPEN = 0.06, 0.03, 0.12
BLINK_SHAPES = ("eyeBlinkLeft", "eyeBlinkRight")


def blink_curve(elapsed, close=CLOSE, hold=HOLD, open_=OPEN):
    """BlinkController.BlinkCurve ile aynı (0 = açık, 1 = kapalı)."""
    if elapsed <= 0:
        return 0.0
    if elapsed < close:
        x = elapsed / close
        return x * x
    elapsed -= close
    if elapsed < hold:
        return 1.0
    elapsed -= hold
    if elapsed < open_:
        x = 1.0 - elapsed / open_
        return x * x * (3 - 2 * x)
    return 0.0


def blink_times(duration, seed=7, first=0.6, lo=2.0, hi=4.5):
    rng = random.Random(seed)
    out, t = [], first
    while t < duration:
        out.append(t)
        t += rng.uniform(lo, hi)
    return out


def blink_weight(t, times):
    for b in times:
        w = blink_curve(t - b)
        if w > 0:
            return w
    return 0.0


def apply_blink(weights, w):
    """Tek ağırlığı iki göze birlikte yazar (tek göz kırpma yok)."""
    for name in BLINK_SHAPES:
        weights[name] = w
    return weights
