# Faz 6: kadın, seçilen "Kadın 3" görünümüne geri döndü

Referans: `docs/previews/C/basortusu/s3/TeacherFemale_views.jpg` (commit a3649bc, "C orta Kadın 3", 50 mm). Aynı
derlemenin son hali `docs/previews/final` (commit 5f1202c, Kadın 3 + Ş2). Başörtüsü Ş2 olarak kaldı (Ş3 değil).

Korunanlar:
- iskelet ve Humanoid avatar,
- Rocketbox klipleri,
- dinlenme pozu (eller önde) ve yana sarkan boşta el,
- GazeController, FaceMoodController, ArmHelperBones, TeacherNames,
- tüm testler.

Erkek değişmedi: `Art/Characters/TeacherMale` ve `Assets/Characters/TeacherMale` dosyalarına dokunulmadı. Kod
değişiklikleri yalnız kadın için geçerli: `REST_ARM_HELPER`, `FEMALE_LOOK` ve `TeacherLook` ad denetimi.

| Dosya | İçerik |
|---|---|
| `referans_kiyas.jpg` | Blender, 4 açı (önden / yarım profil / yandan / arkadan), 50 mm, aynı ışık ve gri fon, A-poz. Üst: referans (Ş3). Orta: aynı derleme Ş2 ile. Alt: Faz 6 |
| `dinlenme_4aci.jpg` | Blender, Faz 6 modeli bağlama (doğal dinlenme) pozunda, aynı 4 açı |
| `omuz_once_sonra.jpg` | Blender, omuz yakın planı: kol yardımcısı yok / var (B2) |
| `kadin_yuz_unity.jpg` | Üst: Blender referansı (final). Alt: Unity yüz önden / 35°, göz kapağı ve kirpik yakın planı |
| `kadin_dinlenme_tam_boy.jpg` | Unity, dinlenme pozu önden / 30° / 45° / 90°, telefon kadrajı |
| `kadin_omuz_unity.jpg` | Unity, omuz ve üst gövde (kumaş dokusu), önden ve 35° |
| `gestures_TeacherFemale.jpg` | Unity, 11 jestin her birinden 3 kare (%25 / %50 / %75) |

## 1. Geri alınanlar (5f1202c değerleri)

- **Yüz.** `faces/female_3.json` 5f1202c'deki gibi; Faz 4'teki "yumuşatılmış yüz" değişiklikleri geri alındı:
  - kaş ve göz ayarları,
  - kas 0,22 → 0,45,
  - kilo.

  C3'teki nötr yüz pişirme (`NEUTRAL_BAKE`), dudak parlaklığı, diş tonu ve kaş iç ucu kaldırma kapalı.
- **Vücut.** Faz 4/5a/5b/5c vücut değişikliklerinin hepsi geri alındı:
  - göğüs (cupsize) 0,30 → 0,45,
  - Faz 5a kol/omuz/göğüs detay hedefleri kaldırıldı,
  - Faz 5b omuz şekillendirme (`shoulder.py`) kapalı,
  - boy 1,80 m (5c'nin 1,64 m'si main'e hiç girmedi).
- **Elbise.** Faz 4'teki bol kesim (`drape.loosen`) kapalı, kazak vücuda 5f1202c'deki gibi oturuyor. Kumaş
  dokusundaki Faz 4/5 değişiklikleri kapalı; dokulu kumaşın 5f1202c değerleri geri geldi (sheen 0,22, hav 0,25,
  pürüzsüzlük 0,30). Kapalı olan değişiklikler:
  - kıvrımlar,
  - dikiş,
  - ezilme.

  Tek anahtar: `teacher_spec.FEMALE_LOOK = "ref"`.
- **Göğüs şeridi ve kol manşetleri.** Desen ve yerleşim referanstaki gibi.
- **Göz kapağı gölgesi (Unity).** Kadında Faz 3 değerine (0,45) döndü; erkekte 0,25 kaldı.

Kalanlar:
- **Etek uzantısı** (`drape.extend_skirt`). Faz 4'ten beri model kalçanın 13 cm altından kesiliyor; dinlenmede önde
  birleşen eller kumaşın önünde durur. Referans kalçada kesildiği için, kıyas görselinde belin altındaki etek
  bölümü referansta yok.
- **Ş2 saç çizgisi yumuşak alfa** (Faz 4e).

## 2. Omuz: gövde şekli değil, kol yardımcısı

Model A-pozunda üretilip B2'de doğal dinlenme pozuna yeniden bağlanıyor. Kol ~33° iniyor. Omuz başı köşeleri
Shoulder/Spine2 ile Arm arasında doğrusal karıştığı için (LBS), omuz kubbe gibi kabarıyor, üst kol omuz ucundan
dışa taşıyordu. Bu Faz 4'teki şişkin omuz sorunuydu; 5b bunu elbise şeklini değiştirerek çözmüştü.

Faz 6'da çözüm `b2_rest_pose.py` içinde:
- C3'teki kol yardımcısı (`arm_helpers`) B2'de geçici olarak kuruluyor: `ArmTwist` kemiği, üst kol dönüşünün
  yarısını alıyor.
- Omuz başı ağırlıkları bu kemiğe devrediliyor. Eklemin üstündeki köşelerin %75'i köprücüğe dönüyor (PAD 0,75,
  C3 ile aynı).
