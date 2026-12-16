# Faz 7a — değerlendirme (kompozisyon)

Kapsam yalnız kompozisyon: kamera, tahtanın görünen payı, öğretmen masası, arka duvar. **Kadın ve erkek modeli,
klipler (hareketler) ve arayüz metinleri değişmedi.**

## Özet ve CI

- EditMode: **207/207 geçti** (yeni: kompozisyon oranları, zemin görünmezliği, jest kadrajı geçişi). Android APK ve
  çalıştırma numarası PR açıklamasında.
- Önizlemeler (bu klasör, CI'daki Unity çıktısından):
  - `telefon_<female|male>_<poz>.jpg`: 1080×2400 telefon ekranı (arayüz + 3D görünüm): rest, point_board_board,
    explain, think, greet (+ point_board_student).
  - `yan_yana_<female|male>_<poz>.jpg`: aynı poz, solda Faz 7, sağda Faz 7a.
  - `ozet_female.jpg`, `ozet_male.jpg`: bütün pozlar; üst sıra Faz 7, alt sıra Faz 7a. `ozet_*_lod1.jpg`: LOD1.
  - `video_female.mp4`, `video_male.mp4`: 30 sn telefon ekranı videosu; point_board'da kameranın yumuşak
    genişleyip geri gelmesi görülür.

## 1. Kamera: yakın kadraj (`TeacherFraming`, kompozisyon kipi)

Dinlenme çekimi iki koşuldan hesaplanır (kamera yatay, dikey görüş açısı 27°): baş tepesi (Blender'dan pişirilmiş
`RestHeadTop`) görünümün %90 yüksekliğinde, masanın arka üst kenarı %19 yüksekliğinde. Yatayda tahta çerçevesinin iç
kenarı ekranın %38'inde; öğretmen kökü %53–60 arasında (merkezin biraz sağı).

| | baş tepesi üstten | masa kenarı alttan | belüstü (görünüm yüksekliği) | tahta (telefon / tablet) |
|---|---|---|---|---|
| Kadın | %10,5 | %19,0 | %70,5 | %38 / %43 |
| Erkek | %10,4 | %19,0 | %70,6 | %38 / %42 |

Faz 7'de öğretmen görünümün yalnız üst ~%35'indeydi; şimdi belüstü görünümün %70'i. Zemin hiçbir çekimde görünmez
(görünümün alt kenarı masanın ön panelinde; masanın arkasından geçen bakış duvara zeminin üstünde çarpar; test).

## 2. point_board: yumuşak genişleme

Her klip için bütün karelerdeki denetim noktalarının (omuz, dirsek, bilek, parmak uçları, baş, baş tepesi) dışbükey
zarfı Blender'dan pişirildi (`TeacherFramingBounds.ClipHull`). Zarf dinlenme kadrajına sığmazsa kamera yerinde kalır,
görüş açısı 0,25° adımlarla açılır ve gerekirse tahtaya kayar; 0,4 sn smoothstep ile geçer, daralma 0,3 sn gecikmeyle
başlar (önceki jestin sönen pozu kadrajda kalsın diye). Kamera konumu değişmediği için gövde kesiği her çekimde masanın
arkasında kalır.

Genişleyen tek klip point_board, yalnız telefonlarda:

| | 9:16 | 9:19,5 | 9:20 | 3:4 tablet |
|---|---|---|---|---|
| Kadın | 27,25° | 29,5° | 30,5° | yok |
| Erkek | 28° | 30,75° | 31,5° | yok |

Kadraj testi (12 klip, bütün kareler, 4 ekran oranı, çalışma anındaki geçiş modeliyle): en dar kenar payı kadın 72 px,
erkek 23 px (tablet, point_board); FPS kutusunun ve düğmelerin altında hiçbir nokta yok. Gövde kesiği masa üst
yüzünün kadında 1,0 cm, erkekte 2,1 cm altında.

## 3. Masa: ince ahşap tabla + ön panel

- Kutu yerine 3,5 cm kalınlıkta, üst kenarları 8 mm pahlı tabla (ahşap damarı uzun kenar boyunca; hafif parlak) ve
  tablanın 5 cm gerisinde ön panel; iki yan panel. Tabla gölge düşürür.
- Doku `Assets/Art/Classroom/DeskWood.png` (512², tekrarlanan; `Tools/classroom/make_textures.py` üretir).
- Masa üst kenarı (z 0,5 m, y 0,95 m) ellerin altında kalır (bütün kliplerde el masanın içine girmez; test).

## 4. Arka duvar: çok hafif sıcak gradyan

- Düz gri yerine sıcak kırık beyaz, yukarıdan aşağı yumuşak koyulaşan gradyan ve öğretmenin arkasında çok hafif
  aydınlık (`WallGradient.png`, 256×512, titreşimli; bant yok). Ekranda yaklaşık (195,189,177) → (185,176,159).
- Not: Faz 7'deki duvar önden doğrudan ışık aldığı için ton eşlemeden önce kırpılıyor ve düz griye dönüyordu; taban
  rengi buna göre düşürüldü, gradyan ve sıcak ton artık görünüyor.

## 5. Performans

Sahneye yalnız birkaç küçük ağ (tabla, panel, iki yan, duvar dörtgeni: toplam < 300 üçgen) ve iki küçük doku
(512² ASTC + 256×512) eklendi; Faz 7'ye göre 3 çizim çağrısı fazla. Kamera geçişi kare başına birkaç çarpma.
FPS hedefi 60 değişmez.
