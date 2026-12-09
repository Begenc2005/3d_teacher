"""Faz 4 önizlemeleri: önce (Faz 3) / sonra karşılaştırması ve kontak sayfaları.

  python3 Tools/ci/compose_faz4.py <faz3_renders> <faz4_renders> <faz4_stills> <çıktı_dir>

<faz3_renders>, <faz4_renders>: TeacherAnimationTests.Render_DemoScreenshots çıktısı (CI günlüğünden
extract_log_files.py ile; Faz 3 için main'deki son çalıştırma). <faz4_stills>: TeacherFaz4Previews.Render_Faz4Stills.
Çıktılar:
  compare_faz3_faz4.jpg   her öğretmen için iki satır (Faz 3 / Faz 4): telefon penceresinde idle, greet,
                          point_board, explain ve yüz yakın planı
  rest_<Öğretmen>.jpg     dinlenme pozu önden + yarım profil
  gestures_<Öğretmen>.jpg jest başına üç kare (satır = jest)
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

POSES = ["idle_breathe", "greet", "point_board", "explain"]
CLIPS = ["talk_1", "talk_2", "talk_3", "listen", "greet", "point_board", "explain", "think", "nod",
         "praise", "encourage"]
WHO = ["TeacherMale", "TeacherFemale"]
BG = (250, 250, 248)


def font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit(im, h):
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def row(images, h, gap=6):
    ims = [fit(i, h) for i in images]
    out = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h), BG)
    x = 0
    for i in ims:
        out.paste(i, (x, 0))
        x += i.width + gap
    return out


def stack(rows, labels, left=150, gap=10, title=None):
    f = font(22)
    top = 50 if title else 0
    w = left + max(r.width for r in rows)
    h = top + sum(r.height for r in rows) + gap * (len(rows) + 1)
    out = Image.new("RGB", (w + gap, h), BG)
    d = ImageDraw.Draw(out)
    if title:
        d.text((gap, 12), title, fill=(30, 30, 30), font=font(26))
    y = top + gap
    for r, lab in zip(rows, labels):
        out.paste(r, (left, y))
        d.multiline_text((gap, y + r.height // 2 - 24), lab, fill=(40, 40, 40), font=f)
        y += r.height + gap
    return out


def main(before, after, stills, out):
    os.makedirs(out, exist_ok=True)
    rows, labels = [], []
    for who in WHO:
        for tag, d in (("Faz 3\n(önce)", before), ("Faz 4\n(sonra)", after)):
            ims = [Image.open(os.path.join(d, f"{who}_{p}_telefon.jpg")).convert("RGB") for p in POSES]
            ims.append(Image.open(os.path.join(d, f"{who}_face_front.jpg")).convert("RGB"))
            rows.append(row(ims, 520))
            labels.append(f"{'Erkek' if who == 'TeacherMale' else 'Kadın'}\n{tag}")
    stack(rows, labels, title="Önce / sonra (Unity URP, telefon penceresi): idle · greet · point_board · explain · yüz"
          ).save(os.path.join(out, "compare_faz3_faz4.jpg"), quality=90)

    for who in WHO:
        rest = [Image.open(os.path.join(stills, f"{who}_rest_{v}.jpg")).convert("RGB") for v in ("front", "halfprofile")]
        row(rest, 900).save(os.path.join(out, f"rest_{who}.jpg"), quality=90)
        rows = []
        for c in CLIPS:
            rows.append(row([Image.open(os.path.join(stills, f"{who}_{c}_{k}.jpg")).convert("RGB") for k in (1, 2, 3)], 380))
        # iki sütun: 11 jest -> 6 + 5 satır
        a = stack(rows[:6], CLIPS[:6])
        b = stack(rows[6:], CLIPS[6:])
        sheet = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), BG)
        sheet.paste(a, (0, 0))
        sheet.paste(b, (a.width, 0))
        sheet.save(os.path.join(out, f"gestures_{who}.jpg"), quality=88)
    print("tamam:", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
