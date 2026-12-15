"""Faz 6a önizlemeleri (göğüs/gövde yüzeyi pürüzsüzleştirme), önce (Faz 6) / sonra (Faz 6a).

  python3 Tools/ci/compose_faz6a.py <blender_dir> <unity_once_stills> <unity_sonra_stills> <çıktı_dir>

<blender_dir>: Tools/blender/chest_closeup.py çıktıları (faz6_*.png, faz6a_*.png).
<unity_*_stills>: TeacherFaz4Previews.Render_Faz4Stills (CI günlüğünden extract_log_files.py ile); önce = Faz 6'nın
son CI çalışması (49308091143), sonra = bu dal.
Çıktılar:
  gogus_blender_once_sonra.jpg   Blender, göğüs/gövde yakın planı önden / 3/4 (35°) / yandan (90°); üst Faz 6, alt Faz 6a
  gogus_unity_once_sonra.jpg     Unity, göğüs/gövde yakın planı önden / 35° ve yandan (dinlenme tam boyundan aynı
                                 kırpma); üst Faz 6, alt Faz 6a
  kadin_dinlenme_tam_boy.jpg     Unity, dinlenme pozu önden / 30° / 45° / 90° (Faz 6a)
  gestures_TeacherFemale.jpg     Unity, 11 jest × 3 kare (Faz 6a)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compose_faz4 as F4  # noqa: E402
from compose_faz5a import WHO, row, stack  # noqa: E402
from PIL import Image  # noqa: E402

SIDE_CROP = (60, 280, 480, 760)   # rest_side (540x999) içinde göğüs/gövde


def main(bdir, before, after, out):
    os.makedirs(out, exist_ok=True)
    views = [("front", "önden"), ("threequarter", "3/4 (35°)"), ("side", "yandan (90°)")]
    rows = []
    for tag, title in (("faz6", "ÖNCE (Faz 6)"), ("faz6a", "SONRA (Faz 6a)")):
        rows.append(row([Image.open(os.path.join(bdir, "%s_%s.png" % (tag, v))).convert("RGB") for v, _ in views],
                        ["%s %s" % (title, t) for _, t in views], 560))
    stack(rows).save(os.path.join(out, "gogus_blender_once_sonra.jpg"), quality=90)

    def load(d, name):
        return Image.open(os.path.join(d, name + ".jpg")).convert("RGB")

    rows = []
    for d, title in ((before, "ÖNCE (Faz 6)"), (after, "SONRA (Faz 6a)")):
        ims = [load(d, "%s_closeup_chest_front" % WHO), load(d, "%s_closeup_chest_threequarter" % WHO),
               load(d, "%s_rest_side" % WHO).crop(SIDE_CROP)]
        rows.append(row(ims, ["%s önden" % title, "%s 35°" % title, "%s yandan" % title], 520))
    stack(rows).save(os.path.join(out, "gogus_unity_once_sonra.jpg"), quality=90)

    rv = [("front", "önden"), ("halfprofile", "yarım profil (30°)"), ("threequarter", "3/4 (45°)"),
          ("side", "yandan (90°)")]
    row([load(after, "%s_rest_%s" % (WHO, v)) for v, _ in rv], [t for _, t in rv], 900).save(
        os.path.join(out, "kadin_dinlenme_tam_boy.jpg"), quality=88)

    grows = [F4.row([load(after, "%s_%s_%d" % (WHO, c, k)) for k in (1, 2, 3)], 380) for c in F4.CLIPS]
    a = F4.stack(grows[:6], F4.CLIPS[:6])
    b = F4.stack(grows[6:], F4.CLIPS[6:])
    sheet = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), F4.BG)
    sheet.paste(a, (0, 0))
    sheet.paste(b, (a.width, 0))
    sheet.save(os.path.join(out, "gestures_TeacherFemale.jpg"), quality=88)
    print("faz6a önizlemeleri:", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
