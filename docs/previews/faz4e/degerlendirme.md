# Faz 4e: PR #8 incelemesi sonrası düzeltmeler

Kaynak: CI'daki Unity (URP, TeacherDemo sahnesi, telefon penceresi 1:1,85) görüntüleri ve 30 sn video
(`TeacherFaz4Previews`). Görüntüler bu dalın CI çalışmasından (`run 48578953623`; son çalışma `48587896204`, EditMode 188/188) alındı;
APK sonuçları `48587896204` çalışmasının Android işinden.

| Dosya | İçerik |
|---|---|
| `gestures_TeacherMale.jpg`, `gestures_TeacherFemale.jpg` | 11 jestin her birinden 3 kare (%25, %50, %75) |
| `rest_TeacherMale.jpg`, `rest_TeacherFemale.jpg` | Dinlenme pozu önden ve yarım profilden (telefon kadrajı) |
| `unity/Teacher*_face_front.jpg`, `unity/Teacher*_face_threequarter.jpg` | Yüz yakın planı önden ve 35° yarım profilden (editör, sıkıştırmasız dokular) |
| `unity/Teacher*_face_*_astc.jpg` | Aynı kare, aynı poz; dokular Android'deki ASTC biçiminde sıkıştırılıp açılmış |
| `astc_once_sonra.jpg` | Yukarıdaki iki yakın planın yan yana karşılaştırması (önce / sonra, iki öğretmen) |
| `kadin_sac_cizgisi_once_sonra.jpg` | Kadın alın saç çizgisi, Blender yakın planı: Faz 4d / Faz 4e |
| `unity/telefon_demo.jpg` | Telefon demosunun ekranı |
| `faz4_video.mp4` | 30 sn, iki öğretmen yan yana: örnek cümle (vizemler) ve araya bütün jestler. **Sessiz** (depoda ses yok) |

## 1. talk_2'deki "tepsi" eli ve otomatik tarama

- **Neden.** Faz 4d'de talk_2'nin mocap bölümünde bir el konuşurken öbür el dinlenmedeki birleşik ellerin alt
  eli gibi duruyordu: avuç yukarı, ama tek başına ve karın önünde. Birleşik ellerde bu el üstteki eli taşıdığı
  için doğal görünür; yalnız kalınca "tepsi" gibi okunur.
- **talk_2.** Klip artık baştan sona dinlenme pozundaki gibi üst üste birleşik ellerle oynuyor (`hands=CLASP`).
  Baş, gövde ve yüz hareketi mocap'ten geliyor. Önizlemede üç kare de birleşik.
- **Genel koruma.** Bütün kliplere avuç koruması eklendi (`build_clips.palm_guard`): karın hizasında, öbür elden
  ayrı (avuç merkezleri arası > 10 cm) ve avucu yataydan 52°'den fazla yukarı bakan el, ön kol kendi ekseni
  çevresinde içe çevrilerek düzeltilir. Dönüşün yarısı ön kolda, yarısı elde; bilek yerinde kalır ve düzeltme
  zamanda yumuşatılır.
  - Birleşik eller muaf, dinlenme pozu birebir aynı kaldı (listen, nod, idle).
  - Düzeltilen klipler: talk_1, talk_3, think, point_board, explain, praise, greet, encourage (en çok 17–28°).
- **Test.** `TeacherPalmTests.Clip_NoLonePalmUpHandAtBelly` 12 klibi iki öğretmende 30 kare/sn tarıyor. Bir el
  için uyarı koşulları:
  - avuç normali yataydan 60°'den fazla yukarı bakıyor;
  - avuç merkezi karın hizasında (kalça − 5 cm ile UpperChest arası);
  - öbür elden ayrı (avuç merkezleri arası > 10 cm);
  - hareketsiz (< 0,15 m/sn).

  Bu durum 0,3 sn'den uzun sürerse test kalıyor. İşaret denetimi `PalmNormalSignMatchesKnownPoses`:
  point_board sunum eli +59°, dinlenmede üstteki el −45°.
  - Faz 4d klipleri bu testten **kalıyor**: talk_2 sol el (erkek 0,53 sn, kadın 1,53 sn), talk_3 sol el
    (0,60 / 0,90 sn), explain sağ el (0,50 / 0,70 sn).
  - Faz 4e kliplerinde 12 klipte iki öğretmende de tepsi süresi 0,00 sn. Unity ve Blender ölçümü aynı
    (ör. dinlenmede alttaki sol el erkek 65°, kadın 69°; birleşik olduğu için muaf).
- **Avuç normali.** El köşe bulutunun en ince ekseni bağlama pozunda bir kez ölçüldü
  (`Tools/blender/anim/palm_normals.py`). Değer elin eklem çerçevesinde (bilek → orta parmak, serçe → işaret)
  sabit bir yön olarak hem Blender korumasında hem Unity testinde aynen kullanılıyor (`clips_spec.PALM_NF`).
  - Unity'de yeniden ölçülmüyor: bulutun en küçük iki ekseni neredeyse eşit (tekil değerler 0,104 / 0,096),
    dikiş köşelerindeki küçük fark ekseni 20°'ye kadar çevirebiliyor.
  - Bu sabit tanım Faz 4d'de görülen üç tepsiyi de buluyor.
- **10 cm sınırı.** Birleşik ellerde avuç merkezleri 5–8 cm arasında gidip geliyor. 8 cm sınırı dinlenme pozunu
  yanlışlıkla uyarıyordu, bu yüzden 10 cm.

