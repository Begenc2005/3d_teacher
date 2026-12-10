#!/usr/bin/env bash
# Jest klipleri (Faz 2, Faz 4): Rocketbox (MIT) mocap retarget + IK düzeltmeleri -> Unity FBX + önizlemeler.
#
#   Tools/blender/anim/build_anim.sh <rocketbox_anim_dir> [--no-preview]
#
# <rocketbox_anim_dir>: Microsoft-Rocketbox deposunun Assets/Animations/all_animations_max_motextr_static klasörü
#   git clone --filter=blob:none --sparse https://github.com/microsoft/Microsoft-Rocketbox
#   git -C Microsoft-Rocketbox sparse-checkout set Assets/Animations/all_animations_max_motextr_static
# Adımlar:
#   1. build_clips.py   12 klip (.npz): retarget, IK, kadraj ve gövdeye girmeme düzeltmeleri, kadraj raporu.
#                       Faz 4b: kol itmesi iki öğretmenin LOD0 ağıyla ölçülür (mesh_pen.py; kadına Humanoid
#                       eşleme farkı için ek pay), "İÇE GEÇME" satırları klip başına en derin teması yazar
#   2. check_clips.py   iki öğretmende kol->gövde ve başörtüsü->kol çakışma raporu (LOD0 ağlarıyla)
#   3. export_clips.py  Assets/Animations/Teacher/<klip>.fbx + .meta (Humanoid eşlemesi dahil; avatar iskeleti
#                       T-pozunda: tpose_meta.py, kol kas sınırları: human_limits.py)
#   4. preview_clips.py + compose_faz2.py   docs/previews/faz2 (kontak sayfası + klip başına MP4 + birleşik video)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
RB="$1"; shift || true
PREVIEW=1
[[ "${1:-}" == "--no-preview" ]] && PREVIEW=0
WORK="${WORK:-/tmp/umman_anim}"
CLIPS="$WORK/clips"
MALE="$ROOT/Art/Characters/TeacherMale/TeacherMale.blend"
FEMALE="$ROOT/Art/Characters/TeacherFemale/TeacherFemale.blend"
mkdir -p "$CLIPS"

blender -b "$MALE" -P "$HERE/build_clips.py" -- "$RB" "$CLIPS" | grep -E "KLIP|KADRAJ|İTME"
for B in "$MALE" "$FEMALE"; do
  blender -b "$B" -P "$HERE/check_clips.py" -- "$CLIPS" --step 2 | grep "ÇAKIŞMA"
done
blender -b "$MALE" -P "$HERE/export_clips.py" -- "$CLIPS" "$ROOT/Assets/Animations/Teacher" | grep "FBX_KLIP"

if [[ $PREVIEW == 1 ]]; then
  # EEVEE başsız: sanal ekran gerekir (xvfb-run; libegl1 paketi)
  for B in "$MALE" "$FEMALE"; do
    xvfb-run -a -s "-screen 0 1280x1024x24" blender -b "$B" -P "$HERE/preview_clips.py" -- "$CLIPS" "$WORK/frames" \
      | grep "ÖNİZLEME"
  done
  python3 "$HERE/compose_faz2.py" "$WORK/frames" "$ROOT/docs/previews/faz2"
fi
