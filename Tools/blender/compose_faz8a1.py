"""Faz 8a1 kıyas görselleri (docs/previews/faz8a1). Önce = Faz 8a (main), sonra = Faz 8a1; hepsi aynı kamera/ışık
(previews.py PREVIEWS=refviews, dinlenme pozu; PREVIEW_SCALE ile k kat çözünürlük).

python3 Tools/blender/compose_faz8a1.py <8a_k1> <8a1_k1> <8a_k2> <8a1_k2> <8a_k4> <8a1_k4> <out_dir>

  dinlenme_4aci.jpg    üst satır Faz 8a, alt satır Faz 8a1 (1x)
  siluet_kiyas.jpg     önden ve yandan siluet üst üste: Faz 8a dış hat KIRMIZI, Faz 8a1 YEŞİL (2x)
  kalca_yakin.jpg      kalça-etek yakın plan (4x render kırpılmış): önden ve yandan, Faz 8a | Faz 8a1 | üst üste

python3 Tools/blender/compose_faz8a1.py --unity <8a_stills> <8a1_stills> <out_dir>   (compose_faz8a.unity ile aynı)
"""
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compose_faz6 import band, font, row, stack  # noqa: E402
from compose_faz8a import overlay, sub, unity  # noqa: E402

TAGS = ("ÖNCE (Faz 8a, main)", "SONRA (Faz 8a1)")
# kırpma (1x piksel; 420x520 görüntü): bel (~y 330) üstünden etek ucunun (~y 487) altına
CROP = {"front": (95, 300, 325, 505), "side": (110, 300, 310, 505)}


def main(a1, b1, a2, b2, a4, b4, out, names=("Faz 8a", "Faz 8a1"),
         notes=("doğal dinlenme pozu, faz8a/dinlenme_4aci ile aynı kamera ve ışık",
                "belin altı (kalça, popo, etek ucu) pürüzsüz; bel ve üstü aynı")):
    A, B = names
    os.makedirs(out, exist_ok=True)
    top = row(sub(a1), "restpose", "ÖNCE — %s (main): %s" % (A, notes[0]))
    bot = row(sub(b1), "restpose", "SONRA — %s: %s" % (B, notes[1]))
    stack([top, bot]).save(os.path.join(out, "dinlenme_4aci.jpg"), quality=90)

    panels = []
    for v, lab in (("front", "önden"), ("side", "yandan (90°)")):
        panels.append((overlay(os.path.join(sub(a2), "view_restpose_%s.png" % v),
                               os.path.join(sub(b2), "view_restpose_%s.png" % v)), lab))
    w, h = panels[0][0].size
    canvas = Image.new("RGB", (w * len(panels), h + 34 + 30), (245, 245, 245))
    canvas.paste(band("Siluet üst üste — %s KIRMIZI, %s YEŞİL (çakıştığı yer koyu sarı); zemin: %s" % (A, B, B),
                      canvas.width, 34, (30, 30, 30), (255, 255, 255), 16), (0, 0))
    d = ImageDraw.Draw(canvas)
    for i, (im, lab) in enumerate(panels):
        canvas.paste(im, (i * w, 34))
        d.text((i * w + 8, 34 + h + 6), lab, fill=(20, 20, 20), font=font(16))
    canvas.save(os.path.join(out, "siluet_kiyas.jpg"), quality=92)

    rows = []
    for v, lab in (("front", "ÖNDEN"), ("side", "YANDAN (90°)")):
        box = tuple(4 * c for c in CROP[v])
        pa = os.path.join(sub(a4), "view_restpose_%s.png" % v)
        pb = os.path.join(sub(b4), "view_restpose_%s.png" % v)
        ims = [Image.open(pa).convert("RGB").crop(box), Image.open(pb).convert("RGB").crop(box),
               overlay(pa, pb).crop(box)]
        caps = ["%s (main)" % A, B, "üst üste: %s kırmızı, %s yeşil" % (A[4:], B[4:])]
        cw, ch = ims[0].size
        sc = 600 / ch
        cw2, ch2 = round(cw * sc), 600
        r = Image.new("RGB", (cw2 * 3, 30 + ch2 + 24), (245, 245, 245))
        r.paste(band("%s — kalça ve etek yakın plan (aynı kamera, 4x render)" % lab, r.width), (0, 0))
        for i, (im, cap) in enumerate(zip(ims, caps)):
            r.paste(im.resize((cw2, ch2), Image.LANCZOS), (i * cw2, 30))
            ImageDraw.Draw(r).text((i * cw2 + 6, 30 + ch2 + 4), cap, fill=(20, 20, 20), font=font(14))
        rows.append(r)
    stack(rows).save(os.path.join(out, "kalca_yakin.jpg"), quality=90)
    print("%s görseller ->" % B, out)


if __name__ == "__main__":
    if sys.argv[1] == "--unity":
        unity(*sys.argv[2:5], tags=TAGS)
    else:
        main(*sys.argv[1:8])
