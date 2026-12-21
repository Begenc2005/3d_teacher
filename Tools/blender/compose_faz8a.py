"""Faz 8a kıyas görselleri (docs/previews/faz8a).

python3 Tools/blender/compose_faz8a.py <eski_refviews> <yeni_refviews> <eski_2x> <yeni_2x> <out_dir>

  dinlenme_4aci.jpg   faz6/dinlenme_4aci ile aynı kamera/ışık/poz (previews.py PREVIEWS=refviews, dinlenme pozu);
                      üst satır önce (main, Faz 7d), alt satır sonra (Faz 8a)
  siluet_kiyas.jpg    önden ve yandan siluet üst üste: eski dış hat kırmızı, yeni yeşil; zemin yeni render (soluk).
                      Aynı kamera, 2 kat çözünürlük (PREVIEW_SCALE=2); siluet = fondan farklı pikseller.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compose_faz6 import band, font, row, stack  # noqa: E402

SUB = os.path.join("previews", "C", "TeacherFemale")
RED, GREEN = (220, 30, 30), (20, 170, 60)


def sub(d):
    return d if os.path.basename(d.rstrip("/")) == "TeacherFemale" else os.path.join(d, SUB)


def mask(im):
    a = np.asarray(im).astype(int)
    bg = np.median(np.concatenate([a[:8].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)]), 0)
    m = Image.fromarray(((np.abs(a - bg).max(2) > 14) * 255).astype(np.uint8))
    return m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))   # gürültü deliklerini kapat


def outline(m, width=3):
    e = np.asarray(m) > 0
    inner = np.asarray(m.filter(ImageFilter.MinFilter(3))) > 0
    edge = Image.fromarray(((e & ~inner) * 255).astype(np.uint8))
    return np.asarray(edge.filter(ImageFilter.MaxFilter(width))) > 0


def overlay(old_p, new_p):
    old, new = Image.open(old_p).convert("RGB"), Image.open(new_p).convert("RGB")
    base = np.asarray(Image.blend(new, Image.new("RGB", new.size, (255, 255, 255)), 0.55)).copy()
    eo, en = outline(mask(old)), outline(mask(new))
    base[eo] = RED
    base[en] = GREEN
    base[eo & en] = (120, 100, 20)     # iki hat çakışıyor (değişmeyen yerler)
    return Image.fromarray(base)


def main(old1, new1, old2, new2, out):
    os.makedirs(out, exist_ok=True)
    top = row(sub(old1), "restpose", "ÖNCE — main (Faz 7d): doğal dinlenme pozu, faz6/dinlenme_4aci ile aynı kamera ve ışık")
    bot = row(sub(new1), "restpose", "SONRA — Faz 8a: bel, alt karın, kalça ve popo hafif inceltildi; elbise yeniden oturtuldu")
    stack([top, bot]).save(os.path.join(out, "dinlenme_4aci.jpg"), quality=90)

    panels = []
    for v, lab in (("front", "önden"), ("side", "yandan (90°)")):
        im = overlay(os.path.join(sub(old2), "view_restpose_%s.png" % v), os.path.join(sub(new2), "view_restpose_%s.png" % v))
        panels.append((im, lab))
    w, h = panels[0][0].size
    canvas = Image.new("RGB", (w * len(panels), h + 34 + 30), (245, 245, 245))
    canvas.paste(band("Siluet üst üste — eski dış hat KIRMIZI, yeni YEŞİL (çakıştığı yer koyu sarı); zemin: yeni model",
                      canvas.width, 34, (30, 30, 30), (255, 255, 255), 16), (0, 0))
    d = ImageDraw.Draw(canvas)
    for i, (im, lab) in enumerate(panels):
        canvas.paste(im, (i * w, 34))
        d.text((i * w + 8, 34 + h + 6), lab, fill=(20, 20, 20), font=font(16))
    canvas.save(os.path.join(out, "siluet_kiyas.jpg"), quality=92)
    print("FAZ8a görseller ->", out)


if __name__ == "__main__":
    main(*sys.argv[1:6])
