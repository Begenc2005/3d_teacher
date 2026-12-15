"""Faz 6 önizlemeleri (kadın, Unity URP çizimlerinden; referans: docs/previews/final, 5f1202c).

  python3 Tools/ci/compose_faz6.py <faz4_stills> <çıktı_dir>

<faz4_stills>: TeacherFaz4Previews.Render_Faz4Stills çıktısı (CI günlüğünden extract_log_files.py ile).
Çıktılar:
  kadin_yuz_unity.jpg          üst satır Blender referansı (docs/previews/final/TeacherFemale_face.jpg: önden, yarım
                               profil), alt satırlar Unity: yüz önden / 35°, göz ve kirpik yakın planı önden / 35°
  kadin_dinlenme_tam_boy.jpg   dinlenme pozu önden / yarım profil (30°) / 3/4 (45°) / yandan (90°), telefon kadrajı
  kadin_omuz_unity.jpg         omuz ve üst gövde yakın planı, önden ve 35° (kumaş dokusu)
  gestures_TeacherFemale.jpg   11 jestin her birinden üç kare (%25, %50, %75)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compose_faz4 as F4  # noqa: E402
from compose_faz5a import WHO, row, stack  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def main(stills, out_dir):
    os.makedirs(out_dir, exist_ok=True)

    def load(name):
        return Image.open(os.path.join(stills, name + ".jpg")).convert("RGB")

    ref = Image.open(os.path.join(ROOT, "docs/previews/final/TeacherFemale_face.jpg")).convert("RGB")
    w = ref.width // 2
    rows = [row([ref.crop((0, 0, w, ref.height)), ref.crop((w, 0, ref.width, ref.height))],
                ["REFERANS Blender (final, 5f1202c) önden", "REFERANS yarım profil"], 520),
            row([load("%s_closeup_face_%s" % (WHO, v)) for v in ("front", "threequarter")],
                ["Unity yüz önden", "Unity yüz 35°"], 520),
            row([load("%s_closeup_eyes_%s" % (WHO, v)) for v in ("front", "threequarter")],
                ["Unity göz kapağı ve kirpik önden", "Unity göz 35°"], 260)]
    stack(rows).save(os.path.join(out_dir, "kadin_yuz_unity.jpg"), quality=90)

    views = [("front", "önden"), ("halfprofile", "yarım profil (30°)"), ("threequarter", "3/4 (45°)"),
             ("side", "yandan (90°)")]
    row([load("%s_rest_%s" % (WHO, v)) for v, _ in views], [t for _, t in views], 900).save(
        os.path.join(out_dir, "kadin_dinlenme_tam_boy.jpg"), quality=88)

    rows = []
    for part, title in (("shoulder", "omuz"), ("chest", "üst gövde")):
        rows.append(row([load("%s_closeup_%s_%s" % (WHO, part, v)) for v in ("front", "threequarter")],
                        ["%s önden" % title, "%s 35°" % title], 440))
    stack(rows).save(os.path.join(out_dir, "kadin_omuz_unity.jpg"), quality=88)

    grows = [F4.row([load("%s_%s_%d" % (WHO, c, k)) for k in (1, 2, 3)], 380) for c in F4.CLIPS]
    a = F4.stack(grows[:6], F4.CLIPS[:6])
    b = F4.stack(grows[6:], F4.CLIPS[6:])
    sheet = Image.new("RGB", (a.width + b.width, max(a.height, b.height)), F4.BG)
    sheet.paste(a, (0, 0))
    sheet.paste(b, (a.width, 0))
    sheet.save(os.path.join(out_dir, "gestures_TeacherFemale.jpg"), quality=88)
    print("faz6 önizlemeleri:", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
