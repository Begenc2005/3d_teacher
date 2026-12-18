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
2. **encourage tarifi** (`clips_spec.py`, `_reach`): öğrenciye uzanan, avucu YUKARI açık el.
   * Avuç hedefi (0.25, −0.35, 0.90): çoğu yukarıda, biraz öğrenciye. Supinasyon yaklaşık +70°.
   * Parmaklar ileri/öğrenciye. Başparmak dışa/yukarı.
   * Dirsek ~95° bükük. El göğüs altında (kalça→boyun ekseninin ~%50'si); tepsi kuralı için Spine2'nin
     üstünde.
   * Yeni sözleşme türü `offer` (yalnız encourage): ana karelerde avuç·yukarı ≥ 0.7 ve avuç·kamera ≥ 0.1
     olacak şekilde burulma aralığı aranıyor.
   * Neden: ilk CI'nın yakın planında (`el/erkek_encourage.jpg`, ilk koşu) "açık el" sözleşmesi
     sağlanıyordu, ama avuç yana/içe bakıyordu ve el kalça hizasındaydı (avuç normali ≈ (+0.73, −0.41,
     +0.55)). Bu hedef poz değildi. Testte encourage için ek koşullar var (bkz. 3).
3. **El yönü sözleşmesi aşaması** (`build_clips.py`, `hand_contract`). İtme ile dönüşümlü 2 tur,
   ardından son bir tur çalışıyor. Her el için ana karelerde sözleşmenin sağlandığı burulma aralığını
   buluyor ve ön kolu bu aralığa en küçük dönüşle getiriyor (yarısı ön kola, yarısı ele).
   * Burulmanın kare kare planı tek bir en iyileme ile yapılıyor (Viterbi, 1° ızgara). Sınırlar:
     |burulma| ≤ 80°, klipte kare başına ≤ 12°.
   * **Unity'deki geçiş de hesaba katılıyor.** Unity'de jest katmanı 0,35 sn'de açılıyor; klibin sonuna
     0,3 sn kala da kapanıyor (`GestureController`). Bu geçişte görünen burulma
     idle + ağırlık × (klip − idle) oluyor ve hareket hızlanıyor. İlk CI koşusunda bu yüzden kare başına
     15–21° ölçüldü. Plan artık bu karışımı da kare başına ≤ 11° tutuyor.
   * Gerekirse bilek fleksiyle (≤ 28°) yedekleniyor.
4. **Burulmanın tanımı Blender'da Unity'ye uyduruldu.** Unity Humanoid'de dirsek saf menteşe. Blender
   kolundaki menteşe dışı dönüş Unity'de üst kol burulmasına taşınıyor. Bu yüzden "üst kol çerçevesinde
   sabit menteşe" ölçüsü Blender'da Unity'den 20–30° farklı çıkıyordu (ilk CI: talk_1 sol el Blender'da 71°,
   Unity'de 99°). Artık iki tarafta da menteşe şöyle ölçülüyor:
   * dirsek bükükken geometrik: üst kol × ön kol;
   * kol düze yakınken (10–25°) dinlenmede öğrenilmiş eksene geçiliyor.

   İlk CI günlüğü bunu doğruluyor: Unity'deki en büyük burulmalar Blender'ın geometrik ölçüsüyle çoğu klipte
   0–6° içinde aynı (praise sağ 75/75°, talk_3 75/75° ve 69/69°, explain sol 65/65°, think sol 69/70°).
5. Sözleşmeyi kaynağın kendisi bozan yerler için hedef düzeltmeleri:
   * **explain:** avuç/kutup hedefleri, dirseğin dışa açılıp avucun gövdeye dönmemesi için.
   * **talk_1 sol el:** göğse dokunma yerine öne açık el (IK ağırlığı 0.9).
   * **talk_3, iki el:** kavuşuk ön kollar yerine göğüs altı hizasında açık avuçlar (IK 0.85, bütün döngü
     boyunca). Karın önünde duran avuç-yukarı el `TeacherPalmTests` "tepsi" kuralına takılıyordu (ilk CI).
     Döngünün uçlarında kol, eklem ara değeri yerine idle kol tarifinden IK hedefine geçiyor (`ik_edge`);
     eklem ara değerinde sağ kol düzleşip gövdenin önünden çaprazlamasına uzanıyordu.
   * **talk_1 sol el:** IK 80. kareye kadar tutuluyor (önce 46). Kaynakta sol kol 62–86. karelerde düz sarkıyordu.
     Unity'de orada burulma 106°'ye çıkıyor ve 23°/kare sıçrıyordu (üçüncü CI).
   * **point_board ve praise sol el** (`arm_smooth`): kaynakta sol avuç, idle'a dönerken ya da birleşik elden
     yana sarkarken 1–2 karede 30–50° dönüyor. Kolun dönüşleri o aralıkta zamanda yumuşatılıyor.
     point_board'da avucun en hızlı dönüşü 32°/kare'den 16°/kare'ye indi; Unity'deki sıçrama 16,1°'ydi.
   * **point_board sol kol en az 26° bükük** (`min_bend`). Beşinci CI'da sıçrama yine 16°'ydi (kare 82). Düz
     sarkan kol bükülürken Unity'nin ölçüsü öğrenilmiş menteşeden geometrik menteşeye geçiyor. Düz kolda ön kol
     burulması tanımsız: Humanoid burulmayı üst kolla ön kol arasında Blender'dan farklı paylaştırıyor. Dirsek
     ≥ 25° bükük kalınca iki tarafın ölçüsü de aynı geometrik menteşeye dayanıyor. Unity'deki geçişle birlikte
     tahmini en büyük adım erkekte 11,1°, kadında 11,5°. İçe geçme yok, tepsi 0,03 sn.
   * **Tutuş kenarları:** Unity'de örnekleme bir kare kayabiliyor (praise sağ, tutuşun ilk karesi 0,29). Sözleşme
     artık tutuşun iki yanındaki 2 karede de (el yola çıkmışsa) tam uygulanıyor.

## 3. Anlamsal el testi (`TeacherWristHandSemanticsTests`, `HandSemantics.cs`)

Tüm 12 klip × iki öğretmen. Klipler **tüm runtime bileşenleri açık** sahnede örnekleniyor (bilek
düzeltmesi, avuç düzeltmesi, kadraj vb.). Ölçüm el kemiğinin kendi ekseniyle yapılıyor:

* parmak yönü f = bilek→orta parmak kökü,
* yan eksen a = serçe kökü→işaret kökü,
* avuç normali n = −s·(f×a) (s: sağ +1, sol −1),
* ön kol burulması: dirsekten ele, pronasyon −, supinasyon +. Menteşe dirsek bükükken üst kol × ön kol,
  kol düze yakınken (10–25°) dinlenmede öğrenilen eksen.

"Ana kare" (hareketin tutulduğu kareler): el dinlenme konumundan ≥ yolun yarısı (en az 0.12 m) uzakta,
dinlenme yüksekliğinin en fazla 5 cm altında ve 0.35 m/s'den yavaş.

| Sözleşme | Klipler | Koşul (ana karelerde) |
|---|---|---|
| açık el | explain, encourage, praise, talk_1/2/3 | avuç·yukarı + avuç·kamera > 0.3; avuç·gövdeye ≤ 0.5; avuç·aşağı ≤ 0.5; parmak·(gövde merkezine) < 0.5 |
| sunma | point_board | max(avuç·kamera, avuç·tahta) > 0.3; parmak·gövde < 0.5; parmak kıvrımı ≤ 65° (açık el) |
| kalp / çene | greet / think | yalnız el-tipi ve burulma kuralları (avuç bilerek gövdeye/çeneye) |
| encourage ek (sağ el) | encourage | avuç·yukarı ≥ 0.6; avuç·kamera ≥ 0 (hafif öğrenciye); parmak·öğrenci (yatay) > 0.3; başparmak dışa/yukarı > 0; el bel-göğüs arası (kalça→boyun oranı 0.2..0.8) |
| hepsi | 12 klip | el tipi: başparmak avucun doğru tarafında (sağ/sol el çapraz çarpım işareti); ön kol burulması ≤ ±90°; ±180 atlaması yok; kareden kareye burulma değişimi ≤ 15° |

**Bozuk örnek** (`BrokenHand_Rotated180_IsCaught`): aynı ölçüm, el kemiği ön kol ekseni etrafında
180° çevrilerek tekrarlanıyor. Test şunların yakalandığını doğruluyor:
* bütün kareler çevrildiğinde: "avuç yukarı/öğrenciye değil" ve "ön kol burulması";
* klibin ortasından itibaren çevrildiğinde: "±180 atlaması".

Temiz çalıştırmanın hatasız olduğu ve > 10 ana kare bulunduğu da aynı testte kontrol ediliyor.

**Dinlenme pozu, kare sonunda ölçülüyor.** Klip örnekleriyle aynı anda, bütün LateUpdate'lerden sonra ölçülüyor.
Yeni kurulan öğretmen ilk karelerde bağ pozunda kalabiliyor. Üçüncü CI'da kadının dinlenmesi dirsek 14°,
burulma −4° ölçüldü; bütün idle kareleri "ana kare" sayıldı ve kadındaki hataların çoğu bundan çıktı. Ölçüm,
iki dirsek de 10 kare boyunca ≥ 30° bükük kalınca yapılıyor; olmazsa test bunu ayrı bir hata olarak söylüyor.
Bekleme süreyle sınırlı (120 sn), "yield" sayısıyla değil. Düzenleyici güncellemesi oyuncu karesiyle bire bir
değil (CI'daki yazılım GPU'sunda kare ~200 ms). Eski 20 "yield"lik bekleme, yeni kurulan kadın öğretmen daha hiç
oyuncu karesi görmeden bitiyordu.
Hata veren her el için günlüğe kare kare burulma / dirsek / avuç·yukarı+kamera yazılıyor.

**Sınıf adları** `TeacherWristHandSemanticsTests` ve `TeacherWristFaz7dPreviews`. Bu iki test oynatma kipine
giriyor; adları alfabede `TeacherStartupTests`'ten önce gelince açılış testinin gölgelendirici ısınması 3 ms'den
270–410 ms'ye çıkıyordu. 7c'nin oynatma kipi testleri gibi (`TeacherWrist*`) artık ondan sonra koşuyorlar.
`KnownPoses_SignsAreRight` işaretleri sabitliyor: idle'da sol burulma > 30, sağ < −10;
encourage %50'de sağ burulma 30..90, avuç·yukarı + avuç·kamera > 0.3 ve avuç·yukarı ≥ 0.6.

## 4. Sonuçlar

### Blender (erkek, kurulum iskeleti) — sözleşme betiği, `check_clips --step 1`

| Klip / el | burulma aralığı | en büyük adım (klip / Unity geçişi) | ana kare up+cam | not |
|---|---|---|---|---|
| encourage Sağ | −39..+75 | 12 / ≤ 11 | 1.03 | avuç·yukarı ≥ 0.74, avuç·kamera ≥ 0.26, parmak·öğrenci 0.97, el yüksekliği 0.49–0.55; kadında (doğrudan) 0.70 / 0.32 |
| explain Sağ / Sol | −39..+71 / +41..+65 | 10 / 4 | 0.83 / 0.58 | |
| praise Sağ | −18..+76 | 12 / 11 | 0.57 | (7c: 162° sıçrama) |
| talk_1 Sol | +58..+77 | 2 / 2 | 0.63 | göğse dokunma kalktı; düz sarkan kol yok |
| talk_3 Sağ / Sol | −39..+76 / +65..+75 | 10 / 1 | 0.81 / 0.77 | kavuşuk kol kalktı |
| point_board Sağ | −39..+48 | 4 / 6 | sunma 0.73 | kıvrım 35° |

* Bozuk el: **0**.
* İçe geçme (kol→gövde, örtü→kol): iki öğretmende 12 klipte **0 köşe**.
* Tepsi kuralı (`TeacherPalmTests` ile aynı ölçü, Blender'da): iki öğretmende hiçbir el 0,3 sn'yi
  geçmiyor.
* Telefon kadrajı değişmedi. Kadraj sınırları (`TeacherFramingBounds.cs`) yeni el uçlarıyla yeniden
  üretildi.

Kadın için aynı erkek quaternion'ları Blender'da **doğrudan** (Humanoid'siz) uygulanıyor. Bu yalnızca yol
göstericidir: talk_1 sol 103°, point_board sol tek karede 30° adım çıkıyor. Unity'de klip Humanoid ile
kadına aynı kas değerleriyle aktarılıyor; ilk CI'daki önizleme günlüğünde kadın ve erkek burulmaları 2° içinde
aynı (talk_1 sağ 19/21°, talk_3 sağ 47/49°). Yetkili ölçüm aşağıdaki Unity testidir.

### Unity (CI, iki öğretmen, tüm runtime bileşenleri açık)

İlk koşu (eski ölçü ve plan; bu düzeltmelerden önce) şunları yakaladı:
* Erkekte kare geçişlerinde burulma sıçraması 15,5–20,9°/kare (explain, praise, greet, think, point_board sol,
  talk_3 sağ, encourage sol).
* talk_1 solda 99° burulma.
* talk_3 sol elde 1,0 sn tepsi (`TeacherPalmTests`).
* Kadında dinlenmede menteşe öğrenilemedi (eşik 30° bükülme; artık 10°).

Bozuk el (180°) örneği ilk koşuda da üç hatayı yakaladı: "avuç yukarı/öğrenciye değil", "ön kol burulması
177°" ve ortadan çevrilince "±180 atlaması 46° → −134°".

İkinci koşu (7659b6f) derlenemedi: `HandSemantics.cs`'de iç kapsamda aynı adlı `t` değişkeni (CS0136).
Düzeltildi. Test dosyası artık yerelde Unity başvuru derlemeleriyle derleniyor.

Üçüncü koşu (5426a8b):
* Erkekte yalnız üç hata kaldı:
  * talk_1 sol: 106°, sıçrama 22,8°;
  * point_board sol: sıçrama 16,1°;
  * praise sağ: avuç·yukarı+kamera 0,29.
* encourage sağ eli Unity'de sözleşmenin içinde: avuç·yukarı ≥ 0.74, avuç·kamera ≥ 0.09, parmak·öğrenci 0.98,
  burulma ≤ 75°, yükseklik 0.49–0.55.
* Kadındaki hatalar yukarıda anlatılan dinlenme ölçümünden. Açılış testi de sınıf sırasından.
* Hepsi düzeltildi (bkz. 2.5 ve 3).

Dördüncü koşu: açılış testi yeniden geçti (en uzun kare 1,1 ms). El testinde dinlenme beklemesi "yield"
sayısıyla yapılıyordu; düzenleyicide bu oyuncu karesi demek değil, o yüzden süreye çevrildi.

Beşinci koşuda (da742f1) kadının dinlenmesi doğru ölçüldü: burulma 63° / −41°, dirsek 54° / 62°. Kalan hatalar:
* point_board sol: iki öğretmende 16°'lik sıçrama (yukarıda, `min_bend`).
* Kadında encourage sol: tek bir "ana kare"de encourage'a özgü koşullar sol ele de uygulanmış. encourage tek elli
  bir jest (davet eden el sağ), sol el yana sarkıyor. Ek koşullar artık yalnız sağ ele uygulanıyor; sol el genel
  açık el kurallarıyla denetleniyor.

**Altıncı koşu (732a064): bütün işler yeşil.**
* EditMode: 221/221 geçti.
* Android derlemesi: APK 58 355 022 bayt (bütçe 60 000 000).
* Emülatörde açılış duman testi: geçti.

**Anlamsal el testi.** Anlamsal el testi iki öğretmende 12 klipte hatasız; bozuk
el örneği de yakalandı (aşağıda).

En büyük değerler (sağ / sol el; burulma |°|, kareden kareye en büyük adım °/kare, ana kare sayısı, ana karelerde
en küçük avuç·yukarı+kamera):

| Klip | Erkek sağ | Erkek sol | Kadın sağ | Kadın sol |
|---|---|---|---|---|
| encourage | 74°, 12,5, 34 ana, 0.93 | 70°, 13,8, — | 72°, 12,5, 34 ana, 0.88 | 68°, 13,8, 3 ana, 0.55 |
| explain | 76°, 12,1, 46 ana, 0.66 | 66°, 4,0, 49 ana, 0.56 | 74°, 12,2, 46 ana, 0.63 | 64°, 4,1, 49 ana, 0.51 |
| praise | 76°, 12,9, 35 ana, 0.38 | 65°, 10,5, — | 74°, 12,9, 35 ana, 0.38 | 63°, 10,4, — |
| talk_1 | 43°, 9,5, — | 77°, 2,1, 64 ana, 0.51 | 45°, 9,5, — | 75°, 2,2, 64 ana, 0.49 |
| talk_3 | 77°, 12,3, 67 ana, 0.64 | 75°, 2,0, 68 ana, 0.66 | 75°, 12,3, 67 ana, 0.62 | 73°, 2,0, 69 ana, 0.62 |
| point_board (sunma) | 48°, 5,9, 32 ana, sunma 0.82 | 65°, 11,2, — | 46°, 5,9, 32 ana, sunma 0.82 | 63°, 11,2, — |
| greet (kalp) | 60°, 10,1, 31 ana | 65°, 9,5, — | 58°, 10,0, 32 ana | 63°, 9,5, — |
| think (çene) | 69°, 8,5, 32 ana | 65°, 5,7, 33 ana | 67°, 8,5, 32 ana | 63°, 5,8, 34 ana |
| idle / listen / nod / talk_2 | ≤ 42°, ≤ 0,1 | ≤ 65°, ≤ 0,1 | ≤ 42°, ≤ 0,1 | ≤ 63°, ≤ 0,1 |

* Bütün kliplerde burulma ≤ 77° (sınır ±90°) ve adım ≤ 13,8°/kare (sınır 15). ±180 atlaması yok; el tipi iki
  elde doğru.
* **encourage sağ elin ana kareleri (15–48):**
  * avuç·yukarı ≥ 0.74 (erkek) / 0.71 (kadın), avuç·kamera ≥ 0.14 / 0.12;
  * parmak·öğrenci 0.98 / 0.99, parmak·gövde ≤ −0.92;
  * başparmak dışa/yukarı, el kalça→boyun ekseninin %48–55'inde.
* Kadın ve erkek değerleri 1–3° içinde aynı: Humanoid aktarımı eli bozmuyor.
* Bozuk el (180°) üç kez yakalandı:
  * bütün karelerde: "avuç yukarı değil", "başparmak dışa/yukarı değil", "ön kol burulması 179°";
  * ortadan itibaren: ayrıca "±180 atlaması 74° → −106°".

## 5. Önizlemeler

* `izgara.jpg`: telefon kamerası (1080×2400), 12 klip (satır) × 5 kare (%10/30/50/70/90); solda erkek,
  sağda kadın.
* `el/`: her el jesti için el yakın planı. Sarı ok avuç normali, camgöbeği ok parmak yönü
  (masa gizli).
  * `erkek_*.jpg` ve `kadin_*.jpg`: encourage, explain, praise, talk_1, talk_3, point_board, greet, think.
  * Her görüntüde solda sağ el, sağda sol el.
  * Kare, jestin ana karesi.

Kareler CI'da Unity'den alındı (732a064, `TeacherWristFaz7dPreviews`): demo sahnesi oynatma kipinde, bütün runtime
bileşenleri açık, Android kalite seviyesinde.

encourage yakın planında iki öğretmende de sağ avuç yukarı ve hafif öğrenciye açık. Parmaklar öğrenciye, başparmak
dışa, el göğüs altında. Telefon fotoğrafındaki ters el (el sırtı kameraya, parmaklar gövdeye) yok.

## 6. İnceleme: pençe el (encourage)

İnceleme fotoğrafında encourage avucu yukarı bakıyordu ama parmaklar pençe gibi yukarı kıvrıktı (top tutar ya da
çağırır gibi). Parmaklar öğrenciye değil, yukarıya/öğretmene dönüktü.

**Neden.** encourage parmakları `REACH_FINGERS = 0.7` ile kuruluyordu, yani idle tutuşunun kıvrımının %70'i.
Bu kıvrım el yanda sarkarken doğal duruyor. Avuç yukarı dönünce aynı kıvrım parmak uçlarını yukarı kaldırıyordu.
Parmak başına MCP + PIP + DIP toplamı 43–62° idi.

**Düzeltme (yalnız encourage).**

* El pozu artık bir kıvrım oranı değil, eklem açılarıyla tanımlı (`clips_spec.HAND_POSES["offer"]`,
  `build_clips.hand_pose`). Her eklem kendi bükülme düzleminde döner; normal = proksimal kemik × avuç normali.
  * MCP 8–13°, PIP 12–16°, DIP 6–8°.
  * Parmaklar dinlenme açıklığının %60'ı kadar yana ayrık.
  * Başparmak gevşek ve yana açık.
* Kol (`_reach`):
  * Parmak ekseni öğrenciye, hafif aşağı ve içe.
  * Dirsek kutbu öne-aşağı.
  * El göğüs kemiğinin (Spine2) 6–8 cm üstünde; tepsi bölgesinin dışında.
  * Yaklaşırken avuç erken döner (kare 10 anahtarı).
  * Tutuş 46. kareye kadar sürer. Bırakışta avuç, el hızlanmadan dönmez.
* encourage sözleşmesi bileğe en çok 8° ek ekstansiyon verebilir (`offer_flex`).
* **Telefon kamerası el hizasında.** Unity telefon kamerası ~1.27 m yükseklikte, Blender önizleme kamerasından
  (1.55 m) alçak. İlk denemede (8fb54e5) avuç Blender'da öğrenciye dönüktü, Unity'de ise avuç·kamera en az 0.00 /
  −0.03 çıktı. Bu yüzden avucun öğrenciye hafif dönüşü artık bilek ekstansiyonundan gelmiyor; gövde 2° daha fazla
  öne eğiliyor ve parmak ekseni hafif aşağı bakıyor (bca24cf).

**Anlamsal teste eklenen kurallar** (`HandSemantics`, encourage sağ el, ana kareler):

| Kural | Sınır |
|---|---|
| En kıvrık parmağın MCP + PIP + DIP toplamı | ≤ 45° |
| Bilek → orta parmak ucu · kamera (3B) | ≥ 0.5 |
| Bilek ekstansiyonu | ≤ 20° |
| Dirsek iç açısı | 95–125° |

* Ölçü kendi bükülme düzleminde alınır; abdüksiyon dışarıda kalır. Parmak ucu yönü distal kemiğin kendi ekseninden
  hesaplanır ve eksen hatası < 5° olarak doğrulanır.
* Yeni bozuk örnek: eklemler 25° bükülünce test yakalıyor — "parmaklar pençe gibi kıvrık (parmak kıvrım toplamı
  80° > 45°)".

**Unity sonuçları** (CI, bca24cf, demo sahnesi, bütün runtime bileşenleri açık; ana kareler 17–50):

| | erkek | kadın |
|---|---|---|
| parmak kıvrımı (işaret / orta / yüzük / serçe, MCP/PIP/DIP) | 8/12/6, 10/14/7, 12/15/7, 13/16/7 | 7/13/6, 9/14/7, 10/17/6, 12/16/7 |
| kıvrım toplamı en çok | 36° | 35° |
| parmak ucu·kamera en az | 0.99 | 0.98 |
| avuç·yukarı en az | 0.68 | 0.65 |
| avuç·kamera en az | 0.07 | 0.04 |
| bilek ekstansiyonu en çok | 18° | 18° |
| dirsek iç açısı | 111–119° | 111–119° |
| tepsi | 0.00 s | 0.00 s |

* Blender'da da kontroller temiz:
  * içe geçme: iki öğretmende 0 mm;
  * el sözleşmesi: BOZUK 0;
  * runtime adım ≤ 11°/kare.
* EditMode 221/221 geçti.

**Önizlemeler**

* `el/erkek_encourage.jpg` ve `el/kadin_encourage.jpg`: el yakın planı. Avuç yukarı, parmaklar neredeyse düz ve
  hafif ayrık, uçlar kameraya doğru.
* `izgara.jpg`: CI karelerinden yeniden üretildi. Animasyonu değişen tek satır encourage.
* `encourage_tam/{erkek,kadin}_{30,50,70}.jpg`: telefon kamerasından encourage %30/%50/%70 tam kare (1080×2400).
