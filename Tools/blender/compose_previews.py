"""Önizleme karelerini etiketli, sıkıştırılmış ızgaralara birleştirir (sistem Python'u + Pillow).

python3 compose_previews.py <Ad> <kare_klasörü> <docs/previews/X> <A|B>
python3 compose_previews.py --compare <docs/previews> <A_kareleri> <B_kareleri>   # A ile B yan yana
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

LABELS = {"A": "A gerçekçi-yumuşak", "B": "B yarı stilize"}


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def save_small(im, path):
    """Paletli PNG: önizlemeler küçük kalsın (LFS)."""
    im.convert("RGB").quantize(colors=200, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG) \
        .save(path, optimize=True)


def grid(items, folder, out, cols, title, scale=1.0):
    """items: [(dosya_adı, etiket)]"""
    ims = [Image.open(os.path.join(folder, f + ".png")).convert("RGB") for f, _ in items]
    w, h = ims[0].size
    w, h = int(w * scale), int(h * scale)
    lab = 22
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * (h + lab) + 30), (245, 245, 245))
    d = ImageDraw.Draw(sheet)
    d.text((8, 5), title, fill=(20, 20, 20), font=font(16))
    for i, ((_, label), im) in enumerate(zip(items, ims)):
        x, y = (i % cols) * w, 30 + (i // cols) * (h + lab)
        sheet.paste(im.resize((w, h), Image.LANCZOS), (x, y))
        d.text((x + 5, y + h + 3), label, fill=(20, 20, 20), font=font(13))
    save_small(sheet, out)


def main(name, folder, out, code):
    tag = name + " — " + LABELS.get(code, code)
    grid([("view_neutral_front", "nötr · önden"), ("view_neutral_threequarter", "nötr · yarım profil"),
          ("view_neutral_side", "nötr · yandan"), ("view_rest_front", "dinlenme gülümsemesi · önden"),
          ("view_rest_threequarter", "dinlenme · yarım profil"), ("view_rest_side", "dinlenme · yandan")],
         folder, os.path.join(out, name + "_views.png"), 3, tag + " — görünümler (50 mm, göz hizası)", 0.8)
    for suffix, title in (("100", "15 vizem %100"), ("70", "15 vizem %70"),
                          ("smile70", "dinlenme gülümsemesi + vizem %70")):
        grid([("neutral" if suffix != "smile70" else "rest", "nötr" if suffix != "smile70" else "dinlenme")]
             + [("%s_%s" % (v, suffix), v) for v in S.VISEMES],
             folder, os.path.join(out, "%s_visemes_%s.png" % (name, suffix)), 8, tag + " — " + title)
    grid([("neutral", "nötr"), ("rest", "dinlenme")] + [("%s_100" % e, e) for e in S.EXPRESSIONS],
         folder, os.path.join(out, name + "_expressions.png"), 8, tag + " — 13 mimik %100")
    grid([(p, p) for p in ("turn_left_30", "turn_right_30", "nod_down_15", "tilt_back_10",
                           "arm_point_turn", "hand_chest_nod")],
         folder, os.path.join(out, name + "_poses.png"), 3, tag + " — çakışma kontrolü (baş, kol)")
    grid([("gaze_student", "öğrenci"), ("gaze_board", "tahta (sol-aşağı 25°)")],
         folder, os.path.join(out, name + "_gaze.png"), 2, tag + " — bakış")
    lod1 = os.path.join(out, name + "_lod1.png")
    if os.path.exists(lod1):
        save_small(Image.open(lod1), lod1)
    print("ızgaralar yazıldı:", out)


def compare(root, frames_a, frames_b):
    """Her karakter için A ve B yan yana: üstte dinlenme yüzü yakın plan, altta önden tam görünüm."""
    for who, cfg in S.CHARACTERS.items():
        name = cfg["unity_name"]
        cols = []
        for code, fr in (("A", frames_a), ("B", frames_b)):
            d = os.path.join(fr, name)
            face = Image.open(os.path.join(d, "rest.png")).convert("RGB")
            body = Image.open(os.path.join(d, "view_rest_front.png")).convert("RGB")
            face = face.resize((360, int(face.height * 360 / face.width)), Image.LANCZOS)
            body = body.crop((60, 40, body.width - 60, body.height - 120)).resize((360, 360), Image.LANCZOS)
            cols.append((code, face, body))
        fh = cols[0][1].height
        out = Image.new("RGB", (720, 30 + fh + 360), (245, 245, 245))
        dr = ImageDraw.Draw(out)
        for i, (code, face, body) in enumerate(cols):
            out.paste(face, (i * 360, 30))
            out.paste(body, (i * 360, 30 + fh))
            dr.text((i * 360 + 6, 6), name + " · " + LABELS[code], fill=(20, 20, 20), font=font(15))
        save_small(out, os.path.join(root, "compare_%s.png" % name))
        print("karşılaştırma:", name)


if __name__ == "__main__":
    if sys.argv[1] == "--compare":
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        main(*sys.argv[1:5])
