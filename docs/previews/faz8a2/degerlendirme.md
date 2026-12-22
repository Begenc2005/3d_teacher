# Faz 8a2 — kalça incelme (bel ve üstü aynı, Faz 8a1 pürüzsüzlüğü korundu)

İstek: belin üstü değişmesin, yalnız kalça incelsin.

* Kalça eni (en geniş yer, z ≈ 880–920 mm) Faz 8a1'e göre %5–6 azalsın.
* Popo arka çıkıntısı ~0,8–1 cm azalsın.
* Etek ucu orantılı daralsın ve kalçadan aşağı düz, hafif bol düşsün.
* Bel ve üstü ≤ 1 mm değişsin.
* Faz 8a1'deki pürüzsüzlük korunsun: açı değişimi 5 mm'de ≤ 8°, etek köşeleri yuvarlak.

## Sonuç (elbise; `olcum.json`)

| | Faz 8a1 (main) | Faz 8a2 | Fark |
|---|---|---|---|
| kalça eni (z 886,6) | 391,4 mm | 370,2 mm | **−%5,42** |
| en geniş kalça (z 850–950) | 392,2 mm (z 882) | 371,5 mm (z 852) | −%5,3 |
| popo en arka (z 881,6) | 101,1 mm | 92,2 mm | **−8,9 mm** |
| kalça çevresi (z 886,6) | 1045,5 mm | 996,5 mm | −%4,69 |
| etek ucu eni (z 831,6) | 387,3 mm | 369,7 mm | −%4,5 |
| yanlar (z 1046,6) eni | 299,7 mm | 293,2 mm | −%2,2 |
| bel çevresi (z 1151,6) | 685,6 mm | 685,6 mm | 0,0 |
| bel eni | 245,6 mm | 245,6 mm | 0,0 |
| **bel/kalça çevre oranı** | **0,656** | **0,688** | |
| bel/kalça en oranı | 0,627 | 0,663 | |

* **Belin üstü:** bel kilidinin (z 1153 mm) üstündeki her köşe 0,000 mm değişti (iki LOD). Göğüs altı ve üstünde siluet farkı: önden 0,0, yandan ön 0,0, yandan arka 0,02 mm.
* **Ön ve karın:** ön hat (karın) hiç değişmedi; popo yalnız arkadan inceldi.
* **Kalçadan aşağısı:** düz düşüyor. 8a1'de etek ucu kalçadan 5 mm darlaşıyordu; 8a2'de en geniş yer ile etek ucu arasında 1,8 mm fark var. En geniş nokta bu yüzden 852'ye indi, ama 852 ile 882 arasındaki fark 0,5 mm.
* **Etek köşeleri:** yuvarlak kaldı. Etek ucu halkası aynı oranda ölçeklendi; 8a1'deki elips yuvarlatma ve son 3,5 cm'deki içe kıvrım korundu (`kalca_yakin.jpg`).

### Pürüzsüzlük: siluet açı değişimi, her 5 mm (etek ucu → bel)

| Hat | 8a1 LOD0 | 8a2 LOD0 | 8a1 LOD1 | 8a2 LOD1 |
|---|---|---|---|---|
| önden sol | 6,5° | **5,8°** | 6,5° | **6,0°** |
| önden sağ | 6,5° | **6,2°** | 6,5° | **6,1°** |
| yandan ön | 3,2° | **3,2°** | 3,6° | **3,6°** |
| yandan arka | 6,6° | **6,1°** | 6,5° | **6,2°** |

* Hiçbir yerde 8°'nin üstü yok.
* Her hatta tek bükülme var, 8a1 ile aynı. Etek ucundan kalça/popo boyunca dışbükey, bel altı geçişte içbükey.
* Her 5 mm'nin değeri `olcum.json` → `her_5mm` içinde.

## Yöntem

`Tools/blender/hip_slim.py` belin altında çözümsel ve yumuşak bir alan uygular. Alan yalnız köşenin konumuna bağlı; LOD0 ve LOD1 aynı yüzeye gider.

* **Yanlar:** `x' = x·(1 − sx(z))`.
  * Kalça tepesinde ve altında (z ≤ 900 mm) sx = %5,6.
  * Etek ucunda sx_hem = %4,5; böylece kalçadan aşağı düz ve hafif bol düşer.
  * 900 → 1153 mm arasında smoothstep ile 0'a iner.
* **Arka (popo):** `y' = y − sb(z)·g(y − y_Hips)`.
  * sb = %8,5, aynı geçişle.
  * g, Hips kemiğinin arkasında 4 cm yumuşak başlayan bir rampa. Ön ve yanların önü taşınmaz.
