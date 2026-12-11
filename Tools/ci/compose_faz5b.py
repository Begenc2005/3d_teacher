"""Faz 5b önizlemeleri (kadın omuz hattı), Unity URP çizimlerinden.

  python3 Tools/ci/compose_faz5b.py <faz4_stills> <çıktı_dir>

<faz4_stills>: TeacherFaz4Previews.Render_Faz4Stills çıktısı (CI günlüğünden extract_log_files.py ile).
Çıktılar:
  kadin_dinlenme_tam_boy.jpg   dinlenme pozu önden / 3/4 (45°) / yandan (90°), telefon penceresi kadrajı
  kadin_omuz_unity.jpg         omuz hattı (boyun-omuz eğimi, akromiyon köşesi, kol dikişi) ve üst gövde, önden ve 35°
"""
import os
import sys

from compose_faz5a import WHO, row, stack
from PIL import Image


def main(stills, out_dir):
    os.makedirs(out_dir, exist_ok=True)

    def load(name):
        return Image.open(os.path.join(stills, name + ".jpg")).convert("RGB")

    views = [("front", "önden"), ("threequarter", "3/4 (45°)"), ("side", "yandan (90°)")]
    rest = row([load("%s_rest_%s" % (WHO, v)) for v, _ in views], [t for _, t in views], 900)
    rest.save(os.path.join(out_dir, "kadin_dinlenme_tam_boy.jpg"), quality=88)
    rows = []
    for part, title in (("shoulder", "omuz"), ("chest", "üst gövde")):
        rows.append(row([load("%s_closeup_%s_%s" % (WHO, part, v)) for v in ("front", "threequarter")],
                        ["%s önden" % title, "%s 35°" % title], 440))
    stack(rows).save(os.path.join(out_dir, "kadin_omuz_unity.jpg"), quality=88)
    print("faz5b önizlemeleri:", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
