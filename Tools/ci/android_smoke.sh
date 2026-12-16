#!/usr/bin/env bash
# Faz 7b: APK açılış duman testi (Android emülatöründe).
# Kullanım: android_smoke.sh <apk_dizini|apk> <çıktı_dizini> [etiket] [katı: 1|0]
#
# Emülatör x86_64 Android (google_apis): APK yalnız arm64-v8a ise sistem imajı ARM kodunu çevirerek çalıştırır.
# Grafik: SwiftShader (yazılım). Katı kipte (1, bu dalın APK'sı) başarı ölçütü: Unity ilk sahnede "STARTUP_READY"
# yazdı (TeacherPhoneDemo.Prewarm sonu: arayüz kuruldu, ısınma bitti), süreç açık, çökme/ANR yok ve ekran görüntüsü
# düz tek renk değil. Katı olmayan kip (0, karşılaştırma APK'ları: eski sürümlerde işaret yok) yalnız raporlar:
# süreç ayakta mı, ne zaman öldü, ekran neye benziyor; çıkış kodu hep 0.
set -u
SRC="$1"
OUT="$2"
LABEL="${3:-current}"
STRICT="${4:-1}"
PKG=com.ummanmekdep.teacher3d
WAIT=${SMOKE_WAIT:-150}
mkdir -p "$OUT"
if [ -f "$SRC" ]; then APK="$SRC"; else APK=$(find "$SRC" -name '*.apk' -print -quit 2>/dev/null); fi
echo "======== [$LABEL] $APK ========"
if [ -z "$APK" ]; then
  echo "[$LABEL] APK yok"
  [ "$STRICT" = 1 ] && { echo "::error::APK yok"; exit 1; }
  exit 0
fi
adb wait-for-device
adb root > /dev/null 2>&1 && adb wait-for-device || true
echo "[$LABEL] ABI: $(adb shell getprop ro.product.cpu.abilist | tr -d '\r')  Android: $(adb shell getprop ro.build.version.release | tr -d '\r')"
adb uninstall "$PKG" > /dev/null 2>&1 || true
if ! adb install -r -g "$APK"; then
  echo "[$LABEL] APK kurulamadı"
  [ "$STRICT" = 1 ] && { echo "::error::APK kurulamadı"; exit 1; }
  exit 0
fi
adb logcat -c
t0=$(date +%s)
adb shell monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 > /dev/null 2>&1
ready=0; died=0; pid=""; seen=""
for i in $(seq 1 "$WAIT"); do
  sleep 1
  p=$(adb shell pidof "$PKG" | tr -d '\r')
  [ -n "$p" ] && seen="$p"
  if [ -n "$seen" ] && [ -z "$p" ]; then died=1; break; fi
  if adb logcat -d -s Unity:* 2>/dev/null | grep -q "STARTUP_READY"; then ready=1; break; fi
done
t1=$(date +%s)
# Ekran: yazılım çiziminde (SwiftShader) ilk tam kare gölgelendiricileri derlerken uzun sürebilir; işaretten sonra
# görüntü tek renk olmayana dek 5 sn'de bir ekran alınır (en çok SHOT_WAIT sn).
std=0; shot_t=-1
for k in $(seq 0 5 "${SHOT_WAIT:-120}"); do
  adb exec-out screencap -p > "$OUT/smoke_screen.png" 2>/dev/null || true
  std=$(python3 - "$OUT/smoke_screen.png" <<'PY' 2>/dev/null || echo 0
import sys
from PIL import Image, ImageStat
print(max(ImageStat.Stat(Image.open(sys.argv[1]).convert("RGB")).stddev))
PY
)
  if awk -v s="$std" 'BEGIN{exit !(s >= 3)}'; then shot_t=$k; break; fi
  [ "$ready" = 1 ] || [ "$k" -ge 20 ] && [ "$ready" != 1 ] && break
  sleep 5
done
echo "[$LABEL] ekran tek renk olmaktan çıktı: $([ "$shot_t" -ge 0 ] && echo "işaretten $shot_t sn sonra" || echo hayır)"
p=$(adb shell pidof "$PKG" | tr -d '\r')
[ -n "$seen" ] && [ -z "$p" ] && died=1
# takıldıysa (süreç açık, işaret yok): bütün iş parçacıklarının yığını — Unity nerede bekliyor?
if [ "$ready" != 1 ] && [ -n "$p" ]; then
  adb shell debuggerd -b "$p" > "$OUT/stacks.txt" 2>&1 || true
  echo "---- [$LABEL] takıldı: iş parçacığı yığınları (debuggerd -b) ----"
  awk '/^"/{keep = ($0 ~ /Unity|ekdep|teacher3d|Gfx|Vk|GL|Swappy|Choreo|main/)} keep' "$OUT/stacks.txt" | head -300
fi
adb logcat -d > "$OUT/logcat.txt" || true
echo "---- [$LABEL] logcat (Unity, ActivityManager, hatalar) ----"
grep -E " Unity |ActivityManager.*$PKG|Displayed .*$PKG|has died|FATAL|ANR in|Fatal signal|F DEBUG|F libc|Abort message" "$OUT/logcat.txt" | grep -v "^--" | tail -120
echo "---- [$LABEL] sonuç ----"
echo "[$LABEL] STARTUP_READY: $ready, süreç öldü: $died (açılıştan $((t1 - t0)) sn), süreç: ${p:-yok}"
grep -o "STARTUP_READY.*" "$OUT/logcat.txt" | head -1
grep -oE "Displayed $PKG[^ ]* \+[0-9a-z]+" "$OUT/logcat.txt" | head -1
grep -E "Fatal signal" "$OUT/logcat.txt" | head -2
python3 - "$OUT/smoke_screen.png" <<'PY' || true
import sys
from PIL import Image, ImageStat
im = Image.open(sys.argv[1]).convert("RGB")
st = ImageStat.Stat(im)
print("ekran %dx%d ortalama %s sapma %s" % (im.size[0], im.size[1], [round(x) for x in st.mean], [round(x, 1) for x in st.stddev]))
open(sys.argv[1] + ".std", "w").write(str(max(st.stddev)))
PY
python3 Tools/ci/dump_to_log.py "$OUT" "smoke/$LABEL" "$OUT/smoke_screen.png" || true
adb shell am force-stop "$PKG" > /dev/null 2>&1 || true
if [ "$STRICT" != 1 ]; then
  echo "[$LABEL] (karşılaştırma; sonuç işi etkilemez)"
  exit 0
fi
std=$(cat "$OUT/smoke_screen.png.std" 2>/dev/null || echo 0)
ok=1
[ "$ready" = 1 ] || { echo "::error::Unity STARTUP_READY yazmadı ($WAIT sn)"; ok=0; }
[ "$died" = 0 ] || { echo "::error::uygulama süreci öldü (çökme)"; ok=0; }
[ -n "$p" ] || { echo "::error::uygulama süreci açık değil"; ok=0; }
awk -v s="$std" 'BEGIN{exit !(s < 3)}' && { echo "::error::ekran tek renk (sapma $std)"; ok=0; }
[ "$ok" = 1 ] && echo "DUMAN TESTİ GEÇTİ"
[ "$ok" = 1 ]