* **Kollar:** kol ağırlığı 0,5'in üstündeki köşeler taşınmaz, arada azalır.
* **Neden pürüzsüzlük bozulmuyor:** düzgün bir ölçekleme eğimleri yalnız onda birkaç derece değiştirir. Bu yüzden 8a1'in siluet sınırlayıcısını yeniden çalıştırmak gerekmedi; açılar biraz azaldı bile.
* **Ayarlar:** `teacher_spec.HIP_SLIM`.
* **Yeni derleme:** C3 (`c3_finalize.py`) adımı hip_fair'den sonra iki LOD'a uygular. Tam derlemeyle denendi: kalça eni 370,2 mm, bel 685,6 mm, açılar ≤ 6,2°, commit'teki modelle aynı.
* **Commit'teki model:** 8a1'deki gibi main'deki `.blend`'e uygulandı. Komutlar:
  * `hip_fair_apply.py -- female <çıkış> slim`
  * `mesh_transplant.py ... Outfit Outfit_LOD1`

  Böylece üçgenler, UV, ağırlıklar ve belin üstü birebir aynı kalır. Özel normaller yalnız taşınan köşeler ve iki komşu halkasında yenilendi.

### Deri ve elbise

* **Deri:** aynı alan Body ve Body_LOD1'e de uygulandı, ama son modelde kalça derisi yok. B aşamasında elbisenin altındaki gövde derisi siliniyor; belin altında Body'de yalnız kol ve el köşeleri var. Bu yüzden derideki değişiklik 0 köşe, 0,00 mm. Görünen kalça tamamen elbise.
* **Elbise:** kalçada tek kat. Kumaş kalınlığı gölgelendiricide, ağda iç kat yok. İnceltme düzgün ölçekleme olduğu için elbisenin kıvrım ve bolluk biçimi aynı oranda korunur; yalnız genişlik küçülür.
* **Altta kalan nesne:** elbisenin içinde kalçada deri olmadığından elbise→deri içe geçmesi oluşamaz.

## Değişmeyenler

* Body, Head, Eyes, Hair, Headscarf, Earrings (iki LOD): main ile **0,00 mm**.
* Elbisenin üçgenleri, malzemeleri ve en çok ağırlık sayısı aynı; yalnız köşe konumları değişti, en çok 10,7 mm.
* Kemik 65, LOD0 24.982 üçgen, LOD1 9.993 üçgen, dokular aynı.
* Yüz, başörtüsü, göğüs, omuz, kollar, hareketler ve erkek öğretmen değişmedi.

## Testler

* İçe geçme (Blender, `check_clips.py --step 1 --strict`, 12 klip, her kare): kol→gövde **0 köşe** (en derin 0,0 mm), örtü→kol 0. Kollar ve eller dinlenmede ve jestlerde kalçaya girmiyor; kalça içeri çekildiği için kollarla arası açıldı.
* Siluet açıları ve kesitler: yukarıdaki tablolar, `olcum.json` (`python3 Tools/blender/sil_report.py`).
* CI (Unity CI çalıştırma 50960271830, commit 1f22d95) yeşil:
  * EditMode testleri **221/221** geçti.
  * Unity içe geçme testi (`[İçeGeçme] TeacherFemale`) her 12 klipte en derin 0,0 mm, > 5 mm köşe-kare 0.
  * Android derlemesi APK **58.355.438 bayt** (≤ 60.000.000).
  * Android açılış duman testi (emülatör) başarılı.

## Görseller

* `dinlenme_4aci.jpg`: faz8a1 ile aynı kamera ve ışık (`PREVIEWS=refviews`). Üst satır Faz 8a1, alt satır Faz 8a2.
* `siluet_kiyas.jpg`: önden ve yandan siluet üst üste, 2× çözünürlük; Faz 8a1 kırmızı, Faz 8a2 yeşil. Değişiklik yalnız belin altında.
* `kalca_yakin.jpg`: kalça-etek yakın planı, önden ve yandan, 4× render kırpılmış. Sütunlar: Faz 8a1 | Faz 8a2 | üst üste.
  * Önden sağ dış hatta, manşetin üstündeki küçük kırmızı çentik kol ile elbise arasındaki boşluğun kapandığı yer; elbise silueti değil.
* `telefon_once_sonra.jpg`: Unity telefon kamerası, CI. Pozlar dinlenme, explain ve point_board; üstte Faz 8a1
  (main), altta Faz 8a2. Telefon kadrajında kalçanın büyük kısmı masanın arkasında kalıyor; masanın üstünde
  kalan kısımda yanlar hafif daha dar. Yüz, başörtüsü, kollar ve göğüs aynı.
* `unity_dinlenme_once_sonra.jpg`: Unity dinlenme pozu, 4 açı. Yandan bakışta popo hattı içeride.
* `telefon_female_{rest,explain,point_board}.jpg`: Faz 8a2 tek tek.
