"""Önizleme karelerini etiketli, sıkıştırılmış ızgaralara birleştirir (sistem Python'u + Pillow).

python3 compose_previews.py <Ad> <kare_klasörü> <docs/previews/X[/yüz]> <A|B|C> [full|choice]
python3 compose_previews.py --compare <docs/previews> <A_kareleri> <B_kareleri>   # A ile B yan yana
python3 compose_previews.py --select <docs/previews/C>      # yüz seçim görselleri (secim_erkek/kadin.jpg)
python3 compose_previews.py --scarf-select <docs/previews/C/basortusu>   # başörtüsü seçimi (secim_basortusu.jpg)

C önizlemeleri JPEG (kalite 88). Eski paletli PNG (200 renk) boyun gölgesinin yumuşak geçişini
yanlış renklere (mor leke) eşliyordu; JPEG geçişi korur.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import teacher_spec as S  # noqa: E402

LABELS = {"A": "A gerçekçi-yumuşak", "B": "B yarı stilize", "C": "C orta"}
EXT = {"A": ".png", "B": ".png", "C": ".jpg"}


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def save_small(im, path):
    """Küçük dosya (LFS): .jpg -> JPEG kalite 88 (renk geçişleri korunur), .png -> paletli PNG (A/B)."""
    if path.endswith(".jpg"):
        im.convert("RGB").save(path, quality=88, optimize=True, progressive=True, subsampling="4:2:0")
        return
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


def main(name, folder, out, code, mode="full"):
    ext = EXT.get(code, ".png")
    tag = name + " — " + LABELS.get(code, code)
    if S.FACE:
        tag = "%s — %s %s (%s)" % (name, LABELS.get(code, code), S.FACE["label"], S.FACE_ID)
    if mode == "scarf":
        tag = "%s — %s %s · %s %s" % (name, LABELS.get(code, code), S.FACE["label"] if S.FACE else "",
                                      S.SCARF["label"], S.SCARF["name"])
        grid([("view_rest_front", "önden"), ("view_rest_threequarter", "yarım profil"),
              ("view_rest_side", "yandan"), ("view_rest_back", "arkadan")],
             folder, os.path.join(out, name + "_views" + ext), 4, tag + " — tam görünüm (50 mm)", 0.8)
        grid([("jaw_aa_front", "viseme_aa %100 · önden"), ("jaw_aa_threequarter", "viseme_aa %100 · yarım profil")]
             + [(p[0], p[0]) for p in S.SCARF_POSES],
             folder, os.path.join(out, name + "_poses" + ext), 5, tag + " — çakışma kontrolü (çene, baş, gövde, kol)")
        tiles = [Image.open(os.path.join(folder, f + ".png")).convert("RGB")
                 for f in ("select_front", "select_threequarter", "select_back")]
        im = Image.new("RGB", (sum(t.width for t in tiles), tiles[0].height))
        x = 0
        for t in tiles:
            im.paste(t, (x, 0))
            x += t.width
        save_small(im, os.path.join(out, name + "_face" + ext))
        print("ızgaralar yazıldı:", out)
        return
    if mode == "choice":
        grid([("view_rest_front", "önden"), ("view_rest_threequarter", "yarım profil"),
              ("view_rest_side", "yandan")],
             folder, os.path.join(out, name + "_views" + ext), 3, tag + " — dinlenme gülümsemesi (50 mm)", 0.8)
    else:
        grid([("view_neutral_front", "nötr · önden"), ("view_neutral_threequarter", "nötr · yarım profil"),
              ("view_neutral_side", "nötr · yandan"), ("view_rest_front", "dinlenme gülümsemesi · önden"),
              ("view_rest_threequarter", "dinlenme · yarım profil"), ("view_rest_side", "dinlenme · yandan")],
             folder, os.path.join(out, name + "_views" + ext), 3, tag + " — görünümler (50 mm, göz hizası)", 0.8)
    # seçim görseli parçası: yakın plan önden + yarım profil (dinlenme gülümsemesi)
    if os.path.exists(os.path.join(folder, "select_front.png")):
        a = Image.open(os.path.join(folder, "select_front.png")).convert("RGB")
        b = Image.open(os.path.join(folder, "select_threequarter.png")).convert("RGB")
        im = Image.new("RGB", (a.width + b.width, a.height))
        im.paste(a, (0, 0))
        im.paste(b, (a.width, 0))
        save_small(im, os.path.join(out, name + "_face" + ext))
    if mode == "choice":
        print("ızgaralar yazıldı:", out)
        return
    suffixes = (("70", "15 vizem %70"),) if code == "C" else \
        (("100", "15 vizem %100"), ("70", "15 vizem %70"), ("smile70", "dinlenme gülümsemesi + vizem %70"))
    for suffix, title in suffixes:
        grid([("neutral" if suffix != "smile70" else "rest", "nötr" if suffix != "smile70" else "dinlenme")]
             + [("%s_%s" % (v, suffix), v) for v in S.VISEMES],
             folder, os.path.join(out, "%s_visemes_%s%s" % (name, suffix, ext)), 8, tag + " — " + title)
    grid([("neutral", "nötr"), ("rest", "dinlenme")] + [("%s_100" % e, e) for e in S.EXPRESSIONS],
         folder, os.path.join(out, name + "_expressions" + ext), 8, tag + " — 13 mimik %100")
    grid([(p[0], p[0]) for p in S.SCARF_POSES],
         folder, os.path.join(out, name + "_poses" + ext), 4, tag + " — çakışma kontrolü (baş, gövde, kol)")
    grid([("gaze_student", "öğrenci"), ("gaze_board", "tahta (sol-aşağı 25°)")],
         folder, os.path.join(out, name + "_gaze" + ext), 2, tag + " — bakış")
    lod1 = os.path.join(folder, "lod1.png")
    if os.path.exists(lod1):
        save_small(Image.open(lod1), os.path.join(out, name + "_lod1" + ext))
    print("ızgaralar yazıldı:", out)


def select(root):
    """Her karakter için 3 yüz yan yana: üst satır önden, alt satır yarım profil (dinlenme gülümsemesi)."""
    import json
    faces_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "faces")
    for who, title, fname in (("male", "Erkek", "secim_erkek.jpg"), ("female", "Kadın", "secim_kadin.jpg")):
        name = S.CHARACTERS[who]["unity_name"]
        tiles = []
        for k in (1, 2, 3):
            fid = "%s_%d" % (who, k)
            path = os.path.join(root, fid, name + "_face.jpg")
            if not os.path.exists(path):
                print("eksik:", path)
                continue
            cfg = json.load(open(os.path.join(faces_dir, fid + ".json")))
            im = Image.open(path).convert("RGB")
            half = im.width // 2
            tiles.append(("%s %d" % (title, k), cfg.get("summary", ""), im.crop((0, 0, half, im.height)),
                          im.crop((half, 0, im.width, im.height))))
        if not tiles:
            continue
        w, h = tiles[0][2].size
        head, lab = 34, 58
        sheet = Image.new("RGB", (w * len(tiles), head + 2 * h + lab), (245, 245, 245))
        d = ImageDraw.Draw(sheet)
        d.text((8, 7), "C orta — %s öğretmen: 3 yüz (üst: önden, alt: yarım profil; dinlenme gülümsemesi)" % title,
               fill=(20, 20, 20), font=font(17))
        for i, (label, summary, fr, tq) in enumerate(tiles):
            x = i * w
            sheet.paste(fr, (x, head))
            sheet.paste(tq, (x, head + h))
            d.rectangle((x + 6, head + 6, x + 6 + 12 * len(label) + 12, head + 34), fill=(255, 255, 255))
            d.text((x + 12, head + 9), label, fill=(150, 20, 40), font=font(20))
            import textwrap
            lines = textwrap.wrap(summary, 54)
            for li, line in enumerate(lines[:3]):
                d.text((x + 8, head + 2 * h + 4 + 17 * li), line, fill=(40, 40, 40), font=font(13))
        save_small(sheet, os.path.join(root, fname))
        print("seçim görseli:", os.path.join(root, fname))


def scarf_select(root):
    """Başörtüsü seçimi: Kadın öğretmen, dinlenme gülümsemesi; sütunlar Ş1/Ş2/Ş3, satırlar önden yakın plan,
    yarım profil, arkadan (düğüm ve uçlar). Altta etiket ve 1 satırlık açıklama. -> secim_basortusu.jpg"""
    import json
    import textwrap
    sdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scarves")
    name = S.CHARACTERS["female"]["unity_name"]
    cols = []
    for sid in sorted(f[:-5] for f in os.listdir(sdir) if f.endswith(".json")):
        path = os.path.join(root, sid, name + "_face.jpg")
        if not os.path.exists(path):
            print("eksik:", path)
            continue
        cfg = json.load(open(os.path.join(sdir, sid + ".json"), encoding="utf-8"))
        im = Image.open(path).convert("RGB")
        w3 = im.width // 3
        cols.append((cfg, [im.crop((k * w3, 0, (k + 1) * w3, im.height)) for k in range(3)]))
    if not cols:
        return
    w, h = cols[0][1][0].size
    head, foot, side = 40, 92, 104
    sheet = Image.new("RGB", (side + w * len(cols), head + 3 * h + foot), (245, 245, 245))
    d = ImageDraw.Draw(sheet)
    d.text((8, 9), "Kadın 3 — Türkmen başörtüsü: 3 stil (dinlenme gülümsemesi; motif ve renk aynı, şekil farklı)",
           fill=(20, 20, 20), font=font(18))
    for r, lab in enumerate(("önden", "yarım profil", "arkadan")):
        d.text((8, head + r * h + h // 2 - 10), lab, fill=(40, 40, 40), font=font(16))
    for i, (cfg, tiles) in enumerate(cols):
        x = side + i * w
        for r, t in enumerate(tiles):
            sheet.paste(t, (x, head + r * h))
        y = head + 3 * h + 6
        d.text((x + 10, y), "%s — %s" % (cfg["label"], cfg["name"]), fill=(150, 20, 40), font=font(22))
        for li, line in enumerate(textwrap.wrap(cfg.get("summary", ""), 46)[:3]):
            d.text((x + 10, y + 30 + 18 * li), line, fill=(40, 40, 40), font=font(14))
    save_small(sheet, os.path.join(root, "secim_basortusu.jpg"))
    print("seçim görseli:", os.path.join(root, "secim_basortusu.jpg"))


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
    elif sys.argv[1] == "--select":
        select(sys.argv[2])
    elif sys.argv[1] == "--scarf-select":
        scarf_select(sys.argv[2])
    else:
        main(*sys.argv[1:6])
