# Faz 8a — kadın öğretmen: bel ve belden aşağısı hafif inceltildi

İstek: bel, alt karın, yanlar, kalça ve popo ölçülü biçimde inceltilsin; elbise yeni gövdeye oturtulsun, etek
çadır gibi açılmasın. Yüz, baş, başörtüsü, göğüs, omuzlar, kollar, eller, boy, hareketler, kadraj ve erkek
öğretmen değişmesin.

## Görseller

* `dinlenme_4aci.jpg` — faz6/dinlenme_4aci ile aynı kamera, ışık ve poz (`previews.py`, `PREVIEWS=refviews`,
  doğal dinlenme pozu). Üst satır önce (main, Faz 7d), alt satır sonra (Faz 8a): önden, yarım profil, yandan, arkadan.
* `siluet_kiyas.jpg` — önden ve yandan siluet üst üste: eski dış hat kırmızı, yeni yeşil (çakışan yerler koyu
  sarı). Aynı kamera, 2 kat çözünürlük (`PREVIEW_SCALE=2`). Göğüs altının üstünde iki hat çakışıyor.
* `telefon_once_sonra.jpg` — Unity telefon kamerası (1080×2400, CI Faz 4 kalite kapısı): dinlenme, explain,
  point_board; üst satır main, alt satır Faz 8a. `telefon_female_{rest,explain,point_board}.jpg`: yeni modelin
  tam çözünürlüklü kareleri. Telefon kadrajında masa belin altını örttüğü için fark burada küçük görünüyor;
  en açık hâli point_board'da (yarım profil: karın ve kalça hattı).
* `unity_dinlenme_once_sonra.jpg` — Unity dinlenme pozu, dört açı (CI), üst main, alt Faz 8a.
* `olcum.json` — bütün ölçümler (dilim dilim profil dahil).

## Yöntem

Gövde, MPFB taban mesh'inde aşama A'da (`build_a_assemble.py` → yeni `body_shape.py`) iskelet oturtulduktan
sonra, kıyafet oturtulmadan önce şekillenir. Böylece elbise MPFB'nin kendi oturtmasıyla yeni gövdeye uyar;
eklem küpleri taşınmadığı için kemikler birebir aynı kalır (bütün kemik başları 0,0 mm fark).

* Yükseklik, leğen eklemi (0) ile göğüs omuru (1) arasındaki oran `u` ile verilir; ayarlar
  `teacher_spec.BODY_SHAPE`. Göğüs altı (`top` = 0,91, z ≈ 1,18 m) ve üstünde taşıma tam olarak 0;
  aradaki geçiş smoothstep (C1 sürekli, kırışık yok).
* Yanlar: `x → x·(1 − side)`; bel hizasında %8,5, kalçada %6.
* Ön/arka: her 1 cm'lik dilimde gövde kesitinin merkezi ve derinliği ölçülür; ön yarı merkeze doğru en öndeki
  nokta `front` kadar geri gelecek şekilde, arka yarı `back` kadar öne gelecek şekilde ölçeklenir. Yanlardaki
  noktalar ön/arka yönde taşınmaz; alt karın düzleşir, popo hafif içeri girer.
* Kol ağırlıklı köşeler (A-pozunda kalçanın yanında duran eller) taşınmaz.
* Etek (`drape.extend_skirt`): `skirt_straight` ile her açıda yukarıdaki en geniş deri izlenir, A kesimi
  kaldırıldı (`flare` 0,03 → 0), bolluk 22 → 12 mm, kıvrım 8 → 4 mm. Etek kalçadan aşağı düz ve hafif bol
  düşüyor; boyu aynı (alt kenar z = 828,6 mm, önce ve sonra).
* Kumaş dokusu, renk ve göğüs şeridi aynı tariften yeniden pişirildi (UV yerleşimi değiştiği için).
  Doku farkı yalnızca elbisenin UV bölgesinde; başörtüsü bölgesi piksel piksel aynı.

### Yalnız elbise nakledildi

Baştan yeniden derleme gövde, baş, göz, saç ve görünen deriyi birebir üretiyor; başörtüsü ise main'deki
sürümden birkaç mm farklı çıkıyor (sonradan eklenen kodlar; bu fazdan bağımsız). Başörtüsü değişmesin diye
main'deki `.blend` korundu ve yalnız `Outfit` ile `Outfit_LOD1` ağları yeni derlemeden nakledildi
(`Tools/blender/mesh_transplant.py`; köşe grupları ve ağırlıklar dahil, FBX ayarları `sleeve_lining` ile
aynı). Denetim: main'e göre Body, Head, Eyes, Hair, Headscarf, Earrings (iki LOD) 0,00 mm; nakledilen elbise
yeni derlemeyle konum ve ağırlıkta birebir.

## Ölçüm tanımı

`Tools/blender/body_measure.py`: her 5 mm'de yatay düzlemle kesit; çevre = kesitin dışbükey zarfı (mezura gibi:
göğüs arası ve göbek çukuru köprülenir), en = x genişliği (önden siluet), ön/arka = y'nin uçları (yandan siluet).
Yükseklikler Hips kemiğine göre sabit (z ölçüsü yerden):

* bel = göbek deliğinin 3,5 cm üstü (z = 1153 mm deride, 1152 mm elbisede)
* yanlar = bel ile kalça arası (z ≈ 1049 mm)
* kalça = trokanter hizası (z ≈ 888 mm; derinin en geniş çevresi burada)
* alt karın / popo: önceki modelin en önde / en arkada olduğu yükseklikte, aynı z'de karşılaştırılır

