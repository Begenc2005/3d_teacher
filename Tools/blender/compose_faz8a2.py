"""Faz 8a2 kıyas görselleri (docs/previews/faz8a2). Önce = Faz 8a1 (main), sonra = Faz 8a2; aynı kamera ve ışık
(previews.py PREVIEWS=refviews, dinlenme pozu; PREVIEW_SCALE ile k kat çözünürlük). Görseller compose_faz8a1 ile aynı:

python3 Tools/blender/compose_faz8a2.py <8a1_k1> <8a2_k1> <8a1_k2> <8a2_k2> <8a1_k4> <8a2_k4> <out_dir>
  dinlenme_4aci.jpg, siluet_kiyas.jpg (Faz 8a1 KIRMIZI, Faz 8a2 YEŞİL), kalca_yakin.jpg
python3 Tools/blender/compose_faz8a2.py --unity <8a1_stills> <8a2_stills> <out_dir>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compose_faz8a1 as C  # noqa: E402

NAMES = ("Faz 8a1", "Faz 8a2")
NOTES = ("pürüzsüz kalça ve etek, faz8a1/dinlenme_4aci ile aynı kamera ve ışık",
         "kalça %5 ince, popo ~9 mm içeride, etek ucu orantılı; bel ve üstü aynı")

if __name__ == "__main__":
    if sys.argv[1] == "--unity":
        C.unity(*sys.argv[2:5], tags=("ÖNCE (Faz 8a1, main)", "SONRA (Faz 8a2)"))
    else:
        C.main(*sys.argv[1:8], names=NAMES, notes=NOTES)
