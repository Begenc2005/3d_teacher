#!/usr/bin/env bash
# Seçilen görünüm varyantını Unity'nin gördüğü sete taşır.
#   Tools/blender/promote_variant.sh A|B
#   Tools/blender/promote_variant.sh C male_2 female_1      (C: seçilen erkek ve kadın yüzü)
#   Tools/blender/promote_variant.sh C male_1 female_3 s2   (C + başörtüsü stili: Art/Variants/C/female_3/s2/)
# Art/Variants/<X>[/<yüz>]/<Ad>/{<Ad>_LOD0.fbx,<Ad>_LOD1.fbx,Textures/} -> Assets/Characters/<Ad>/
# Art/Variants/<X>[/<yüz>]/<Ad>/<Ad>.blend, _report.json             -> Art/Characters/<Ad>/
# Mevcut .meta dosyaları (GUID'ler) korunur; yeni dosyalara make_metas.py .meta yazar.
set -euo pipefail
V="${1:?A, B ya da C <erkek_yüzü> <kadın_yüzü>}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
declare -A SUB=([TeacherMale]="" [TeacherFemale]="")
if [ "$V" = "C" ]; then
  SUB[TeacherMale]="${2:?erkek yüzü (ör. male_2)}/"
  SUB[TeacherFemale]="${3:?kadın yüzü (ör. female_1)}/"
  [ -n "${4:-}" ] && SUB[TeacherFemale]="${SUB[TeacherFemale]}$4/"
fi
for name in TeacherMale TeacherFemale; do
  src="$ROOT/Art/Variants/$V/${SUB[$name]}$name"
  [ -d "$src" ] || { echo "yok: $src" >&2; exit 1; }
  dst="$ROOT/Assets/Characters/$name"
  mkdir -p "$dst/Textures" "$ROOT/Art/Characters/$name"
  cp "$src/${name}_LOD0.fbx" "$src/${name}_LOD1.fbx" "$dst/"
  find "$dst/Textures" -name '*.png' -delete
  cp "$src/Textures/"*.png "$dst/Textures/"
  cp "$src/$name.blend" "$src/${name}_report.json" "$ROOT/Art/Characters/$name/"
  # .blend'in doku yollarını Assets/Characters/<Ad>/Textures'a yönlendir
  blender -b "$ROOT/Art/Characters/$name/$name.blend" --python-expr "import bpy; bpy.ops.file.find_missing_files(directory='$dst/Textures'); bpy.ops.file.make_paths_relative(); bpy.ops.wm.save_mainfile(compress=True)" >/dev/null
done
python3 "$ROOT/Tools/blender/make_metas.py" "$ROOT/Assets/Characters"
echo "Varyant $V ${2:-} ${3:-} ${4:-} Assets/Characters'a taşındı; Art/Characters/*.blend dokuları Assets/Characters/<Ad>/Textures'tan okur."
