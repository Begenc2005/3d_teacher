"""Faz 8a kıyas görselleri (docs/previews/faz8a).

python3 Tools/blender/compose_faz8a.py <eski_refviews> <yeni_refviews> <eski_2x> <yeni_2x> <out_dir>

  dinlenme_4aci.jpg   faz6/dinlenme_4aci ile aynı kamera/ışık/poz (previews.py PREVIEWS=refviews, dinlenme pozu);
                      üst satır önce (main, Faz 7d), alt satır sonra (Faz 8a)
  siluet_kiyas.jpg    önden ve yandan siluet üst üste: eski dış hat kırmızı, yeni yeşil; zemin yeni render (soluk).
                      Aynı kamera, 2 kat çözünürlük (PREVIEW_SCALE=2); siluet = fondan farklı pikseller.

python3 Tools/blender/compose_faz8a.py --unity <eski_stills> <yeni_stills> <out_dir>

  telefon_once_sonra.jpg     Unity telefon kamerası (CI, Faz 4 kalite kapısı, faz7a_* kareleri): dinlenme, explain,
                             point_board; üst satır önce (main), alt satır sonra
  unity_dinlenme_once_sonra.jpg  Unity dinlenme pozu, 4 açı (TeacherFemale_rest_*), üst önce alt sonra
  telefon_female_*.jpg       yeni modelin tam çözünürlüklü telefon kareleri
<eski|yeni>_stills: Tools/ci/extract_log_files.py çıktısındaki faz4/stills dizini.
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


PHONE = (("faz7a_TeacherFemale_rest.jpg", "dinlenme", "rest"),
         ("faz7a_TeacherFemale_explain.jpg", "explain", "explain"),
         ("faz7a_TeacherFemale_point_board_board.jpg", "point_board", "point_board"))
UREST = (("TeacherFemale_rest_front.jpg", "önden"), ("TeacherFemale_rest_threequarter.jpg", "yarım profil"),
         ("TeacherFemale_rest_halfprofile.jpg", "yarı yan"), ("TeacherFemale_rest_side.jpg", "yandan"))


def grid(old, new, items, pw, title, tags=("ÖNCE (main)", "SONRA (Faz 8a)")):
    cells = []
    for d, tag in zip((old, new), tags):
        ims = [Image.open(os.path.join(d, f)).convert("RGB") for f, *_ in items]
        ph = round(ims[0].height * pw / ims[0].width)
        r = Image.new("RGB", (pw * len(ims), 30 + ph + 22), (245, 245, 245))
        r.paste(band("%s — %s" % (tag, title), r.width), (0, 0))
        for i, (im, it) in enumerate(zip(ims, items)):
            r.paste(im.resize((pw, ph), Image.LANCZOS), (i * pw, 30))
            ImageDraw.Draw(r).text((i * pw + 5, 30 + ph + 3), it[1], fill=(20, 20, 20), font=font(13))
        cells.append(r)
    return stack(cells)


def unity(old, new, out, tags=("ÖNCE (main)", "SONRA (Faz 8a)")):
    os.makedirs(out, exist_ok=True)
    grid(old, new, PHONE, 405, "Unity telefon kamerası (1080×2400, CI)", tags).save(
        os.path.join(out, "telefon_once_sonra.jpg"), quality=90)
    grid(old, new, UREST, 300, "Unity dinlenme pozu", tags).save(os.path.join(out, "unity_dinlenme_once_sonra.jpg"),
                                                                 quality=90)
    for f, _, name in PHONE:
        Image.open(os.path.join(new, f)).convert("RGB").save(os.path.join(out, "telefon_female_%s.jpg" % name), quality=88)
    print("FAZ8a Unity görseller ->", out)


if __name__ == "__main__":
    if sys.argv[1] == "--unity":
        unity(*sys.argv[2:5])
    else:
        main(*sys.argv[1:6])
