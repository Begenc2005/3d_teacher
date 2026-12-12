"""Faz 5c önizlemeleri: gerçek insan oranları.

  python3 Tools/ci/compose_faz5c.py oran <kadın.png> <kadın.json> <erkek.png> <erkek.json> <çıktı.jpg>
      Baştan ayağa önden ortografik çizimler (Tools/blender/proportions.py render; <png>.map piksel eşlemesi)
      üzerine ölçü çizgileri: boy, baş birimleri (tepe-menton), baş genişliği, biakromiyal, bideltoid, kalça.
      <json>: proportions.py final çıktısı (bağlama pozu).
  python3 Tools/ci/compose_faz5c.py ust <çıktı.jpg> <etiket>=<png> ...
      Önden üst gövde karşılaştırması (ör. Faz 4e / 5b / 5c), yan yana, etiketli.
  python3 Tools/ci/compose_faz5c.py unity <faz4_stills> <çıktı_dir>
      Unity URP çizimlerinden kadın dinlenme pozu önden / 3/4 / yandan ve omuz + üst gövde yakın planı
      (compose_faz5b ile aynı).
  python3 Tools/ci/compose_faz5c.py goz <çıktı.jpg> <etiket>=<ci_çıktı_dir> ...
      Unity kadın yüzü önden, 3/4 ve dinlenme önden; sütun başına bir CI çalışması (extract_log_files.py
      çıktısı: renders/, faz4/stills/), ör. Faz 5b / 5c (eski .meta iskeleti) / 5c (düzeltilmiş).
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

BG = (250, 250, 248)
INK = (20, 60, 140)
RED = (175, 30, 40)


def font(size, bold=False):
    names = ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for d in ["/usr/share/fonts/truetype/dejavu", "/usr/share/fonts/dejavu"]:
        p = os.path.join(d, names[0])
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def cm(v):
    return ("%.1f" % (100 * v)).replace(".", ",")


def num(v, n=2):
    return ("%.*f" % (n, v)).replace(".", ",")


def annotate(png, meas, title):
    im = Image.open(png).convert("RGB")
    W, H, CZ, SC = open(png + ".map").read().split()
    W, H, CZ, SC = int(W), int(H), float(CZ), float(SC)
    ppm = H / SC
    m = json.load(open(meas))
    pad = 230
    out = Image.new("RGB", (W + 2 * pad, H + 120), BG)
    out.paste(im, (pad, 120))
    d = ImageDraw.Draw(out)
    f, fb, fs = font(24), font(30, True), font(20)

    def px(x, z):
        return pad + W / 2 + x * ppm, 120 + H / 2 - (z - CZ) * ppm

    def hline(z, x0, x1, label, col=INK, side="r"):
        a, b = px(x0, z), px(x1, z)
        d.line([a, b], fill=col, width=3)
        for p in (a, b):
            d.line([(p[0], p[1] - 9), (p[0], p[1] + 9)], fill=col, width=3)
        if side == "r":
            d.text((b[0] + 12, b[1] - 14), label, fill=col, font=f)
        else:
            tw = d.textlength(label, font=f)
            d.text((a[0] - 12 - tw, a[1] - 14), label, fill=col, font=f)

    top, hh = m["stature"], m["head_height"]
    # boy: sağda dikey ok, zemin z = 0
    xs = 0.40
    a, b = px(xs, 0.0), px(xs, top)
    d.line([a, b], fill=RED, width=3)
    for p in (a, b):
        d.line([(p[0] - 10, p[1]), (p[0] + 10, p[1])], fill=RED, width=3)
    d.text((a[0] + 10, (a[1] + b[1]) / 2 - 14), "boy %s cm" % cm(top), fill=RED, font=f)
    # baş birimleri: solda, tepeden aşağı her baş yüksekliğinde çentik
    xl = -0.40
    d.line([px(xl, top), px(xl, 0.0)], fill=(90, 90, 90), width=2)
    k = 0
    while top - k * hh > -1e-6:
        z = top - k * hh
        p = px(xl, z)
        d.line([(p[0] - 10, p[1]), (p[0] + 10, p[1])], fill=(90, 90, 90), width=3)
        if k > 0:
            d.text((p[0] - 34, p[1] - hh * ppm / 2 - 12), str(k), fill=(60, 60, 60), font=f)
        k += 1
    last = top - (k - 1) * hh
    p = px(xl, last / 2)
    d.text((p[0] - 60, p[1] - 12), num(last / hh), fill=(60, 60, 60), font=fs)
    # tepe ve menton çizgisi (baş yüksekliği)
    hline(top, -0.12, 0.12, "", (90, 90, 90))
    hline(m["menton_z"], -0.12, 0.12, "baş y. %s cm" % cm(hh), (90, 90, 90), side="l")
    hb = m["head_breadth"]
    hline(m["head_breadth_z"], -hb / 2, hb / 2, "baş g. %s" % cm(hb))
    al, ar = m["acromion_l"], m["acromion_r"]
    hline((al[2] + ar[2]) / 2, ar[0], al[0], "biakromiyal %s" % cm(m["biacromial"]), side="l")
    bd = m["bideltoid"]
    hline(m["bideltoid_z"], -bd / 2, bd / 2, "bideltoid %s" % cm(bd))
    hp = m["hip_sil"]
    hline(m["hip_sil_z"], -hp / 2, hp / 2, "kalça %s" % cm(hp))
    d.text((24, 14), title, fill=(20, 20, 20), font=fb)
    d.text((24, 60), "boy/baş %s · bideltoid/baş %s · kalça/omuz %s"
           % (num(m["stature_over_head"]), num(m["bideltoid_over_head"]), num(m["hip_over_shoulder"])),
           fill=(20, 20, 20), font=f)
    return out


def oran(fpng, fjson, mpng, mjson, out):
    a = annotate(fpng, fjson, "Kadın (Faz 5c)")
    b = annotate(mpng, mjson, "Erkek (değişmedi)")
    c = Image.new("RGB", (a.width + b.width, max(a.height, b.height) + 50), BG)
    c.paste(a, (0, 0))
    c.paste(b, (a.width, 0))
    d = ImageDraw.Draw(c)
    d.text((24, c.height - 42), "Bağlama (dinlenme) pozu, önden ortografik, cm. Gri bacaklar modelde yok (kadrajda "
           "görünmez); oran için MakeHuman taban ağından.", fill=(70, 70, 70), font=font(20))
    c.save(out, quality=88)
    print("oran:", out)


def ust(out, pairs):
    ims, labels = [], []
    for p in pairs:
        lab, path = p.split("=", 1)
        ims.append(Image.open(path).convert("RGB"))
        labels.append(lab)
    h = ims[0].height
    c = Image.new("RGB", (sum(i.width for i in ims) + 8 * (len(ims) - 1), h + 44), BG)
    d = ImageDraw.Draw(c)
    x = 0
    for im, lab in zip(ims, labels):
        c.paste(im, (x, 44))
        d.text((x + 8, 8), lab, fill=(20, 20, 20), font=font(26, True))
        x += im.width + 8
    c.save(out, quality=88)
    print("üst gövde:", out)


GOZ_ROWS = [("yüz önden", "renders/TeacherFemale_face_front.jpg"),
            ("yüz 3/4", "renders/TeacherFemale_face_threequarter.jpg"),
            ("dinlenme önden", "faz4/stills/TeacherFemale_rest_front.jpg")]


def goz(out, cols):
    labels, dirs = zip(*(c.split("=", 1) for c in cols))
    rows = []
    for _, rel in GOZ_ROWS:
        ims = [Image.open(os.path.join(d, rel)).convert("RGB") for d in dirs]
        h = 520 if "stills" in rel else 450
        rows.append([i.resize((round(i.width * h / i.height), h), Image.LANCZOS) for i in ims])
    colw = [max(r[k].width for r in rows) for k in range(len(dirs))]
    lw, top, gap = 150, 44, 8
    W = lw + sum(colw) + gap * len(dirs)
    H = top + sum(r[0].height + gap for r in rows)
    c = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(c)
    x = lw
    for k, lab in enumerate(labels):
        d.text((x + 6, 8), lab, fill=(20, 20, 20), font=font(24, True))
        x += colw[k] + gap
    y = top
    for (name, _), r in zip(GOZ_ROWS, rows):
        d.text((8, y + r[0].height // 2 - 12), name, fill=(20, 20, 20), font=font(20))
        x = lw
        for k, im in enumerate(r):
            c.paste(im, (x + (colw[k] - im.width) // 2, y))
            x += colw[k] + gap
        y += r[0].height + gap
    c.save(out, quality=88)
    print("göz:", out)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "oran":
        oran(*sys.argv[2:7])
    elif cmd == "ust":
        ust(sys.argv[2], sys.argv[3:])
    elif cmd == "unity":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import compose_faz5b
        compose_faz5b.main(sys.argv[2], sys.argv[3])
    elif cmd == "goz":
        goz(sys.argv[2], sys.argv[3:])
    else:
        raise SystemExit("oran | ust | unity | goz")