İki yüzey ölçüldü: **deri** (gövdenin kendisi, A-pozu, elbise altında) ve **elbise** (görünen gövde, dinlenme
pozu, kollar hariç).

## Sonuç

| | İstenen | Deri (gövde) | Elbise (görünen) |
|---|---|---|---|
| Bel çevresi | −%6–8 | 703 → 648 mm, **−%7,7** | 734 → 686 mm, **−%6,6** |
| Bel eni (önden) | | −%8,1 | −%6,8 |
| Yanlar eni (love handle) | düzleşsin | −%7,2 | −%6,6 |
| Kalça eni (yanlardan) | −%5–7 | 388 → 365 mm, **−%6,0** | 439 → 392 mm, −%10,5 ¹ |
| Kalça çevresi | | 1016 → 950 mm, −%6,4 | 1150 → 1052 mm, −%8,5 ¹ |
| Alt karın öne çıkıntısı | −2–2,5 cm | z 1078: **−22,4 mm** | z 1057: −21,4 mm ² |
| Popo arka çıkıntısı | −1 cm | z 958: **−11,4 mm** | z 917: −12,7 mm |
| En dar nokta | bel hizasında | z 1173 → **1148 mm** | z 1182 → **1147 mm** |

¹ Elbisede kalça farkı deriden büyük: eski etek A kesimliydi (flare) ve kalçada 22 mm bolluk vardı; yeni etek
düz ve 12 mm bol.
² Eski elbisenin ön hattı göğüsten aşağı dümdüz iniyordu (z 1040–1180 arası hep −154 mm); bu yüzden
"elbisenin en önde olduğu yer" göğüs altına denk geliyor. Alt karın hizasında (z 1057) ön hat 154 → 133 mm.

**En önemli görsel fark:** önceden gövdenin en dar yeri göğsün hemen altındaydı (z ≈ 1,18 m); gövde oradan
kalçaya doğru A gibi genişliyordu. Şimdi en dar yer gerçek bel hizasında (göbeğin ~3,5 cm üstü, z ≈ 1,15 m),
yani önden hafif bir bel çizgisi, yandan bel hizasında hafif içe giren düz bir karın var.

### Bel/kalça oranı

| | Önce | Sonra |
|---|---|---|
| Deri, çevre oranı (bel/kalça) | **0,692** | **0,683** |
| Deri, önden en oranı | 0,657 | 0,643 |
| Elbise, çevre oranı | 0,638 | 0,652 |

Açık not: istenen ~0,75–0,80 aralığı bu ölçü tanımıyla tutturulamaz ve hedeflenmedi. Model zaten 0,69'du
(mezura tanımıyla); bel %6–8, kalça %5–7 azalınca oran neredeyse aynı kalıyor. 0,75'e çıkmak için ya bel
kalınlaşmalı ya da kalça %15 kadar daralmalıydı; ikisi de istenen değişikliklerle çelişiyor. Modelin
"belsiz" görünmesinin nedeni oran değil, en dar noktanın göğüs altında olmasıydı; bu düzeldi.

## Değişmeyenler (kanıt)

* **Göğüs altı üstünde gövde silueti** (elbise, z ≥ 1186,6 mm, her 5 mm dilimde dış hatların en büyük farkı):
  önden **1,62 mm**, yandan ön **1,71 mm**, yandan arka **1,59 mm** — hepsi ≤ 2 mm. Deride: 0,00 / 0,13 / 0,09 mm.
  Göğüsteki küçük fark MPFB'nin elbise oturtmasından geliyor (göğüs altındaki şekil değişikliği elbise
  köşelerine 1–2 cm yayılıyor); Faz 6a göğüs yumuşatması aynen uygulanıyor.
* İskelet: bütün kemik başları 0,0 mm; boy aynı. Hareket klipleri ve kadraj sınırları dokunulmadı
  (`framing_bounds.py` eski ve yeni `.blend` ile aynı kliplerde bit düzeyinde aynı çıktı veriyor).
* Yüz, baş, gözler, saç, başörtüsü, küpeler, görünen deri (eller, boyun): main ile 0,00 mm.
* Erkek öğretmen: hiçbir dosyası değişmedi.

## Testler

* İçe geçme (Blender, `check_clips.py --step 1 --strict`, 12 klip, her kare): kol→gövde **0 köşe** her klipte,
  örtü→kol 0. Daralan gövdeye kollar dinlenmede ve jestlerde girmiyor.
* Bütçe: LOD0 24.982 üçgen (≤ 25.000), LOD1 9.993 (≤ 10.000); malzeme 4/3, kemik 65, köşe başına ≤ 4 ağırlık.
* Unity EditMode (gerçek klipler, Humanoid): **221/221 geçti**. Kadın öğretmende içe geçme 12 klibin hepsinde
  en derin **0,0 mm** (> 5 mm köşe-kare 0; main'de de 0,0); kol ağzı testi kol dışına taşma 0,0 mm, delik
  0 piksel; bilek, el yönü (avuç), tahta önü, kadraj (dört en/boy oranı), üçgen/malzeme/iskelet bütçesi geçti.

## CI

* [8f22e5a](https://github.com/Begenc2005/3d_teacher/actions/runs/50811330282) (model + Blender görselleri):
  EditMode **221/221** yeşil, Android derlemesi yeşil (APK **58.355.462 bayt** ≤ 60.000.000), emülatör açılış
  duman testi yeşil. Unity görselleri bu çalıştırmanın günlüğünden (`Tools/ci/extract_log_files.py`); "önce"
  görselleri main'in (6c5ccea) son CI günlüğünden.
* Bu commit yalnız görselleri ve belgeyi ekliyor (model aynı); sonucu PR'da.
