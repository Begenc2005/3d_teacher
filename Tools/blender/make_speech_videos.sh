#!/usr/bin/env bash
# Konuşma videoları: espeak-ng TTS -> fonem zamanları -> vizemler -> Blender render -> ffmpeg (H.264, 720p).
# Kullanım: Tools/blender/make_speech_videos.sh [--style realistic|stylized] [male|female ...]
# Çıktı: docs/previews/<A|B>/<Ad>_speech.mp4
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WORK="${WORK:-/tmp/teacher_build}"
STYLE=realistic; WHO=()
while [ $# -gt 0 ]; do
  case "$1" in --style) STYLE="$2"; shift 2 ;; *) WHO+=("$1"); shift ;; esac
done
[ ${#WHO[@]} -eq 0 ] && WHO=(female male)
export TEACHER_STYLE="$STYLE"
SP="$WORK/speech"
python3 "$ROOT/Tools/visemes/make_speech.py" "$SP"
for w in "${WHO[@]}"; do
  name=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.CHARACTERS['$w']['unity_name'])")
  vdir=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.variant_dir('$w'))")
  pdir=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.previews_dir())")
  frames="$WORK/frames/$STYLE/$name"
  rm -rf "$frames"; mkdir -p "$frames" "$pdir"
  blender -b "$vdir/$name.blend" -P "$HERE/speech_video.py" -- "$w" "$SP/speech.json" "$frames" 25
  ffmpeg -y -loglevel error -framerate 25 -i "$frames/f%04d.png" -i "$SP/speech.wav" \
    -c:v libx264 -preset veryfast -crf 27 -pix_fmt yuv420p -vf "scale=1280:720" \
    -c:a aac -b:a 64k -ar 44100 -shortest -movflags +faststart "$pdir/${name}_speech.mp4"
  echo "video: $pdir/${name}_speech.mp4"
done
