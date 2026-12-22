# Faz 8a1 — kalça ve belden aşağısı pürüzsüz (bel ve üstü aynı)

İstek: bel değişmesin; belin altında (z ≈ 1153 mm'den aşağısı) siluet bel → kalça → etek ucu tek, sürekli, dışbükey
yumuşak eğri olsun; önden kalça hizasındaki kırılma/basamak ve kare etek köşeleri, yandan popo üstündeki köşe ve
küçük tümsek kalksın. Kalça çevresi Faz 8a'ya göre ±%1, bel çevresi ve belin üstü ≤ 1 mm. Kanıt: önden ve yandan
siluetin açı değişimi bel → etek ucu her 5 mm'de ≤ 8°.

## Sonuç (elbise, LOD0; LOD1 aynı)

Açı değişimi = ardışık 5 mm'lik siluet parçalarının eğim açıları farkı (`olcum.json`, her 5 mm'lik değer dahil).

| Siluet hattı | Faz 8a (main): en büyük kırılma | Faz 8a1 | > 8° örnek |
|---|---|---|---|
| önden sol kenar | **12,1°** (z 917, bilek manşeti hizası) | **6,5°** (z 882) | 1 → 0 |
| önden sağ kenar | **12,4°** (z 917) | **6,5°** (z 1127) | 1 → 0 |
| yandan ön | 8,1° (z 837, etek ucu) | **3,2°** (z 867) | 1 → 0 |
| yandan arka | **11,4°** (z 1142, popo üstü/bel); 9,3° (z 1102) | **6,6°** (z 1137) | 2 → 0 |
| LOD1 arka | 15,7° (z 1142) | 6,5° | 2 → 0 |

**Şu anki (Faz 8a) en büyük kırılma**: önden 12,4° (z 917 mm, manşetin hemen üstü), yandan arkada 11,4°
(z 1142 mm, belin hemen altı).

Eğrilik işareti (|değişim| > 1°; + dışbükey, − içbükey), etek ucundan bele:

* Önden sol/sağ: Faz 8a'da 5–7 kez işaret değiştiriyordu (yanlarda ileri-geri). Faz 8a1: etek ucundan z ≈ 990'a
  kadar hep dışbükey (kalça tek yay), z 1082'den bele hep içbükey; **tek bükülme**. Bel en dar yer olduğu için
  belin hemen altında bir içbükey geçiş kaçınılmaz (bel bir köşe olmadıkça).
* Yandan arka: Faz 8a'da popo üstünde (z 1002–1012) dışbükey → içbükey → dışbükey (küçük tümsek) ve bel altında
  9,3° + 11,4° köşe. Faz 8a1: etek ucundan z 1007'ye kadar hep dışbükey (popo **tek yay**), z 1092'den bele hep
  içbükey; tek bükülme.
* Yandan ön: tek bükülme (etek ucunda dışbükey, karın hattı içbükey).
* Etek alt köşeleri: etek ucu artık son 3,5 cm'de içe kıvrılıyor (önden sol kenar 882'de −195,2 → uçta −192,9 mm;
  Faz 8a'da uçta 3 mm dışa açılıyordu) ve etek ucu halkası planda elipse yuvarlandı. `kalca_yakin.jpg`'de önden
  alt köşeler yuvarlak. Kalan küçük köşelenme halkadaki köşe sayısından (~9°'de bir; LOD0 24.982/25.000,
  köşe eklenemiyor).

