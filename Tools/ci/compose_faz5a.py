"""Faz 5a önizlemeleri (kadın gövdesi), Unity URP çizimlerinden.

  python3 Tools/ci/compose_faz5a.py <faz4_stills> <çıktı_dir>

<faz4_stills>: TeacherFaz4Previews.Render_Faz4Stills çıktısı (CI günlüğünden extract_log_files.py ile).
Çıktılar:
  kadin_dinlenme_tam_boy.jpg   dinlenme pozu önden / 3/4 (45°) / yandan (90°), telefon penceresi kadrajı
  kadin_yakin_plan_unity.jpg   üst gövde (göğüs hattı, omuz, kollar) ve bel yakın planı, önden ve 35°
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

BG = (250, 250, 248)
WHO = "TeacherFemale"


def font(size):
    for p in ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit(im, h):
    return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)


def row(images, labels, h, gap=8):
    ims = [fit(i, h) for i in images]
    out = Image.new("RGB", (sum(i.width for i in ims) + gap * (len(ims) - 1), h + 34), BG)
    d = ImageDraw.Draw(out)
    f = font(22)
    x = 0
    for im, t in zip(ims, labels):
        out.paste(im, (x, 34))
        d.text((x + 6, 5), t, fill=(30, 30, 30), font=f)
        x += im.width + gap
    return out


def stack(rows, gap=10):
    w = max(r.width for r in rows)
    out = Image.new("RGB", (w, sum(r.height for r in rows) + gap * (len(rows) - 1)), BG)
    y = 0
    for r in rows:
        out.paste(r, (0, y))
        y += r.height + gap
    return out


def main(stills, out_dir):
    os.makedirs(out_dir, exist_ok=True)

    def load(name):
        return Image.open(os.path.join(stills, name + ".jpg")).convert("RGB")

    views = [("front", "önden"), ("threequarter", "3/4 (45°)"), ("side", "yandan (90°)")]
    rest = row([load("%s_rest_%s" % (WHO, v)) for v, _ in views], [t for _, t in views], 900)
    rest.save(os.path.join(out_dir, "kadin_dinlenme_tam_boy.jpg"), quality=88)
    rows = []
    for part, title in (("chest", "üst gövde"), ("waist", "bel")):
        rows.append(row([load("%s_closeup_%s_%s" % (WHO, part, v)) for v in ("front", "threequarter")],
                        ["%s önden" % title, "%s 35°" % title], 520))
    stack(rows).save(os.path.join(out_dir, "kadin_yakin_plan_unity.jpg"), quality=88)
    print("faz5a önizlemeleri:", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
