#!/usr/bin/env bash
# Faz 7b: APK açılış duman testi (Android emülatöründe). Kullanım: android_smoke.sh <apk_dizini> <çıktı_dizini>
#
# Emülatör x86_64 Android 11 (API 30): bu sistem imajları ARM64 uygulamaları çevirerek çalıştırır (APK yalnız
# arm64-v8a). Grafik: SwiftShader (yazılım; GLES 3). Başarı ölçütü: uygulama süreci açık, Unity ilk sahnede
# "STARTUP_READY" yazdı (TeacherPhoneDemo.Prewarm sonu: arayüz kuruldu, ısınma bitti), günlükte FATAL/ANR yok ve
# ekran görüntüsü düz tek renk değil (koyu gri açılış ekranında kalmadı).
set -u
APK=$(find "$1" -name '*.apk' -print -quit)
OUT="$2"
PKG=com.ummanmekdep.teacher3d
WAIT=${SMOKE_WAIT:-180}
mkdir -p "$OUT"
[ -n "$APK" ] || { echo "::error::APK yok"; exit 1; }
adb wait-for-device
echo "ABI: $(adb shell getprop ro.product.cpu.abilist)  Android: $(adb shell getprop ro.build.version.release)"
adb install -r -g "$APK" || { echo "::error::APK kurulamadı"; exit 1; }
adb logcat -c
t0=$(date +%s)
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 > /dev/null
ready=0; crash=0
for i in $(seq 1 "$WAIT"); do
  sleep 1
  if adb logcat -d -s Unity:* 2>/dev/null | grep -q "STARTUP_READY"; then ready=1; break; fi
  if adb logcat -d 2>/dev/null | grep -qE "FATAL EXCEPTION|ANR in $PKG|Fatal signal [0-9]+ .*$PKG"; then crash=1; break; fi
done
t1=$(date +%s)
sleep 4
adb exec-out screencap -p > "$OUT/smoke_screen.png" || true
adb logcat -d > "$OUT/logcat.txt" || true
pid=$(adb shell pidof "$PKG" | tr -d '\r')
echo "---- logcat (Unity, ActivityManager, hatalar) ----"
grep -E " Unity |ActivityManager.*$PKG|Displayed .*$PKG|FATAL|ANR|Fatal signal|DEBUG   :" "$OUT/logcat.txt" | grep -v "^--" | tail -150
echo "---- sonuç ----"
echo "STARTUP_READY: $ready (açılıştan $((t1 - t0)) sn sonra), çökme/ANR: $crash, süreç: ${pid:-yok}"
grep -o "STARTUP_READY.*" "$OUT/logcat.txt" | head -1
grep -oE "Displayed $PKG[^ ]* \+[0-9a-z]+" "$OUT/logcat.txt" | head -1
python3 - "$OUT/smoke_screen.png" <<'PY' || true
import sys
from PIL import Image, ImageStat
im = Image.open(sys.argv[1]).convert("RGB")
st = ImageStat.Stat(im)
print("ekran %dx%d ortalama %s sapma %s" % (im.size[0], im.size[1], [round(x) for x in st.mean], [round(x, 1) for x in st.stddev]))
open(sys.argv[1] + ".std", "w").write(str(max(st.stddev)))
PY
python3 Tools/ci/dump_to_log.py "$OUT" smoke "$OUT/smoke_screen.png" || true
std=$(cat "$OUT/smoke_screen.png.std" 2>/dev/null || echo 0)
ok=1
[ "$ready" = 1 ] || { echo "::error::Unity STARTUP_READY yazmadı ($WAIT sn)"; ok=0; }
[ "$crash" = 0 ] || { echo "::error::çökme/ANR"; ok=0; }
[ -n "$pid" ] || { echo "::error::uygulama süreci kapandı"; ok=0; }
awk -v s="$std" 'BEGIN{exit !(s < 3)}' && { echo "::error::ekran tek renk (sapma $std)"; ok=0; }
[ "$ok" = 1 ] && echo "DUMAN TESTİ GEÇTİ"
[ "$ok" = 1 ]