Ölçüler (Faz 8a'ya göre, `body_measure.py`, elbise):

| | Faz 8a | Faz 8a1 | Fark |
|---|---|---|---|
| bel çevresi (z 1151,6) | 685,7 mm | 685,6 mm | −0,1 mm (−%0,01) |
| bel eni | 246,4 mm | 245,6 mm | −0,8 mm; arka uç +0,8 mm |
| kalça çevresi (z 886,6) | 1052,4 mm | 1045,5 mm | **−%0,66** (±%1 içinde) |
| kalça eni | 392,4 mm | 391,4 mm | −%0,25 |
| yanlar (z 1046,6) çevre / en | 795,6 / 302,6 | 791,7 / 299,7 | −%0,5 / −%0,96 |
| yanlar arka uç | 62,7 | 57,8 | −4,9 mm (bel üstü çukura iniş tek yaya yayıldı) |

* **Bel kilidinin (z 1153) üstündeki her köşe: 0,000 mm** (iki LOD). Göğüs altı ve üstünde siluet farkı: önden
  0,0, yandan ön 0,0, yandan arka 0,52 mm (z 1137 köşe sırasıyla kilidin üstündeki sıra arasındaki kenar; bel
  kesitindeki en büyük nokta kayması 0,86 mm).
* Elbisede en çok taşınan köşe 28,9 mm: etek ucu halkasının çapraz köşeleri (yuvarlatma). Kalça/popo bölgesinde
  en çok 14 mm (arka bel altı: iniş üç köşe sırasına yayıldı).

## Yöntem

Elbise ağı seyrek: kalça-bel arasında köşe sıraları ~35 mm aralıklı ve LOD0 bütçesi dolu (24.982/25.000),
sıra eklenemez. Siluet bir çokgen; açı değişimi köşe sıralarında toplanıyor. Bu yüzden iki adım:

1. **Yüzey düzeltme** (`Tools/blender/hip_fair.py`): gövde ekseni etrafında 2,5° × 2,5 mm ızgarada yüzey
   örneklenir (ışın). Her açı sütununda:
   * Gauss yumuşatma;
   * yanda ve arkada etek ucundan bele kadar içbükey üst zarf (kalça/popo tek yay; önde karın serbest);
   * cezalı en küçük kareler, bel kilidinde C1 bağlantı;
   * kalça bandında kesit alanı korunur.

   Kilidin 3 cm altından kilide doğru sonuç özgüne yaklaşır. Etek ucu halkası elipse yuvarlanır ve son 3,5 cm
   5 mm içe kıvrılır. Köşeler eksenden ΔR kadar taşınır.
2. **Siluet açı sınırlayıcı** (`Tools/blender/sil_fair.py`): ölçümle aynı 5 mm kesitlerde dört siluet hattı
   (önden sol/sağ, yandan ön/arka).
   * Her kesitte uç noktaya yakın kenarlar aday alınır; siluet bunların en büyüğüdür.
   * Kaydırma alanı Δ(z), 1 mm ızgarada, sektördeki köşeleri o yönde taşır.
   * Çözülen problem: min Σ Δ² + düzgünlük + ceza(açı değişimi > 6,5°) + ceza(ters eğrilik). Bükülme
     yüksekliği: önden 1040 mm, arkada 1050 mm, önde 900 mm.
   * Bel bandı (kilidin 3 cm altı) ±0,3 mm ile sınırlı; kilidin üstü sabit.
   * Uç kenarlar her turda yeniden bulunur (3 tur).
3. Özel normaller yalnız taşınan köşeler ve iki komşu halkada yenilenir (`surface_smooth.smooth_normals(region)`).

Ayarlar `teacher_spec.HIP_FAIR`. Yeni derlemede C3 bunu iki LOD'a uygular (relax'tan sonra, normallerden önce;
LOD1 LOD0'ın hedef yüzeyine oturur). Commit'teki model için `Tools/blender/hip_fair_apply.py` main'deki
`.blend`'e uygulandı ve `mesh_transplant.py` ile yalnız `Outfit`/`Outfit_LOD1` ağ verisi değiştirildi.
Neden: elbise LOD1'in üçgenlemesi yeniden derlemede main'dekiyle birebir çıkmıyor; bu yolla belin üstü ve
topoloji birebir aynı.

### Deri

Kalça/trokanter derisi son ağda yok: B aşamasında elbisenin altında kalan deri siliniyor (0,86–1,06 m arasında
gövdede yalnız kol/el köşeleri var). Görünen kalça silueti tamamen elbise. Deriyi A aşamasında düzeltmeyi
denedim (aynı yöntem, 0,875 m üstü). Elbise bu deriye oturtulurken değişiklik bele kadar yayıldı: bel çevresi
−%0,7, göğüs altı üstünde 1,4 mm fark. Bu "bel ve üstü ≤ 1 mm" şartını bozduğu ve görünür bir etkisi olmadığı
için deri adımı uygulanmadı. Gövde (Body) main ile 0,00 mm.

## Değişmeyenler

* Body, Head, Eyes, Hair, Headscarf, Earrings (iki LOD): main ile **0,00 mm**.
* Elbise üçgenleri, UV, ağırlıklar ve kumaş dokuları aynı.
* İskelet, klipler ve erkek öğretmen değişmedi.
* Bütçe: LOD0 24.982 üçgen (≤ 25.000), LOD1 9.993 (≤ 10.000), kemik 65, köşe başına ≤ 4 ağırlık, malzemeler aynı.

## Testler

* İçe geçme (Blender, `check_clips.py --step 1 --strict`, 12 klip, her kare): kol→gövde **0 köşe** (en derin
  0,0 mm) her klipte, örtü→kol 0. Kollar ve eller dinlenmede ve jestlerde kalçaya girmiyor.
* Siluet açıları ve eğrilik işaretleri: yukarıdaki tablo, `olcum.json`.
* CI (Unity CI çalıştırma 50840258972, commit 44af703) yeşil:
  * EditMode testleri **221/221** geçti.
  * Unity içe geçme testi (`[İçeGeçme] TeacherFemale`) her 12 klipte en derin 0,0 mm, > 5 mm köşe-kare 0.
  * Android derlemesi APK **58.355.438 bayt** (≤ 60.000.000).
  * Android açılış duman testi (emülatör) başarılı.

## Görseller

* `dinlenme_4aci.jpg`: faz8a ile aynı kamera ve ışık (`PREVIEWS=refviews`); üst satır Faz 8a, alt satır Faz 8a1.
* `siluet_kiyas.jpg`: önden ve yandan siluet üst üste, 2× çözünürlük; Faz 8a kırmızı, Faz 8a1 yeşil. Değişiklik
  yalnız belin altında.
* `kalca_yakin.jpg`: kalça-etek yakın planı, aynı kamera, 4× render kırpılmış; önden ve yandan, Faz 8a | Faz 8a1 |
  üst üste. Önden sağ dış hatta manşet üstündeki küçük çentik, kol ile elbise arasındaki boşluğun kapandığı
  yer; elbise silueti değil.
* `telefon_once_sonra.jpg`: Unity telefon kamerası, CI. Gösterilen pozlar dinlenme, explain ve point_board;
  üstte Faz 8a (main), altta Faz 8a1. Telefon kadrajında kalça ve etek masanın arkasında kalıyor. Bu yüzden
  burada fark küçük; yüz, başörtüsü, kollar ve göğüs aynı.
* `unity_dinlenme_once_sonra.jpg`: Unity dinlenme pozu 4 açı. Yandan bakışta bel altındaki arka hat tek yay.
* `telefon_female_{rest,explain,point_board}.jpg`: Faz 8a1 tek tek.
