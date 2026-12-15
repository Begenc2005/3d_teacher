# Faz 7 — değerlendirme

Kapsam: İngilizce arayüz (tek string tablosu), gerçek 3D tahta + tam genişlik otomatik kadraj, point_board'un
tahtadaki noktayı göstermesi, omuz kırışı, genel denetim. **Kadının yüzü, vücudu, elbisesi ve başörtüsü
değişmedi** (ağ konumları Faz 6a ile birebir aynı: yalnız omuz çevresindeki deri ağırlıkları değişti, köşe
konum farkı 0,000000 m).

<!-- CI_SONUCLARI -->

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
  - Bazı geçişlerde (talk_1, praise) eller bir an masanın arkasına iniyor; bu doğal bir görünüm. Kamera önden baktığı için tahta ekranda **solda**.
  Tahtanın üstünde dünya uzayında küçük "Board" yazısı. FPS bilgisi görünümün sol üst köşesinde ayrı küçük
  tuvalde.
- **Öğretmen görünümü tam genişlik:** düğmeler altta (4'lü jest satırları, ~620 tuval birimi), görünüm düğmelerin
  üstünden güvenli alanın üstüne kadar ekranın tamamı. Düğmeler öğretmeni hiçbir oranda kapatmaz.
- **Otomatik kadraj:** `Tools/blender/anim/framing_bounds.py` 12 klibin TÜM karelerinde omuz, dirsek, bilek,
  parmak uçları, baş kemiği ve baş tepesinin (başörtüsü dahil) birleşik sınırını iki öğretmen için ölçer
  (`TeacherFramingBounds.cs`). `TeacherFraming.SolveBounds` bu kutuya tahtada gösterilen noktayı katar, her
  eksende %8 pay ekler; kamera 4° yukarıdan bakar, 8 köşeyi görüş piramidine sokan en yakın uzaklığa kapalı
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

<!-- DENETIM -->
