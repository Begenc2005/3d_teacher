"""Faz 6 kıyas görselleri (docs/previews/faz6).

python3 Tools/blender/compose_faz6.py <refviews_dir> <omuz_dir> <out_dir>

  referans_kiyas.jpg     üst satır: kullanıcının seçtiği referans (docs/previews/C/basortusu/s3/TeacherFemale_views.jpg,
                         a3649bc, Ş3), orta: aynı derlemenin Ş2 görseli (docs/previews/C/basortusu/s2), alt: Faz 6
                         modeli aynı kamera/ışık/fon ve A-pozunda (previews.py PREVIEWS=refviews)
  dinlenme_4aci.jpg      Faz 6 modeli doğal dinlenme pozunda (bağlama pozu), aynı 4 açı
  omuz_once_sonra.jpg    B2 omuz başı: kol yardımcısı yok / var (dinlenme pozu, başörtüsü gizli), önden ve 35°
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
VIEWS = ("front", "threequarter", "side", "back")
LABELS = ("önden", "yarım profil", "yandan", "arkadan")
PW, PH = 336, 416          # referans görseldeki panel boyu (420x520 render, 0,8)


def font(sz):
    return ImageFont.truetype(FONT, sz)


def band(text, w, h=30, bg=(245, 245, 245), fg=(20, 20, 20), sz=16):
    im = Image.new("RGB", (w, h), bg)
    ImageDraw.Draw(im).text((8, (h - sz) // 2 - 1), text, fill=fg, font=font(sz))
    return im


def row(d, prefix, title):
    w = PW * 4
    im = Image.new("RGB", (w, 30 + PH + 22), (245, 245, 245))
    im.paste(band(title, w), (0, 0))
    for i, v in enumerate(VIEWS):
        p = Image.open(os.path.join(d, "view_%s_%s.png" % (prefix, v))).convert("RGB").resize((PW, PH), Image.LANCZOS)
        im.paste(p, (i * PW, 30))
        ImageDraw.Draw(im).text((i * PW + 5, 30 + PH + 3), LABELS[i], fill=(20, 20, 20), font=font(13))
    return im


def stack(ims, gap=6):
    w = max(i.width for i in ims)
    out = Image.new("RGB", (w, sum(i.height for i in ims) + gap * (len(ims) - 1)), (40, 40, 40))
    y = 0
    for i in ims:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def main(refd, shd, out):
    os.makedirs(out, exist_ok=True)
    ref3 = Image.open(os.path.join(ROOT, "docs/previews/C/basortusu/s3/TeacherFemale_views.jpg")).convert("RGB")
    ref2 = Image.open(os.path.join(ROOT, "docs/previews/C/basortusu/s2/TeacherFemale_views.jpg")).convert("RGB")
    lab = lambda im, t: stack([band(t, im.width, 28, (30, 30, 30), (255, 255, 255), 15), im], 0)
    new = row(refd, "apose", "TeacherFemale — Faz 6 · Kadın 3 · Ş2 — tam görünüm (50 mm), A-poz (referansla aynı poz)")
    stack([lab(ref3, "REFERANS (a3649bc, seçilen görsel: Ş3)"),
           lab(ref2, "REFERANS, aynı derleme Ş2 ile (a3649bc)"),
           lab(new, "YENİ (Faz 6, Ş2)")]).save(os.path.join(out, "referans_kiyas.jpg"), quality=90)
    rest = row(refd, "restpose", "TeacherFemale — Faz 6 — doğal dinlenme (bağlama) pozu, aynı kamera ve ışık")
    rest.save(os.path.join(out, "dinlenme_4aci.jpg"), quality=90)
    if shd and os.path.isdir(shd):
        w, h = 530, 700
        im = Image.new("RGB", (2 * w, 2 * (h + 34)), (40, 40, 40))
        for r, (tag, t) in enumerate((("base", "ÖNCE: omuz başı Shoulder/Arm arasında doğrusal (LBS)"),
                                      ("pad75", "SONRA: B2'de kol yardımcısı (ArmTwist yarım açı, PAD 0,75)"))):
            im.paste(band(t, 2 * w, 34, (30, 30, 30), (255, 255, 255), 16), (0, r * (h + 34)))
            for c, yaw in enumerate((0, 35)):
                im.paste(Image.open(os.path.join(shd, "%s_%d.png" % (tag, yaw))).convert("RGB"), (c * w, r * (h + 34) + 34))
        im.save(os.path.join(out, "omuz_once_sonra.jpg"), quality=90)
    print("FAZ6 görseller ->", out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, sys.argv[3] if len(sys.argv) > 3 else
         os.path.join(ROOT, "docs/previews/faz6"))
