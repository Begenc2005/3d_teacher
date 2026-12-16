# Faz 7b — değerlendirme (açılış kilidi + point_board eli)

Kapsam yalnız iki hata: (1) Faz 7a APK'sının telefonda koyu gri ekranda kalması, (2) point_board'da elin tahtanın
içine girmesi. **Model, kadraj ve arayüz değişmedi** (tek yeni metin: açılış ekranındaki "Loading…").

## Özet ve CI

- EditMode: **213/213 geçti** (yeni: `TeacherStartupTests` 3, `TeacherBoardClearanceTests` 2; avuç işaret testi
  point_board'da avucun tahtaya dönük olmasına güncellendi).
- Android APK (ARM64, dağıtılan): 58 337 262 bayt (≤ 60 MB).
- Android açılış duman testi (emülatör): geçti — ayrıntı ve sınırlar §3.

## 1. Açılış: koyu gri ekran

**Neden.** Faz 7'de eklenen `TeacherPhoneDemo.Prewarm()` ilk karelerden birinde `Shader.WarmupAllShaders()`
çağırıyordu. Bu çağrı yüklenmiş bütün gölgelendiricilerin bütün varyantlarını ana iş parçacığında GPU programına
çevirir; URP'nin Lit/Unlit varyant sayısıyla mobilde ilk kare hiç sunulmuyor ve ekranda Android'in açılış penceresinin
rengi (koyu gri) kalıyordu. Faz 6a ile karşılaştırıldı: kare hızı ayarı (Swappy), grafik API'leri (otomatik),
`Screen.orientation`, arka plan kamerası Faz 6a'da da aynıydı (sorunsuz açılıyordu) — değiştirilmedi.

**Düzeltme.**
- `Shader.WarmupAllShaders()` kaldırıldı (projede bu çağrı yok; EditMode testi kaynak kodu tarar).
- Yerine `Assets/Settings/TeacherShaderVariants.shadervariants`: yalnız sahnede ve dört model prefabında kullanılan
  malzemelerin varyantları (malzeme anahtar kelimeleri × URP-Mobile'ın ana ışık gölgesi / yumuşak gölge / ek ışık
  birleşimleri, gölge geçişi dahil). Düzenleyicide (`TeacherShaderVariants.Ensure`, Android derlemesinden önce)
  üretilir: **3 gölgelendirici, 30 varyant**.
- Isınma `WarmUpProgressively(2)`: kare başına 2 varyant, her adımdan sonra kare verilir; toplam **en çok 1 sn**
  (bir sonraki adım bütçeyi aşacaksa durur).
- İlk karede tam ekran "Loading…" ekranı (arayüzün en üstünde), ısınma bitince kalkar; örnek cümle paketleri ondan
  sonra eşzamansız yüklenir. `GC.Collect()` de kaldırıldı.

**EditMode testleri (`TeacherStartupTests`).**
- Projede `Shader.WarmupAllShaders(` çağrısı yok (yorumlar ve dizeler hariç).
- Demo sahnesinde ısınma koleksiyonu bağlı, 0 < varyant ≤ 600, bütçe ≤ 1 sn.
- Awake/Start ve kareler (Update + Prewarm eşyordamı) elle ilerletilir: Start **11 ms**, ilk 3 kare en uzun
  **0,4 ms**, bütün ısınma kareleri en uzun **1,3 ms**; 30/30 varyant 15 adımda; ilk karede Loading açık, sonunda
  kapalı. (Düzenleyici bir varyantı ilk kullanımda derler — yüzlerce ms; cihazda varyantlar APK'da derlenmiş gelir.
  Bu yüzden ölçülen çalıştırmada derleme önbelleği önceden doldurulur ve demo ısınmamış bir kopyayla başlar.)

**Cihazda açılış — neyle doğrulandı.** Bkz. §3.

## 2. point_board: el tahtanın önünde

**Neden.** Faz 7a'da tahta öğretmene doğru genişledi (iç kenar 0,42 → 0,22 m). point_board'un dirsek/ön kolu ve
eli artık tahtanın kapsamına giriyordu ve düzlemin arkasında kalıyordu (Blender ölçümü: erkekte 8,4 cm, kadında
4,9 cm arkada).

**Düzeltme (`Tools/blender/anim/clips_spec.py`).** IK hedefi (avuç merkezi) tahta yüzeyinin **18 cm önünde**
(`BOARD_CLEAR`), dirsek aşağı ve öne, avuç tahtaya dönük (başparmak tahtaya uzanmaz). Klip yeniden pişirildi
(3,00 sn, kol-gövde içe geçme ≤ 5 mm: en çok 4,1 mm kadında) ve kadraj sınırları yeniden üretildi.

**Ölçüm (Unity, EditMode `TeacherBoardClearanceTests`, iki öğretmen, bütün klipler 30 fps, 4 ekran oranı).**

| | el/parmak kemiği (uç dahil) | el ağı | ön kol | bilek (gösterme duruşu) |
|---|---|---|---|---|
| Erkek point_board | 8,7 cm | 8,4 cm | 9,7 cm | 18,0 cm |
| Kadın point_board | 10,3 cm | 10,0 cm | 11,3 cm | 19,1 cm |
| Diğer klipler (en az) | 26,9 cm | 24,7 cm | 5,4 cm | — |

Ölçüt: tahtanın kapsamındaki bütün el/parmak kemikleri ve el ağı düzlemin ≥ 5 cm önünde, ön kol önünde; dört
oranda kamera elin önünde. En yakın nokta erkekte başparmak ucu (avuç tahtaya dönük olduğu için başparmak tahtaya
doğru); avuç merkezi 18 cm, bilek 16,5–19 cm önde. Avuç yönü testi: point_board'da sağ avuç tahtaya en çok 76°
dönük (`TeacherPalmTests`).

**Önizlemeler (bu klasör, CI'daki Unity çıktısı).**
- `ozet_male.jpg`, `ozet_female.jpg`: gösterme duruşu (0,96 sn) ve tahtaya en yakın kare (2,43 sn), önden ve
  yandan; kırmızı çubuk tahta yüzeyinden en yakın el noktasına, mesafe başlıkta.
- `yakin_<male|female>_<hold|closest>_<onden|yandan>.jpg`: aynı görüntüler tek tek (720×720). Yandan görünüş
  ortografik, tahta düzlemine paralel (tahta kahverengi dikey şerit olarak görünür).

## 3. Android emülatöründe açılış duman testi (CI)

Yeni CI işi **"Android açılış duman testi"** (`.github/workflows/unity-ci.yml`, betik `Tools/ci/android_smoke.sh`):
Android işi asıl APK'nın (ARM64) yanında **aynı proje, sahne ve oyuncu ayarlarıyla** (otomatik grafik API'si,
kare zamanlaması açık) yalnız duman testi için bir **x86_64 APK** da derler (dağıtılmaz). Bu APK x86_64
**Android 14** emülatöründe (google_apis, SwiftShader yazılım grafiği) çevirisiz açılır. Ölçüt:
`STARTUP_READY` (sahne yüklendi, Start bitti, ısınma bitti, Loading kalktı) → `STARTUP_FRAMES` (hazır olduktan sonra
kare döngüsü sürüyor) → süreç ölmedi; ekran görüntüsü alınabildiyse koyu gri açılış renginde düz değil.

Bu kuruluma deneylerle varıldı:

| Deney (CI) | Sonuç | Çıkarım |
|---|---|---|
| ARM64 APK, x86_64 Android 11 emülatörü (ARM çevirisi) — bu dal, **Faz 6a**, Faz 7a | üçü de ~3 sn'de `SIGILL` (Unity `Loading.AsyncRead` iş parçacığı, boş yığın) | Faz 6a telefonda sorunsuz: emülatörün ARM çevirisi Unity 6'yı çalıştıramıyor; bu yolla doğrulama olmaz |
| x86_64 APK, Android 11, asıl ayarlar (Vulkan) | süreç açık, ekran düz koyu gri, Unity pencereden sonra hiçbir şey yazmıyor — **telefondaki belirti** | yığın dökümü: `UnityMain` `vkQueueWaitIdle` içinde, emülatörün Vulkan katmanında (`goldfish_vk` → `QemuPipeStream::read`); emülatör açılışta "Vulkan için güncelleyin" uyarısı veriyor |
| aynı, yalnız GLES3 / kare zamanlaması kapalı / ikisi | GLES3'lü ikisi `STARTUP_READY`; Vulkan'lı ikisi takılı | takılma kare zamanlamasından (Swappy) değil, Android 11 emülatörünün Vulkan'ından |
| dört varyant, **Android 14** emülatörü | **dördü de** `STARTUP_READY` (19–27 sn, yazılım grafiği) | Android 14 imajında asıl ayarlar açılıyor → duman testi bu imajda (Unity'nin otomatik API seçimi orada GLES3; Vulkan yolu bu imajda sınanmıyor) |

Telefondaki koyu gri ekranın nedeni için en güçlü aday Faz 7'de eklenen `Shader.WarmupAllShaders()`'tır (Faz 6a ile
Faz 7a arasında ilk kareden önceki/ilk karelerdeki tek iş; diğer açılış ayarları — grafik API'leri, kare
zamanlaması, yön, açılış ekranı — Faz 6a'da da aynıydı ve kaldırılmadı). Emülatörün Android 11 Vulkan takılması
telefondaki belirtiyle aynı görünse de emülatöre özgü (Android 14'te aynı ayarlar açılıyor) ve kesin neden olarak
gösterilemez. Telefonda kalan belirsizliği kapatmak için uygulama artık logcat'e iki satır yazar:
`STARTUP_READY … kare N, açılıştan T sn, grafik Vulkan|OpenGLES3` ve 3 sn sonra `STARTUP_FRAMES … K kare / 3 sn`.
Telefonda açılmazsa `adb logcat -s Unity` çıktısında bu satırların olup olmadığı nerede takıldığını gösterir.

**Doğrulama sonucu** (asıl ayarlı x86_64 APK, Android 14 emülatörü; CI çalıştırması 49816210547, aynı APK'yı
derleyen çalıştırma 49809737160):

```
[current] ABI: x86_64,arm64-v8a  Android: 14
[current] başlatma denemesi: 1
STARTUP_READY [TeacherPhoneDemo] ısınma 2151 ms, 1 adım, 2/30 varyant; kare 4, açılıştan 32.5 sn, grafik OpenGLES3
STARTUP_FRAMES [TeacherPhoneDemo] hazır olduktan sonra 1 kare / 19.1 sn (19096 ms/kare), grafik OpenGLES3, Android Emulator OpenGL ES Translator (Google SwiftShader)
[current] STARTUP_READY: 1 (açılıştan 36 sn), STARTUP_FRAMES: 1, süreç öldü: 0
DUMAN TESTİ GEÇTİ
```

Sınırlar (açıkça):
- Emülatörde grafik yazılımla (SwiftShader) çiziliyor: tam sahnenin bir karesi ~19 sn; açılış süresi ve FPS telefon
  için anlam taşımaz. Isınma bütçesi burada tek adımda doldu (2/30 varyant), kural doğru çalıştı (en çok 1 sn + bir
  adım); telefonda adım milisaniyeler sürer.
- Android 14 emülatöründe Unity GLES3'ü seçti; telefonun büyük olasılıkla kullandığı **Vulkan yolu emülatörde
  sınanamadı** (Android 11'de emülatörün kendi Vulkan katmanı takılıyor).
- Emülatörün ekran yakalaması (adb screencap ve emülatör konsolu) bu imajda tamamen siyah döndü; ekran ölçütü
  yerine günlük işaretleri kullanıldı (betik bunu uyarı olarak yazar).
- Telefonda (Samsung) **doğrulanmadı**: CI'da gerçek cihaz yok. Telefonda `adb logcat -s Unity` ile
  `STARTUP_READY` / `STARTUP_FRAMES` satırları görülmeli.
