#!/usr/bin/env bash
# Seçilen görünüm varyantını Unity'nin gördüğü sete taşır.
#   Tools/blender/promote_variant.sh A|B
# Art/Variants/<X>/<Ad>/{<Ad>_LOD0.fbx,<Ad>_LOD1.fbx,Textures/} -> Assets/Characters/<Ad>/
# Art/Variants/<X>/<Ad>/<Ad>.blend, _report.json             -> Art/Characters/<Ad>/
# Mevcut .meta dosyaları (GUID'ler) korunur; yeni dosyalara make_metas.py .meta yazar.
set -euo pipefail
V="${1:?A veya B}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
for name in TeacherMale TeacherFemale; do
  src="$ROOT/Art/Variants/$V/$name"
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
echo "Varyant $V Assets/Characters'a taşındı; Art/Characters/*.blend dokuları Assets/Characters/<Ad>/Textures'tan okur."
