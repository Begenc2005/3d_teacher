#!/usr/bin/env bash
# Öğretmen karakterlerini baştan üretir (başsız Blender 4.2 LTS + MPFB2 + MakeHuman CC0 paketleri).
#
# Kullanım:  Tools/blender/build_all.sh [male|female ...]
# Ön koşullar (bkz. Tools/blender/README.md): blender PATH'te, MPFB eklentisi kurulu, varlık paketleri
# MPFB kullanıcı veri klasörüne açılmış, sistem Python'unda numpy + Pillow.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${WORK:-/tmp/teacher_build}"
mkdir -p "$WORK"
WHO=("$@")
[ ${#WHO[@]} -eq 0 ] && WHO=(male female)

for w in "${WHO[@]}"; do
  echo "=== $w: A montaj"
  blender -b -P "$HERE/build_a_assemble.py" -- "$w" "$WORK/a_$w.blend"
  echo "=== $w: B geometri"
  blender -b "$WORK/a_$w.blend" -P "$HERE/build_b_geometry.py" -- "$w" "$WORK/b_$w.blend"
  echo "=== $w: C1 üçgen verisi"
  blender -b "$WORK/b_$w.blend" -P "$HERE/c1_export_tris.py" -- "$w" "$WORK/tri_$w.npz"
  echo "=== $w: C2 dokular"
  python3 "$HERE/textures.py" "$w" "$WORK/tri_$w.npz"
  echo "=== $w: C3 atlas, LOD1, FBX"
  blender -b "$WORK/b_$w.blend" -P "$HERE/c3_finalize.py" -- "$w"
  if [ "${SKIP_PREVIEWS:-0}" != "1" ]; then
    echo "=== $w: önizlemeler"
    name=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.CHARACTERS['$w']['unity_name'])")
    blender -b "$HERE/../../Art/Characters/$name/$name.blend" -P "$HERE/previews.py" -- "$w"
  fi
done
