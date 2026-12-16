"""Faz 7a: sınıf dokuları (prosedürel, lisans gerektirmez).

  python3 -I Tools/classroom/make_textures.py Assets/Art/Classroom

- DeskWood.png (512x512, döşenebilir): açık sıcak ceviz/meşe tonu, x boyunca akan damar, ince lif çizgileri ve
  hafif renk dalgalanması. Masa tablası ve ön panel (panel malzemesi biraz koyu).
- WallGradient.png (256x512): çok hafif sıcak kırık beyaz; aşağı doğru yumuşakça koyulaşır, öğretmenin arkasında
  (u 0,56, baş-göğüs hizası) çok hafif aydınlanır. Bantlaşma olmasın diye ±0,5/255 titreşim. Duvar dörtgeni UV'si
  duvarın tamamı (TeacherBoard.WallX0..X1, 0..WallHeight; u ekranda soldan sağa).
"""
import os
import sys

import numpy as np
from PIL import Image

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(7)


def periodic_noise(n, octaves, amp0=1.0):
    """[0,1)² üzerinde döşenebilir gürültü: tamsayı frekanslı sinüslerin toplamı."""
    y, x = np.mgrid[0:n, 0:n] / n
    acc = np.zeros((n, n))
    for o in range(octaves):
        f = 2 ** o
        for _ in range(3):
            kx, ky = rng.integers(-f, f + 1, 2)
            if kx == 0 and ky == 0:
                kx = f
            ph = rng.uniform(0, 2 * np.pi)
            acc += amp0 / (o + 1) * np.sin(2 * np.pi * (kx * x + ky * y) + ph)
    return acc / np.abs(acc).max()


# ---- ahşap
N = 512
y, x = np.mgrid[0:N, 0:N] / N
warp = 0.012 * periodic_noise(N, 3) + 0.004 * periodic_noise(N, 5) + 0.015 * np.sin(2 * np.pi * x)
phase = 23 * (y + warp)                                                               # damar: x boyunca akar
frac = phase - np.floor(phase)
rings = np.exp(-((frac - 0.5) / 0.16) ** 2)                                            # koyu yaz odunu bantları
rings = 0.65 * rings + 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * 3 * phase))
fibre = np.zeros((N, N))
for _ in range(40):                                                                   # ince lif çizgileri (x boyunca)
    row = rng.uniform(0, 1)
    w = rng.uniform(0.0008, 0.0025)
    dy = (y - row + 0.5) % 1.0 - 0.5 + 0.006 * np.sin(2 * np.pi * (x * rng.integers(1, 4) + rng.uniform()))
    fibre += rng.uniform(0.3, 1.0) * np.exp(-0.5 * (dy / w) ** 2)
fibre = np.clip(fibre, 0, 1)
blot = periodic_noise(N, 2)
light = np.array([0.70, 0.52, 0.34])
dark = np.array([0.52, 0.36, 0.22])
t = 0.45 * rings + 0.25 * fibre + 0.3 * (0.5 + 0.5 * blot)
wood = light[None, None] * (1 - t[..., None]) + dark[None, None] * t[..., None]
wood *= (1 + 0.025 * rng.standard_normal((N, N)))[..., None]
Image.fromarray(np.clip(wood * 255, 0, 255).astype(np.uint8)).save(os.path.join(out, "DeskWood.png"), optimize=True)

# ---- duvar
W, H = 256, 512
v, u = np.mgrid[0:H, 0:W]
v = 1.0 - (v + 0.5) / H          # görüntü satırı 0 = üst -> v 1
u = (u + 0.5) / W
top = np.array([0.935, 0.905, 0.855])
bottom = np.array([0.845, 0.800, 0.735])
s = np.clip((v - 0.1) / 0.75, 0, 1)
s = s * s * (3 - 2 * s)
col = bottom[None, None] * (1 - s[..., None]) + top[None, None] * s[..., None]
# öğretmenin arkasında (x≈0 -> u 0,56; y≈1,5 m -> v 0,44) çok hafif aydınlanma, geniş
glow = np.exp(-0.5 * (((u - 0.56) / 0.12) ** 2 + ((v - 0.47) / 0.22) ** 2))
col *= (1 + 0.035 * glow)[..., None]
col += rng.uniform(-0.5, 0.5, (H, W, 3)) / 255.0
Image.fromarray(np.clip(col * 255 + 0.5, 0, 255).astype(np.uint8)).save(os.path.join(out, "WallGradient.png"), optimize=True)
print("dokular", out)