- Kol indirilirken omuz başı iki kemik arasında kiriş yerine yarım açılı yayla iniyor.
- Değerlendirmeden sonra geçici kemikler ve ağırlıklar eski haline dönüyor. C3, Unity'deki yardımcıları
  (ArmHelperBones) aynı kuralla yeniden kuruyor.
- Gövde ağında köşe taşıyan bir şekillendirme yok.

Sonuç (`omuz_once_sonra.jpg`):
- omuz üstündeki kırık çizgi kayboldu,
- omuz ucu 5–10 mm içeride,
- üst kol değişmedi.

## 3. Ölçüler

| | Faz 6 | Sınır |
|---|---|---|
| LOD0 üçgen | 24.925 | ≤ 25.000 |
| LOD1 üçgen | 9.977 | ≤ 10.000 |
| Materyal | 4 / 3 | 4 / 3 |
| Kemik | 65 | ≤ 70 |
| Köşe başına etki | ≤ 4 | ≤ 4 |
| Vizem / mimik | 15 / 13 (adlar aynı) | 15 / 13 |

**İçe geçme, Blender** (`check_clips.py`, 12 klip, her 2 kare):
- kol→gövde 0 köşe,
- örtü→kol 0 köşe.

**İçe geçme, Unity** (`TeacherPenetrationTests`): 12 klipte en derin 0,0 mm; 5 mm'yi aşan köşe-kare yok.

**Humanoid iskelet.** `.meta`'daki iskelet açıklaması yeni modelle aynı: `meta_skeleton.py` ile yeniden hesaplandı,
konum farkı 0,00 mm, bu yüzden `.meta` değişmedi. `AvatarSkeletonMatchesModelBones` testi (5c'den) bunu her CI'da
denetliyor.

**Gözler, Unity** (`TeacherEyeTests`, 5c'den): kadında LOD0

| | Ölçü | Sınır |
|---|---|---|
| Üst kapak önde | 3,3–3,4 mm | ≥ 0,5 |
| İrisi örtme | %15,5–18,7 | %12–30 |
| Göz/yüz oranı, kadın/erkek | 0,988 | ±%10 |

Göz kapakları ve kirpikler doğru.

## 4. Unity görünümü

- **Yüz ve gözler.** Blender referansına yakın:
  - kapaklar irisin üstünü örtüyor,
  - kirpikler kapak kenarında,
  - kaşlar Unity'de biraz daha koyu çiziliyor.
- **Kumaş.** Doku (hav ve normal) görünüyor. İlk CI'da (49305760789) kumaşın pürüzsüzlüğü ~0,30'du; URP GGX'te
  kolda ve göğüste saten gibi parlıyordu. Blender'da aynı değer pürüzlülük 0,7 ve sheen ile yumuşak görünüyor.
  Unity'de yalnız kadın kumaşında doku alfası 0,5 ile çarpılıyor (`TeacherLook.ClothSmoothnessFemale`); doku
  değişmiyor. Son çalışmada (49308091143) saten parlaması yok, kumaş dokusu görünüyor
  (`kadin_omuz_unity.jpg`, `kadin_dinlenme_tam_boy.jpg`).
- **Ten.** Unity'de cilt biraz daha soluk. Deri shader'ı (`Teacher Skin`) ve değerleri main'deki gibi; yalnız kadın
  göz kapağı gölgesi Faz 3 değerine döndü.

## 5. CI

- Çalışma 49305760789 (commit 9222093): EditMode 198/198. Android, sonraki push ile iptal edildi.
- Çalışma 49308091143 (commit 8318115):
  - EditMode 198/198,
  - kadın 12 klipte içe geçme 0,0 mm,
  - Android: yeşil, APK 57,8 MB (57.807.173 bayt ≤ 60.000.000).
