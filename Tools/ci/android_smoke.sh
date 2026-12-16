#!/usr/bin/env bash
# Faz 7b: APK açılış duman testi (Android emülatöründe).
# Kullanım: android_smoke.sh <apk_dizini|apk> <çıktı_dizini> [etiket] [katı: 1|0]
#
# CI'da x86_64 Android 14 emülatörüne aynı projenin x86_64 duman testi APK'sı kurulur (çevirisiz; grafik SwiftShader,
# yazılım). Katı kipte (1) başarı ölçütü:
#   - Unity ilk sahnede "STARTUP_READY" yazdı (TeacherPhoneDemo.Prewarm sonu: sahne yüklendi, Start bitti, arayüz
#     kuruldu, gölgelendirici ısınması bitti, Loading ekranı kalktı);
#   - ardından "STARTUP_FRAMES" ile kare döngüsünün sürdüğü (hazır olduktan sonra > 0 kare) görüldü;
#   - süreç ölmedi (çökme/ANR yok);
#   - ekran görüntüsü alınabildiyse açılış renginde (koyu gri) düz değil. Emülatörün ekran yakalaması tamamen siyah
#     dönerse (Android 14 + SwiftShader'da adb screencap böyle) görüntü emülatör konsolundan alınır; o da siyahsa
#     uyarı verilir, ölçüt düşmez.
# Katı olmayan kip (0) yalnız raporlar; çıkış kodu hep 0. Takılınca bütün iş parçacıklarının yığını dökülür.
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
# açılıştan hemen sonra sistem hâlâ oturuyor (Android 14'te ilk başlatılan etkinlik sistemce kapatılabiliyor)
until [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ]; do sleep 2; done
adb shell input keyevent 82 > /dev/null 2>&1 || true
sleep 20
ACT=$(adb shell cmd package resolve-activity --brief "$PKG" | tr -d '\r' | tail -1)

ready=0; frames=0; died=0; seen=""; t_ready=-1; attempt=0
while :; do
  attempt=$((attempt + 1))
  adb logcat -c
  t0=$(date +%s)
  adb shell am start -W -n "$ACT" > "$OUT/am_start_$attempt.txt" 2>&1 || true
  ready=0; frames=0; died=0; seen=""; t_ready=-1
  for i in $(seq 1 "$WAIT"); do
    sleep 1
    p=$(adb shell pidof "$PKG" | tr -d '\r')
    [ -n "$p" ] && seen="$p"
    if [ -n "$seen" ] && [ -z "$p" ]; then died=1; break; fi
    log=$(adb logcat -d -s Unity:* 2>/dev/null)
    if [ "$ready" = 0 ] && grep -q "STARTUP_READY" <<< "$log"; then ready=1; t_ready=$(( $(date +%s) - t0 )); fi
    if grep -q "STARTUP_FRAMES" <<< "$log"; then frames=1; break; fi
  done
  # sistem etkinliği düzenli kapattıysa (çökme değil: APP_CMD_DESTROY + "Quitting process", işaret yok) bir kez daha
  if [ "$died" = 1 ] && [ "$ready" = 0 ] && [ "$attempt" -lt 2 ] && \
     adb logcat -d -s Unity:* 2>/dev/null | grep -q "APP_CMD_DESTROY" && \
     ! adb logcat -d 2>/dev/null | grep -qE "Fatal signal|FATAL EXCEPTION|ANR in"; then
    echo "[$LABEL] etkinlik sistemce düzenli kapatıldı (çökme yok); yeniden başlatılıyor"
    adb logcat -d -s Unity:* ActivityManager:* | grep -E "APP_CMD|Quitting|has died|Start proc" | head -20
    sleep 5
    continue
  fi
  break
done
echo "[$LABEL] başlatma denemesi: $attempt"
t1=$(date +%s)
p=$(adb shell pidof "$PKG" | tr -d '\r')
[ -n "$seen" ] && [ -z "$p" ] && died=1

# ekran görüntüsü: önce adb screencap; tamamen siyahsa emülatör konsolundan (konak tarafı)
stat_png() {
  python3 - "$1" <<'PY' 2>/dev/null || echo "-1 -1"
import sys
from PIL import Image, ImageStat
st = ImageStat.Stat(Image.open(sys.argv[1]).convert("RGB"))
print("%.1f %.1f" % (max(st.mean), max(st.stddev)))
PY
}
shot="$OUT/smoke_screen.png"
adb exec-out screencap -p > "$shot" 2>/dev/null || true
read -r mean std <<< "$(stat_png "$shot")"
src="adb screencap"
if awk -v m="$mean" 'BEGIN{exit !(m < 1)}'; then
  mkdir -p "$OUT/emu"
  adb emu screenrecord screenshot "$(cd "$OUT/emu" && pwd)" > /dev/null 2>&1 || true
  sleep 2
  e=$(ls -t "$OUT"/emu/*.png 2>/dev/null | head -1)
  if [ -n "$e" ]; then
    cp "$e" "$shot"; src="emülatör konsolu"
    read -r mean std <<< "$(stat_png "$shot")"
  fi
fi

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
echo "[$LABEL] STARTUP_READY: $ready (açılıştan $t_ready sn), STARTUP_FRAMES: $frames, süreç öldü: $died, süreç: ${p:-yok} (toplam $((t1 - t0)) sn)"
grep -oE "STARTUP_(READY|FRAMES).*" "$OUT/logcat.txt" | head -2
grep -oE "Displayed $PKG[^ ]* \+[0-9a-z]+" "$OUT/logcat.txt" | head -1
grep -E "Fatal signal" "$OUT/logcat.txt" | head -2
echo "[$LABEL] ekran ($src): en büyük kanal ortalaması $mean, sapma $std"
python3 Tools/ci/dump_to_log.py "$OUT" "smoke/$LABEL" "$shot" || true
adb shell am force-stop "$PKG" > /dev/null 2>&1 || true
if [ "$STRICT" != 1 ]; then
  echo "[$LABEL] (karşılaştırma; sonuç işi etkilemez)"
  exit 0
fi
ok=1
[ "$ready" = 1 ] || { echo "::error::Unity STARTUP_READY yazmadı ($WAIT sn)"; ok=0; }
[ "$frames" = 1 ] || { echo "::error::STARTUP_FRAMES yok (kare döngüsü ilerlemiyor)"; ok=0; }
[ "$died" = 0 ] || { echo "::error::uygulama süreci öldü (çökme)"; ok=0; }
[ -n "$p" ] || { echo "::error::uygulama süreci açık değil"; ok=0; }
if awk -v m="$mean" 'BEGIN{exit !(m < 1)}'; then
  echo "::warning::ekran görüntüsü alınamadı (tamamen siyah: emülatörün yakalama kısıtı); ölçüt günlükteki işaretler"
elif awk -v s="$std" 'BEGIN{exit !(s < 3)}'; then
  echo "::error::ekran tek renk (ortalama $mean, sapma $std): açılış renginde kaldı"; ok=0
fi
[ "$ok" = 1 ] && echo "DUMAN TESTİ GEÇTİ"
[ "$ok" = 1 ]
