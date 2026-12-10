#!/usr/bin/env bash
# Öğretmen karakterlerini baştan üretir (başsız Blender 4.2 LTS + MPFB2 + MakeHuman CC0 paketleri).
#
# Kullanım:
#   Tools/blender/build_all.sh [--style realistic|stylized|mid] [male|female ...]
#   Tools/blender/build_all.sh --style mid --face male_2 [--face female_1 ...]
#   Tools/blender/build_all.sh --style mid --face female_3 --scarf s2      # başörtüsü stili (scarves/s2.json)
#
#   realistic = varyant A "gerçekçi-yumuşak", stylized = varyant B "yarı stilize",
#   mid = C "orta" (A ile B'nin karışımı; katsayı TEACHER_STYLE_MIX, varsayılan 0.5).
#   --face <ad>: Tools/blender/faces/<ad>.json yüz varyasyonu (karakteri dosya belirler).
#   --scarf <id>: Tools/blender/scarves/<id>.json başörtüsü stili (kadın; birden çok verilebilir). Verilmezse
#   varsayılan stil (teacher_spec.DEFAULT_SCARF) kullanılır ve çıktı yolları değişmez.
#
#   Çıktılar: Art/Variants/<A|B>/<Ad>/ ya da Art/Variants/C/<yüz>/<Ad>/ ve docs/previews/<X>[/<yüz>]/
#   (Assets/Characters'a dokunmaz; seçilen yüz promote_variant.sh ile taşınır).
#   PREVIEWS=full|choice|scarf|none (varsayılan full): choice = yalnızca seçim görselleri ve tam görünümler;
#   scarf = başörtüsü karşılaştırması (görünümler, arkadan, çakışma pozları, çene açık).
# Ön koşullar (bkz. Tools/blender/README.md): blender PATH'te, MPFB eklentisi kurulu, varlık paketleri
# MPFB kullanıcı veri klasörüne açılmış, sistem Python'unda numpy + Pillow.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="${WORK:-/tmp/teacher_build}"
STYLE=realistic
WHO=()
FACES=()
SCARVES=()
while [ $# -gt 0 ]; do
  case "$1" in
    --style) STYLE="$2"; shift 2 ;;
    --style=*) STYLE="${1#*=}"; shift ;;
    --face) FACES+=("$2"); shift 2 ;;
    --face=*) FACES+=("${1#*=}"); shift ;;
    --scarf) SCARVES+=("$2"); shift 2 ;;
    --scarf=*) SCARVES+=("${1#*=}"); shift ;;
    *) WHO+=("$1"); shift ;;
  esac
done
case "$STYLE" in realistic|stylized|mid) ;; *) echo "--style realistic|stylized|mid olmalı" >&2; exit 2 ;; esac
export TEACHER_STYLE="$STYLE"
[ "${SKIP_PREVIEWS:-0}" = "1" ] && PREVIEWS=none
PREVIEWS="${PREVIEWS:-full}"

spec() {  # spec <python ifadesi>  (TEACHER_STYLE / TEACHER_FACE ortamıyla)
  python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print($1)"
}

build_one() {  # build_one <male|female> <iş klasörü>
  local w="$1" wd="$2"
  mkdir -p "$wd"
  echo "=== $w ${TEACHER_FACE:-}: A montaj"
  blender -b --python-exit-code 1 -P "$HERE/build_a_assemble.py" -- "$w" "$wd/a_$w.blend"
  echo "=== $w ${TEACHER_FACE:-}: B geometri"
  blender -b --python-exit-code 1 "$wd/a_$w.blend" -P "$HERE/build_b_geometry.py" -- "$w" "$wd/b_$w.blend"
  echo "=== $w ${TEACHER_FACE:-}: C1 üçgen verisi"
  blender -b --python-exit-code 1 "$wd/b_$w.blend" -P "$HERE/c1_export_tris.py" -- "$w" "$wd/tri_$w.npz"
  echo "=== $w ${TEACHER_FACE:-}: C2 dokular"
  python3 "$HERE/textures.py" "$w" "$wd/tri_$w.npz"
  echo "=== $w ${TEACHER_FACE:-}: B2 doğal dinlenme pozuna yeniden bağlama"
  blender -b --python-exit-code 1 "$wd/b_$w.blend" -P "$HERE/b2_rest_pose.py" -- "$w" "$wd/b2_$w.blend"
  echo "=== $w ${TEACHER_FACE:-}: C3 atlas, LOD1, FBX"
  blender -b --python-exit-code 1 "$wd/b2_$w.blend" -P "$HERE/c3_finalize.py" -- "$w"
  if [ "$PREVIEWS" != "none" ]; then
    echo "=== $w ${TEACHER_FACE:-}: önizlemeler ($PREVIEWS)"
    local name vdir
    name=$(spec "S.CHARACTERS['$w']['unity_name']")
    vdir=$(spec "S.variant_dir('$w')")
    WORK="$wd" PREVIEWS="$PREVIEWS" blender -b --python-exit-code 1 "$vdir/$name.blend" -P "$HERE/previews.py" -- "$w"
  fi
}

for sc in "${SCARVES[@]}"; do
  [ -f "$HERE/scarves/$sc.json" ] || { echo "başörtüsü dosyası yok: $HERE/scarves/$sc.json" >&2; exit 2; }
done

if [ ${#FACES[@]} -gt 0 ]; then
  [ "$STYLE" = "mid" ] || { echo "--face yalnızca --style mid ile" >&2; exit 2; }
  for f in "${FACES[@]}"; do
    [ -f "$HERE/faces/$f.json" ] || { echo "yüz dosyası yok: $HERE/faces/$f.json" >&2; exit 2; }
    export TEACHER_FACE="$f"
    w=$(spec "S.FACE['character']")
    if [ "$w" = "female" ] && [ ${#SCARVES[@]} -gt 0 ]; then
      for sc in "${SCARVES[@]}"; do
        export TEACHER_SCARF="$sc"
        build_one "$w" "$WORK/$STYLE/$f/$sc"
      done
      unset TEACHER_SCARF
    else
      build_one "$w" "$WORK/$STYLE/$f"
    fi
  done
else
  [ ${#WHO[@]} -eq 0 ] && WHO=(male female)
  for w in "${WHO[@]}"; do
    build_one "$w" "$WORK/$STYLE"
  done
fi
