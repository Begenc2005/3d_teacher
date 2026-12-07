#!/usr/bin/env bash
# Konuşma videoları: espeak-ng TTS -> fonem zamanları -> vizemler -> Blender render -> ffmpeg (H.264, 720p).
# Kullanım: Tools/blender/make_speech_videos.sh [--style realistic|stylized|mid] [male|female ...]
#          Tools/blender/make_speech_videos.sh --style mid --face female_1     (yüz varyasyonu)
# Çıktı: docs/previews/<A|B>/<Ad>_speech.mp4, docs/previews/C/<yüz>/<Ad>_speech.mp4
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
WORK="${WORK:-/tmp/teacher_build}"
STYLE=realistic; WHO=(); FACE=""
while [ $# -gt 0 ]; do
  case "$1" in --style) STYLE="$2"; shift 2 ;; --face) FACE="$2"; shift 2 ;; *) WHO+=("$1"); shift ;; esac
done
export TEACHER_STYLE="$STYLE"
if [ -n "$FACE" ]; then
  export TEACHER_FACE="$FACE"
  WHO=("$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.FACE['character'])")")
fi
[ ${#WHO[@]} -eq 0 ] && WHO=(female male)
SP="$WORK/speech"
python3 "$ROOT/Tools/visemes/make_speech.py" "$SP"
for w in "${WHO[@]}"; do
  name=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.CHARACTERS['$w']['unity_name'])")
  vdir=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.variant_dir('$w'))")
  pdir=$(python3 -c "import sys; sys.path.insert(0, '$HERE'); import teacher_spec as S; print(S.previews_dir())")
  frames="$WORK/frames/$STYLE/${FACE:+$FACE/}$name"
  rm -rf "$frames"; mkdir -p "$frames" "$pdir"
  blender -b --python-exit-code 1 "$vdir/$name.blend" -P "$HERE/speech_video.py" -- "$w" "$SP/speech.json" "$frames" 25
  ffmpeg -y -loglevel error -framerate 25 -i "$frames/f%04d.png" -i "$SP/speech.wav" \
    -c:v libx264 -preset veryfast -crf 27 -pix_fmt yuv420p -vf "scale=1280:720" \
    -c:a aac -b:a 64k -ar 44100 -shortest -movflags +faststart "$pdir/${name}_speech.mp4"
  echo "video: $pdir/${name}_speech.mp4"
done
