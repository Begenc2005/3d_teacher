# Faz 7d — encourage'da ters dönük el: kök neden, düzeltme, anlamsal el testi

## 1. Kök neden

**Kaynak değil, Faz 7c bilek sınırlayıcısı.** `encourage` bir Rocketbox klibi değildir;
`clips_spec.py` içinde anahtar kareli kol IK'si ile kurulur (`build_keys` → `solve_arm_limited`).
Yani "Rocketbox kaynağını değiştirmeden oynatma" encourage için doğrudan bir karşılaştırma
vermez; bu yüzden hem IK'nin ham çıktısını hem de Rocketbox'tan gelen diğer klipleri ayrı ayrı ölçtüm.

Aşama aşama ölçüm (eski yapım, encourage sağ el, %50 karesi; burulma: + supinasyon, − pronasyon):

| Aşama | avuç·yukarı + avuç·kamera | ön kol burulması |
|---|---|---|
| Sınırlayıcısız düz IK | > 0.3 (avuç yukarı) | **+86°** (bilek fleks −46°, sapma −76°) |
| `keys` (IK + Faz 7c bilek sınırlayıcısı) | +0.29 | **−115°** |
| `wl_ilk`, `push_fit`, `son` | +0.29 … +0.12 | −114° … −107° (değişmiyor) |

Sınırlayıcının iç izinde (LIMDBG) ilk Newton adımı sapmayı −76° → −18°'ye çekerken eli kendi
ekseni etrafında da döndürdü: burulma +86° → −122°, yani **tek adımda 208° dönüş**. Eski
`wrist_limit_frame` sapma/fleks hatasını küçültürken el kemiğinin tam dönüşünü serbest bırakıyordu;
en kısa çözüm "eli ters çevirip ön kolu da çevirmek" çıktı. Sonraki aşamalar bu pozu yalnızca
taşıdı. Yani neden:

* twist'in ön kola dağıtılması **değil** (dağıtma doğru eksende, doğru miktarda),
* ±180 açı sarılması **değil** (değerler sürekli, atlama yok),
* quaternion işareti / kısa yol seçimi **değil** (q ile −q aynı sonucu veriyor),
* **bilek sınırlayıcısının burulmayı korumayan çözümü**: ihlali gidermek için el eksenini serbest
  döndürüp 208° ters bir çözüme oturuyordu.

Rocketbox kaynağını hiç değiştirmeden oynatıp aynı ölçümle karşılaştırma (burulma aralığı / en büyük
kareden kareye adım, derece):

| Klip | kaynak Sağ | kaynak Sol | Faz 7c Sağ | Faz 7c Sol |
|---|---|---|---|---|
| explain | −69..+21 / 10 | −43..+34 / 5 | −41..+150 / 23 | +46..+142 / 16 |
| praise | +52..+70 / 3 | −95..+12 / 13 | −40..+126 / **162** | +21..+65 / 8 |
| think | −84..+71 / 32 | −43..+85 / 14 | −41..+93 / 23 | +43..+164 / 20 |
| talk_1 | +39..+66 / 3 | −9..+58 / 5 | −54..+52 / 11 | +19..+93 / 12 |
| talk_3 | −18..+78 / 24 | +4..+82 / 19 | −40..+107 / 16 | +34..+88 / 8 |
| point_board | −31..+53 / 7 | +47..+49 / 0 | −40..+73 / 12 | +29..+65 / 9 |

Kaynaklarda ±90'ı aşan bir burulma yok. Faz 7c'de aynı sınırlayıcı explain/praise/think'te de
90°'nin üstüne ve praise sağda 162°'lik tek kare sıçramasına yol açmış. Ayrıca kaynağın kendisinde de
sözleşmeyi bozan iki yer var: talk_1 sol el göğse dokunup omuzda avucu geriye/içe çeviriyor; talk_3'te
ön kollar kavuşuk. Bunlar sınırlayıcıdan bağımsız, kaynak hareketinin kendisi.

## 2. Düzeltme

1. **Burulmayı koruyan bilek sınırlayıcısı** (`build_clips.py`, `wrist_limit_frame`): Newton
   yinelemesi kaldırıldı. Hedef el yönü (fleks/sapma sınırına kırpılmış) bulunuyor ve el, mevcut
   yönden buna **en küçük dönüşle** (`rotation_difference`) getiriliyor. Ön kol ekseni etrafında hiç
   dönüş eklenmiyor, dolayısıyla ters çözüm artık mümkün değil.
2. **encourage tarifi** (`clips_spec.py`, `_reach`): öğrenciye uzanan açık el. Avuç yukarı ve hafif
   öğrenciye dönük, parmaklar ileri/öğrenciye, dirsek hafif bükük, el bel-göğüs arasında.
3. **El yönü sözleşmesi aşaması** (`build_clips.py`, `hand_contract`). İtme ile dönüşümlü 2 tur,
   ardından son bir tur çalışıyor. Her el için ana karelerde sözleşmenin sağlandığı burulma aralığını
   buluyor ve ön kolu bu aralığa en küçük dönüşle getiriyor (yarısı ön kola, yarısı ele). Sınırlar:
   ±72° burulma ve kare başına ≤ 12°; gerekirse bilek fleksiyle (≤ 28°) yedekleniyor. Unity eşikleri
   90° / 15° / 0.3; aradaki pay, erkek iskeletinde kurulup kadına Humanoid ile aktarılmanın farkı için.
