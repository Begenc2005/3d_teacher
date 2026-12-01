"""Önizleme karelerini etiketli ızgaralara birleştirir (sistem Python'u + Pillow).

python3 compose_previews.py <Ad> <kare_klasörü> <docs/previews>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def grid(names, folder, out, cols, title, scale=1.0):
    ims = [Image.open(os.path.join(folder, n + ".png")).convert("RGB") for n in names]
    w, h = ims[0].size
    w, h = int(w * scale), int(h * scale)
    lab = 26
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + lab) + 34), (245, 245, 245))
    d = ImageDraw.Draw(sheet)
    d.text((8, 6), title, fill=(20, 20, 20), font=font(18))
    for i, (n, im) in enumerate(zip(names, ims)):
        x, y = (i % cols) * w, 34 + (i // cols) * (h + lab)
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + 6, y + h + 4), n, fill=(20, 20, 20), font=font(15))
    sheet.save(out, optimize=True)


def main():
    name, folder, out = sys.argv[1:4]
    grid(["neutral"] + S.VISEMES, folder, os.path.join(out, name + "_visemes.png"), 4,
         name + " — 15 vizem (%100) + nötr", 0.9)
    grid(["neutral"] + S.EXPRESSIONS, folder, os.path.join(out, name + "_expressions.png"), 7,
         name + " — 13 mimik (%100) + nötr", 0.9)
    grid(["turn_left_30", "turn_right_30", "nod_down_15", "tilt_back_10"], folder,
         os.path.join(out, name + "_poses.png"), 4, name + " — baş dönme/eğilme: çakışma kontrolü")
    grid(["gaze_student", "gaze_board"], folder, os.path.join(out, name + "_gaze.png"), 2,
         name + " — bakış: öğrenci / tahta (25°)")
    print("ızgaralar yazıldı")


if __name__ == "__main__":
    main()
