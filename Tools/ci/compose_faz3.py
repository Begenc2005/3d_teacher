"""Faz 3 karşılaştırma görselleri: Blender önizlemesi ile Unity (CI, URP) yakın planları yan yana.

python3 Tools/ci/compose_faz3.py <unity_render_dizini> [<önceki_unity_render_dizini>]

<unity_render_dizini>: CI günlüğünden çıkarılan renders/ (Tools/ci/extract_log_files.py), içinde
<Öğretmen>_face_front.jpg ve <Öğretmen>_face_threequarter.jpg. İsteğe bağlı ikinci dizin "önce" satırıdır.
Çıktı: docs/previews/faz3/compare_<Öğretmen>.jpg (üst: Blender, alt: Unity), kopyalar docs/previews/faz3/unity/
ve varsa telefon demosu ekranı docs/previews/faz3/telefon_demo.jpg.
"""
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "docs", "previews", "faz3")
FINAL = os.path.join(ROOT, "docs", "previews", "final")
W, H = 400, 450
BAR = 34


def font(size):
    for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def row(images, label):
    img = Image.new("RGB", (W * len(images), H + BAR), (30, 30, 30))
    for i, im in enumerate(images):
        img.paste(im.convert("RGB").resize((W, H), Image.LANCZOS), (i * W, BAR))
    ImageDraw.Draw(img).text((10, 6), label, fill=(240, 240, 240), font=font(19))
    return img


def unity_pair(d, who):
    return [Image.open(os.path.join(d, "%s_face_%s.jpg" % (who, v))) for v in ("front", "threequarter")]


def main(unity_dir, before_dir=None):
    os.makedirs(os.path.join(OUT, "unity"), exist_ok=True)
    for who in ("TeacherMale", "TeacherFemale"):
        blender = Image.open(os.path.join(FINAL, who + "_face.jpg")).convert("RGB")
        bw = blender.width // 2
        rows = [row([blender.crop((0, 0, bw, blender.height)), blender.crop((bw, 0, 2 * bw, blender.height))],
                    "Blender önizlemesi (Cycles, AgX)")]
        if before_dir:
            rows.append(row(unity_pair(before_dir, who), "Unity önce (Faz 2: URP/Lit, ton eşleme yok, mimik yok)"))
        rows.append(row(unity_pair(unity_dir, who), "Unity sonra (Faz 3: cilt/göz gölgelendiricisi, stüdyo ışığı, Neutral)"))
        sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), (30, 30, 30))
        y = 0
        for r in rows:
            sheet.paste(r, (0, y))
            y += r.height
        path = os.path.join(OUT, "compare_%s.jpg" % who)
        sheet.save(path, quality=90)
        print(path)
        for v in ("front", "threequarter"):
            name = "%s_face_%s.jpg" % (who, v)
            shutil.copy(os.path.join(unity_dir, name), os.path.join(OUT, "unity", name))
            if before_dir:
                shutil.copy(os.path.join(before_dir, name), os.path.join(OUT, "unity", "once_" + name))
    phone = os.path.join(unity_dir, "telefon_demo.jpg")
    if os.path.exists(phone):
        shutil.copy(phone, os.path.join(OUT, "telefon_demo.jpg"))
        print(os.path.join(OUT, "telefon_demo.jpg"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