4. Sözleşmeyi kaynağın kendisi bozan yerler için hedef düzeltmeleri:
   * explain: avuç/kutup hedefleri, dirseğin dışa açılıp avucun gövdeye dönmemesi için.
   * talk_1 sol el: göğse dokunma yerine öne açık el (IK ağırlığı 0.9).
   * talk_3 iki el: kavuşuk ön kollar yerine açık el (0.75).

## 3. Anlamsal el testi (`TeacherHandSemanticsTests`, `HandSemantics.cs`)

Tüm 12 klip × iki öğretmen. Klipler **tüm runtime bileşenleri açık** sahnede örnekleniyor (bilek
düzeltmesi, avuç düzeltmesi, kadraj vb.). Ölçüm el kemiğinin kendi ekseniyle yapılıyor:

* parmak yönü f = bilek→orta parmak kökü,
* yan eksen a = serçe kökü→işaret kökü,
* avuç normali n = −s·(f×a) (s: sağ +1, sol −1),
* ön kol burulması: dirsekten ele, idle'da öğrenilen dirsek menteşesine göre (pronasyon −,
  supinasyon +).

"Ana kare" (hareketin tutulduğu kareler): el dinlenme konumundan ≥ yolun yarısı (en az 0.12 m) uzakta,
dinlenme yüksekliğinin en fazla 5 cm altında ve 0.35 m/s'den yavaş.

| Sözleşme | Klipler | Koşul (ana karelerde) |
|---|---|---|
| açık el | explain, encourage, praise, talk_1/2/3 | avuç·yukarı + avuç·kamera > 0.3; avuç·gövdeye ≤ 0.5; avuç·aşağı ≤ 0.5; parmak·(gövde merkezine) < 0.5 |
| sunma | point_board | max(avuç·kamera, avuç·tahta) > 0.3; parmak·gövde < 0.5; parmak kıvrımı ≤ 65° (açık el) |
| kalp / çene | greet / think | yalnız el-tipi ve burulma kuralları (avuç bilerek gövdeye/çeneye) |
| hepsi | 12 klip | el tipi: başparmak avucun doğru tarafında (sağ/sol el çapraz çarpım işareti); ön kol burulması ≤ ±90°; ±180 atlaması yok; kareden kareye burulma değişimi ≤ 15° |

**Bozuk örnek** (`BrokenHand_Rotated180_IsCaught`): aynı ölçüm, el kemiği ön kol ekseni etrafında
180° çevrilerek tekrarlanıyor. Test şunların yakalandığını doğruluyor:
* bütün kareler çevrildiğinde: "avuç yukarı/öğrenciye değil" ve "ön kol burulması";
* klibin ortasından itibaren çevrildiğinde: "±180 atlaması".

Temiz çalıştırmanın hatasız olduğu ve > 10 ana kare bulunduğu da aynı testte kontrol ediliyor.
`KnownPoses_SignsAreRight` işaretleri sabitliyor: idle'da sol burulma > 30, sağ < −10;
encourage %50'de sağ burulma 30..90 ve avuç·yukarı + avuç·kamera > 0.3.

## 4. Sonuçlar

### Blender (erkek, kurulum iskeleti) — sözleşme betiği, `check_clips --step 1`

| Klip / el | burulma aralığı | en büyük adım | ana kare up+cam | not |
|---|---|---|---|---|
| encourage Sağ | −39..+71 | 12.0 | 0.58 | parmak·öğrenci 0.81, parmak·gövde −0.84, başparmak doğru |
| explain Sağ / Sol | −39..+72 / +32..+70 | 12.0 / 11.1 | 0.82 / 0.37 | |
| praise Sağ | −39..+72 | 12.0 | 0.50 | (7c: 162° sıçrama) |
| talk_1 Sol | +23..+71 | 11.8 | 0.58 | göğse dokunma kalktı |
| talk_3 Sağ / Sol | −39..+71 / +39..+72 | 12.0 / 12.0 | 0.62 / 0.55 | kavuşuk kol kalktı |
| point_board Sağ | −39..+68 | 11.5 | sunma 0.82 | kıvrım 35° |

* Bozuk el: **0**.
* İçe geçme (kol→gövde, örtü→kol): iki öğretmende 12 klipte **0 köşe**.
* Bilek: en büyük fleks 36.9° (talk_1 L), sapma ≤ 14.1°.
* Telefon kadrajı değişmedi. Kadraj sınırları (`TeacherFramingBounds.cs`) yeni el uçlarıyla yeniden
  üretildi.

Kadın: aynı erkek quaternion'ları Blender'da **doğrudan** (Humanoid'siz) kadın iskeletine uygulanınca
explain Sol'da burulma 96° / adım 15.7° çıkıyor, diğer her şey geçiyor. Bu ölçüm yalnızca yol göstericidir:
kadın klipleri Unity'de Humanoid ile yeniden hedefleniyor. Yetkili ölçüm aşağıdaki Unity testidir.

### Unity (CI, iki öğretmen, tüm runtime bileşenleri açık)

_CI sonucu geldiğinde doldurulacak._

## 5. Önizlemeler

* `izgara_erkek.jpg`, `izgara_kadin.jpg`: telefon kamerası (1080×2400), 12 klip × 5 kare
  (%10/30/50/70/90).
* `el/`: her el jesti için el yakın planı. Sarı ok avuç normali, camgöbeği ok parmak yönü
  (masa gizli).
