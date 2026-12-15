# Faz 7 — değerlendirme

Kapsam: İngilizce arayüz (tek string tablosu), gerçek 3D tahta + tam genişlik otomatik kadraj, point_board'un
tahtadaki noktayı göstermesi, omuz kırışı, genel denetim. **Kadının yüzü, vücudu, elbisesi ve başörtüsü
değişmedi** (ağ konumları Faz 6a ile birebir aynı: yalnız omuz çevresindeki deri ağırlıkları değişti, köşe
konum farkı 0,000000 m).

## Özet ve CI

- EditMode: **204/204 geçti** (çalıştırma 49594123061). Android APK: **58.038.902 bayt** (sınır 60.000.000; Faz 6a: 57.806.673).
- Önizlemeler (bu klasör, CI'daki Unity çıktısından):
  - `telefon_<kadın|erkek>_<poz>.jpg`: 1080×2400 telefon ekranı simülasyonu (arayüz + 3D görünüm), dinlenme,
    point_board (tahtaya bakarken ve öğrenciye dönünce), explain, think, greet. `ozet_female.jpg`,
    `ozet_male.jpg`: hepsi yan yana; `ozet_*_lod1.jpg`: LOD1.
  - `omuz_once_sonra_blender_*.jpg`: omuz kırışı önce/sonra (Blender, aynı kareler); `unity_omuz_sonra.jpg`:
    Unity'de kol kalkık omuz yakın planları (point_board, explain, think; sağ | sol).
  - `video_female.mp4`, `video_male.mp4`: 30 sn telefon ekranı videosu (540×1200, 20 fps): greet, talk,
    point_board, listen, nod, think, explain, praise, encourage.
- Kadraj testi: dört ekran oranında, iki öğretmenin 12 klibinin bütün karelerinde el, dirsek, omuz ve baş
  görünümün içinde, FPS kutusunun ve düğmelerin dışında. Gövde kesiği masanın 0,5–9,2 cm altında (en dar:
  kadın, 3:4 tablet).

## 1. Arayüz İngilizce — `UiStrings`

- Bütün metinler `Assets/Scripts/Demo/UiStrings.cs` içindeki tek tabloda: Male teacher, Female teacher, LOD0,
  LOD1 (light), Target 60/30 FPS, Sample sentence (TK + RU), Board, FPS kutusunda `longest frame` ve `target`,
  alt satırda `Gesture: <klip>`, yükleniyor/oynatılıyor/bitti iletileri.
- `UiStrings.Language` ("en" varsayılan). Türkmence (`tk`) ve Rusça (`ru`) için aynı anahtarlarla tablo eklemek
  yeterli (`SetTable` ile çalışırken de); eksik anahtar İngilizceye düşer. EditMode testi: İngilizce tablo
  eksiksiz, içinde Türkçe/Türkmence harf yok, geri düşme çalışıyor.

## 2. Kadraj ve tahta

- **Tahta artık arayüz paneli değil:** sahnede öğretmenin sağında, 6 cm arkasında duran gerçek tahta
  (`TeacherBoard`, `TeacherClassroomSetup`): 1,33 × 0,90 m yeşil yüzey (aynı renk), kahverengi çerçeve,
  tebeşirlik, iki ayak; zemin ve açık renk arka duvar; **öğretmen masası**.
- **Bulgu ve düzeltme (öğretmen masası):** modeller yalnız üst gövde (kadında elbise 0,83 m'de, erkekte ceket
  0,81 m'de biter). Tam genişlik görünüm zemine kadar indiği için ilk CI görüntülerinde öğretmen belden aşağısı
  olmadan havada duruyordu.
  - Öğretmenin 0,5 m önüne masa kondu (üst 0,93 m).
  - Kamera yatay ve oturan öğrencinin göz hizasında (telefonda ~0,9–1,0 m).
  - Kesik dört ekran oranının hepsinde masanın arkasında kalıyor; EditMode testi bunu da denetliyor.
  - Masanın arka kenarı, Blender'da 12 klibin bütün karelerinde ölçülerek seçildi: el masaya girmiyor (z > 0,5'te
    en alçak el noktası 0,96 m).
  - Bazı geçişlerde (talk_1, praise) eller bir an masanın arkasına iniyor; bu doğal bir görünüm.
  - Bedeli: telefonda kadrajı genişlik belirliyor (öğretmen + tahtadaki nokta), bu yüzden dikeyde boşluk
    kalıyor ve ekranın alt kısmını masanın önü dolduruyor; öğretmen görünümün üst yarısında.
- Kamera önden baktığı için tahta ekranda **solda**. Tahtanın üstünde dünya uzayında küçük "Board" yazısı.
  FPS bilgisi görünümün sol üst köşesinde ayrı küçük tuvalde.
- **Öğretmen görünümü tam genişlik:** düğmeler altta (4'lü jest satırları, ~620 tuval birimi), görünüm düğmelerin
  üstünden güvenli alanın üstüne kadar ekranın tamamı. Düğmeler öğretmeni hiçbir oranda kapatmaz.
- **Otomatik kadraj:** `Tools/blender/anim/framing_bounds.py` 12 klibin TÜM karelerinde omuz, dirsek, bilek,
  parmak uçları, baş kemiği ve baş tepesinin (başörtüsü dahil) birleşik sınırını iki öğretmen için ölçer
  (`TeacherFramingBounds.cs`). `TeacherFraming.SolveBounds` bu kutuya tahtada gösterilen noktayı katar, her
  eksende %8 pay ekler; kamera yatay bakar (eğim 0°, masanın kesiği örtmesi için), 8 köşeyi görüş piramidine sokan en yakın uzaklığa kapalı
  biçimde çekilir, yatayda ortalanır, başın üstü pencerenin üstüne dayanır.
  - Gösterilen nokta kadraja dahil edildi: yalnız kol sınırıyla nokta görüntünün 14 cm dışında kalıyordu ve
    öğretmen "ekranın dışını" gösteriyormuş gibi görünürdü.
- **point_board yeniden yapıldı** (91 kare, 3,0 sn; kılavuz 2–3 sn):
  - Sağ el IK hedefi tahtadaki gerçek nokta (dünya uzayı): el tahtaya uzanır, avuç tahtaya açık, parmaklar
    noktaya dönük.
  - Gövde 14° tahtaya döner, baş 52° tahtaya döner (kare 9–43), sonra öğrenciye döner; el bir süre daha
    tahtada kalır, sonra iner.
  - Unity'de `GazeController` gözleri tahtadaki noktaya çevirir (yalnız klibin %8–%52'si). Sonra baş ve gözler
    öğrenciye döner; bu sırada büyük bakış değişiminde göz kırpılır.
- **EditMode testi (`TeacherFramingTests`):** 9:16 (1080×1920), 9:19,5 (1080×2340), 9:20 (1080×2400) ve 3:4
  (1536×2048) ekranlarda, iki öğretmenin 12 klibinin bütün karelerinde (30 kare/sn) şu noktalar görünümün içinde
  ve FPS kutusunun/düğmelerin dışında: iki el (bilek + 4 parmak ucu), dirsekler, omuzlar, baş ve baş tepesi.

## 3. Omuz kırışı

- **Neden:** kol kalkınca (point_board, explain, think) omuz başındaki köşeler Spine2 / Shoulder / ArmTwist / Arm
  arasında keskin bir ağırlık sınırında kalıyordu. Elbise ağı kolla birlikte dönerken komşu köşeler gövdede kalıyor
  ve omzun üstünde koyu bir çukur, köşeli bir gölge oluşuyordu.
- **Düzeltme (`Tools/blender/shoulder_weights.py`):**
  - Bu dört grubun ağırlıkları Arm kemiği başı çevresinde uzayda Gauss ile yumuşatıldı (σ 4,5 cm, etki 8 cm'de tam,
    17 cm'de sıfır).
  - Diğer gruplar (boyun, göğüs, el) ve gövde şekli değişmedi. Köşe başına 4 etki sınırı korundu.
  - İki öğretmen ve iki LOD'a uygulandı.
- **Etki:** kadında LOD0'da elbisenin 391, gövdenin 20 köşesi; erkekte ceketin 745 köşesi.
- **Karşılaştırma:** `omuz_once_sonra_blender_female.jpg` ve `omuz_once_sonra_blender_male.jpg` (Blender, aynı
  kareler). Unity'de kol kalkık omuz yakın planları: `unity_omuz_*.jpg`.

## 4. Genel denetim

### 4.1 Klip geçişlerinde pop / kayma — **bulundu, düzeltildi**

- Ölçüm: Blender'da her klibin karelerinde el kemiği konumunun ikinci farkı (mm/kare², 30 fps) ve kol
  kemiklerinin kare başına dönüşü; Unity'de 30 sn videonun simülasyonunda aynı ölçü (`[Denetim]` satırları).
- Bulgu 1 — **uç sıçraması:** `push_out` / `fit_frame` kolu IK ile ilk ve son kare dışındaki karelerde çözüyor;
  çözüm ön kolun burulma dalını değiştirebildiği için 0→1. karede büyük sıçrama kalıyordu: think 86°, explain
  son kare 91°, talk_1 72°, encourage 72°, greet 54°, praise 53° (el 12 cm'ye kadar tek karede). Unity'deki
  0,3 sn geçiş çoğunu örtüyordu ama ilk jestte (geçişsiz başlangıç) ve hızlı art arda jestlerde görünür.
- Bulgu 2 — **klip ortasında burulma:** talk_3 kare 71 (50°/kare), talk_1 kare 87 (42°), listen kare 40 (38°),
  think kare 13 (37°): tek kareli ön kol burulması (IK dal değişimi).
- Düzeltme (`Tools/blender/anim/edge_repair.py`, `build_clips.py` de çağırır):
  - despike: 24°/karenin üstündeki kol dönüşleri yalnız o bölgede zamanda yumuşatılır.
  - Uçlarda idle'dan kliğe 10 karelik (think 7) smootherstep karışım; yalnız kol, el ve parmaklar.
  - Sonuç: uç sıçraması en çok 16°, en hızlı kol dönüşü 86 → 22,5 °/kare; el ivmesi en çok 122 → 36 mm/kare²
    (point_board, tahtaya uzanırken; doğal).
  - İçe geçme iki öğretmende ≤ 4,1 mm (kılavuz ≤ 5 mm; think için uç karışımı bu yüzden 7 kare); Unity'deki
    12 klip içe geçme testi de geçiyor.
  - Unity'deki 30 sn videoda en büyük el ivmesi 72 → 65 mm/kare² (20 fps); kalan en büyük değer praise'in
    sonundaki geçişin başında (el hâlâ hareket ederken idle'a dönüş), göze batmıyor.
- Kayma: kökte yatay kayma yok (klipler yerinde). Kadında sol ayak kemiği videoda 38 mm kayıyor, ama modeller
  üst gövde ve bu bölge masanın arkasında: görünmez.

### 4.2 Dudak senkronu zamanlaması

- Çevrim dışı ölçüm: ses zarfı ile vizem açıklığı arasında çapraz ilinti. salam_tk en iyi kayma −25 ms
  (r 0,76), privet_ru −30 ms (r 0,61). 30 ms'lik pencere etkisi düşülünce vizem verisi sese göre 10–15 ms geç,
  yani pratikte hizalı.
- Çalışma anında asıl gecikme ses çıkış arabelleği. `VisemeDriver` artık bunu ölçüp telafi ediyor:
  `AudioSettings.GetDSPBufferSize` × arabellek sayısı / örnekleme hızı (0–150 ms'e kırpılır). DSP arabelleği 512
  örneğe indirildi: 512 × 4 / 48 kHz ≈ 43 ms. FPS kutusunda "audio latency" olarak görünür.
- Telefonda doğrulanmalı: bazı Android cihazların donanım gecikmesi (Bluetooth kulaklıkta 150 ms+) Unity'nin
  bildirdiği arabellek değerine dahil değil.

### 4.3 Göz kırpma ve bakış

- Kırpma aralığı 2–6 sn (dakikada ~15), kapanma 0,06 sn / kapalı 0,03 sn / açılma 0,12 sn; iki göz aynı ağırlıkla
  (test var). İnsan ortalamasıyla uyumlu, doğal.
- Yeni: büyük bakış değişiminde (öğrenci ↔ tahta) göz kırpılır (en az 1,2 sn arayla). İnsanlar bakış
  sıçramasında çoğunlukla kırpar.
- Bakış: point_board'da gözler tahtadaki gerçek noktaya bakar (klibin %8–%52'si); o sırada baş klibe aittir.
  Sonra baş ve gözler öğrenciye döner. Diğer jestlerde bakış öğrencide (kamera); think'te yukarı-yana.

### 4.4 LOD1 görünümü

- Kadın LOD1 9.977, erkek 8.738 üçgen (sınır 10.000); 3 malzeme. Telefon görüntülerinde
  (`ozet_*_lod1.jpg`) siluet, yüz, elbise ve başörtüsü LOD0 ile aynı; fark ancak yakın planda parmaklarda ve
  başörtüsü kenarında seçiliyor. Omuz ağırlık düzeltmesi LOD1'e de uygulandı.

### 4.5 En uzun kare 33 ms — kaynak ve önlemler

- 33 ms = 60 FPS'te tam olarak iki vsync aralığı: bir kare kaçmış. Telefon ölçümü yalnız en uzun kareyi
  verdiği için kesin kaynak profiler ile görülmeli; olası nedenler ve önlemler:
  - **Arayüz yeniden kurulumu:** FPS metni her 0,5 sn değişiyordu ve 20 düğmeli tuvalle aynı tuvaldeydi; "best
    fit" metinlerle bütün tuval yeniden kuruluyordu. FPS kutusu artık ayrı iç içe tuvalde, best fit kapalı.
  - **İlk ses yüklemesi ve çözme:** örnek cümle paketleri (JSON + ses) açılışta önceden yükleniyor
    (`TeacherPacketPlayer.Preload`).
  - **Shader derleme:** açılışta `Shader.WarmupAllShaders` (Vulkan'da etkisi sınırlı olabilir; ilk karelerde
    görülen takılma ölçümden çıkarıldı).
  - **GC:** ısınma sonunda bir kez `GC.Collect`; ısınma kareleri ölçüme girmiyor.
  - **Kare zamanlaması:** Android "optimized frame pacing" (Swappy) açıldı.
- Telefonda yeniden ölçülmeli. Hedef: en uzun kare ≤ 20 ms (ısınmadan sonra).

### 4.6 Düşük uç telefon için 30 FPS modu

- Açılışta: bellek ≤ 3 GB ya da çekirdek ≤ 4 ise hedef 30 FPS.
- Çalışırken: hedef 60 iken 6 sn ortalaması 50 FPS'in altına düşerse 30'a iner (kullanıcı kendisi
  seçmediyse). Durum satırında "Slow device: target set to 30 FPS".
- "Target 60/30 FPS" düğmesi elle geçişi korur. Testler: `FrameRate_LowEndAndAdaptiveDrop`.

### 4.7 Arayüz düzeni

- Düğmeler altta, tam genişlikte; görünüm düğmelerin üstünde. Düğmeler öğretmeni kapatmaz; FPS kutusu sol üst
  köşede, test her karede el/baş noktalarının bu kutunun altında kalmadığını da denetliyor.
- Güvenli alan (çentik) hesaba katılıyor. 9:16'dan 3:4 tablete kadar aynı düzen.

### 4.8 Uygulama ikonu ve adı

- Ad: "Umman Mekdep" (ürün ve şirket adı). İkon: `Assets/Art/Icon/UmmanMekdepIcon.png` (1024², yeşil tahta,
  kahverengi çerçeve, tebeşirle "UM"); `Tools/icon/make_icon.py` ile üretilir, `ProjectSetup` bütün Android
  yoğunluklarına uygular.

### 4.9 Kalan notlar

- Erkekte ceket kolunun omuz dikişi kol kalkınca hâlâ ince bir kırık çizgi gibi görünüyor (doku dikişi;
  ağırlık düzeltmesi azalttı ama tamamen gidermedi).
- Kadın think pozunda kol göğsün önündeyken koltuk altında koyu bir gölge var: kolun kendi gölgesi, kırış değil.