## 2. Kadın alın saç çizgisi

- Başörtüsü altındaki ön saç kabuğunun (`textures.haircap_part`) alfası artık saç çizgisinden geriye uzaklığın
  düzgün bir fonksiyonu: 12 mm geçiş (smoothstep), üstünde ~3 cm periyotlu ±0,8 mm hafif dalga, piksel gürültüsü
  yok (`teacher_spec.HAIRLINE_SOFT["female"]`). Erkekte Faz 4d'de yapılanla aynı yaklaşım.
- Testere dişinin iki kaynağı vardı, ikisi de kaldırıldı:
  - ikili alfa kenarı (0,5–3 mm tel gürültüsü);
  - çizginin altına inen alfa kesimli kısa teller.

  Teller artık yalnız opak bölgede renk dokusu olarak duruyor. Geçiş bandında tel kontrastı bulanık renge
  karışıyor, yarı saydam bantta çizgiler "yırtık" okunmuyor.
- `kadin_sac_cizgisi_once_sonra.jpg`: üstte alfa kesimli öykünme (eski kenar tırtıklı, yeni düz), altta Unity
  karışımı gibi yumuşak geçiş.
- Ağ, üçgen sayısı ve malzemeler değişmedi; yalnız LOD0/LOD1 Cards dokuları yeniden üretildi.

## 3. APK boyutu

| | Faz 4d | Faz 4e |
|---|---|---|
| APK | 113,8 MB (113.802.859 bayt) | **58,1 MB** (58.142.521 bayt), %49 küçük |
| Dokular (paket içi) | 526 MB sıkıştırmasız RGB24/RGBA32, %97 | ASTC; `data.unity3d` 37,4 MB |

- **Android doku biçimleri** (`TeacherModelPostprocessor.AndroidTexturePlan`, platform geçersiz kılma, kalite
  "Best"):
  - Yüz ve göz renk dokuları (Skin, Misc; LOD1'de SkinMisc): ASTC 4x4, 8 bit/piksel.
  - Öbür renk dokuları ve normal haritaları: ASTC 6x6.
  - MetallicSmoothness: ASTC 8x8, yarı çözünürlük. Yalnız düşük frekanslı pürüzsüzlük taşıyor.
  - Göz/diş (Misc), saç kartı ve giysi normalleri: yarı çözünürlük. Göz/kartta ayrıntı renk dokusunda; giysi
    telefon penceresinde ~1000 px yükseklikte, 1024'lük normal ekrandaki ayrıntıyı karşılıyor. Yalnız ASTC ile
    APK 62,0 MB'tı; bu adım 60 MB'ın altına indirdi. Yüz (Skin) normali tam çözünürlükte.
  - Editör ve Standalone sıkıştırmasız kaldı. `AndroidTexturesAreAstcCompressed` testi bütün karakter
    dokularının ASTC olduğunu, yüz/göz dokularının 4x4 olduğunu denetliyor.
- **Görüntüyü etkilemeyen kazançlar:**
  - IL2CPP boyut odaklı kod üretimi, yönetilen kod ayıklama orta düzey (çalışma zamanı kodunda yansıma yok);
  - LZ4HC sıkıştırma;
  - kullanılmayan köşe kanallarının atılması;
  - Unity açılış logosu yok (2,7 MB doku).

  Burst hata ayıklama klasörü APK'da yoktu (Burst yalnız URP bağımlılığı, `lib_burst_generated.so` 0,1 MB).
  Kullanılmayan varlık da çıkmadı: paketlenen her şey sahnede kullanılıyor. En büyük 40 varlık CI günlüğünde
  `[AndroidBuild]` satırlarında.
- **CI bütçesi.** "APK boyutu" adımı APK'nın en büyük 25 girdisini yazıyor; APK 60 MB'ı (60.000.000 bayt; eski
  "114 MB" ile aynı birim) aşarsa iş kalıyor.
- **Görsel kalite** (`astc_once_sonra.jpg`). Önce/sonra aynı karede ve aynı pozda çizildi (`AstcPreview`).
  - Önizleme Android içe aktarıcısının işlemlerini aynen uyguluyor:
    - saydam piksellere komşu renk;
    - kartlarda mip başına eşik kapsamasının korunması;
    - bütün mip seviyelerinin ayrı ayrı ASTC'ye sıkıştırılıp açılması.
  - Doku başına PSNR:
    - yüz renk dokuları 54,9–55,6 dB;
    - göz/diş 54,0–54,1 dB;
    - saç/kaş/kirpik kartları 42–45 dB;
    - giysi normalleri 37–43 dB (yarı çözünürlükteki kaynağa göre; en düşük, dimi dokusu).
  - Yakın plan görüntülerinin tamamında önce/sonra PSNR'si: erkek 45,2 / 46,4 dB, kadın 38,4 / 39,4 dB
    (önden / yarım profil).
  - Görülen tek fark: kadında kirpik çizgisi çok az yumuşak.

## Kılavuz sınırları (değişmedi)

- 15 vizem + 13 mimik, adlar aynı.
- Üçgen: erkek LOD0 24.799 / LOD1 8.738, kadın LOD0 24.927 / LOD1 9.978.
- Malzeme 4 / 3; kemik 65 (≤ 70), köşe başına ≤ 4 ağırlık, tek iskelet.
- Kol-gövde içe geçme: 12 klipte iki öğretmende de > 5 mm köşe-kare 0.
