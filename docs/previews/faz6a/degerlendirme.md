# Faz 6a: kadın elbisesinde göğüs tepesi ve gövde yüzeyi pürüzsüz

Faz 6 görünümü korundu. Değişmeyenler:
- yüz, başörtüsü,
- kollar, omuzlar,
- hacim, oranlar, siluet,
- elbise rengi ve dokusu,
- hareketler.

Değişen yalnız kumaş yüzeyi. Erkek modeline dokunulmadı.

| Dosya | İçerik |
|---|---|
| `gogus_blender_once_sonra.jpg` | Blender, göğüs/gövde yakın planı önden / 3/4 (35°) / yandan (90°). Üst satır Faz 6, alt satır Faz 6a. Aynı kamera ve ışık |
| `gogus_unity_once_sonra.jpg` | Unity, göğüs/gövde yakın planı önden / 35° / yandan. Üst satır Faz 6 (CI 49308091143), alt satır Faz 6a |
| `kadin_dinlenme_tam_boy.jpg` | Unity, dinlenme pozu önden / 30° / 45° / 90° |
| `gestures_TeacherFemale.jpg` | Unity, 11 jestin her birinden 3 kare (%25 / %50 / %75) |
| `olcum.json` | Faz 6 / Faz 6a ağ karşılaştırması (`Tools/blender/compare_surface.py`) |

## 1. Neden sivriydi

Elbise (Outfit) LOD0'da yalnız ~2.500 üçgenlik bir ağ. Altında gövde derisi yok; elbisenin kapladığı deri yüzleri
silinmiş. Bu yüzden kusurlar doğrudan kumaş ağından geliyordu:

- **Sivri göğüs tepesi.** Göğüs tepesinde iki köşe (x = ±11,4 cm, değerlik 4) komşularının ortalamasından 13 mm
  dışarıdaydı. Kumaşın üstünden meme ucu gibi bir tepe noktası belli oluyordu.
- **Gövdede tümsek/çukur ve köşeli gölge.** Kumaş ağında özel normal yoktu; köşe normalleri düşük çözünürlüklü
  yüzlerden hesaplanıyordu.
- **Normal haritası.** Kumaşın normal haritasında göğüse özgü bir kıvrım yoktu: Faz 6'da kıvrım/dikiş kapalıydı,
  yalnız hav dokusu ve nakış kalmıştı. Dokular değişmedi.

## 2. Ne yapıldı (`Tools/blender/surface_smooth.py`, C3, yalnız kadın)

**Alt bölme yok.** LOD0 bütçesi doluydu: 24.925 / 25.000. Alt bölme yalnız elbiseyi ~10.000 üçgene çıkarırdı;
başörtüsü ve yüz azaltılamazdı.

**Gövde bölgesi.** İşlem yalnız şu kumaş köşelerinde yapıldı:
- ağırlığın neredeyse tamamı Hips/Spine*'da olan köşeler,
- kalça ekleminin üstündekiler (etek kıvrımları değişmez).

Kollar, omuzlar, boyun ve yaka/etek/manşet kenarları (1 halka) sabit.

**Taubin yumuşatma** (λ 0,5 / μ -0,53):
- hacmi korur, yalnız yüksek frekanslı tümsekleri giderir,
- köşeler yalnız kendi normalleri boyunca taşınır; UV, nakış ve kumaş dokusu yerinde kalır,
- 4 adım (LOD1'de 3),
- göğüs tepesi çevresinde (9 cm) 10 ek adım: sivri uç yerine yuvarlak bir kubbe.

**Yumuşak özel normaller:**
- köşe normali komşularıyla ortalanır,
- 60°'den keskin kıvrımlar karışmaz,
- köşe başına sapma en çok 20°,
- FBX'e yazılır; Unity normalleri FBX'ten içe aktarır (`importNormals = Import`).

**LOD1.** Faz 6'daki gibi pürüzsüzleştirilmemiş LOD0'dan seyreltilir, sonra ayrı yumuşatılır. Böylece seyreltme
aynı kalır, yalnız gövde bölgesi değişir.

Ayarlar: `teacher_spec.SURFACE_SMOOTH`.

## 3. Kanıt: Faz 6 ile Faz 6a farkı (`olcum.json`)

| Ölçü | LOD0 | LOD1 |
|---|---|---|
| Kumaş köşe taşıması, göğüs tepesi (9 cm) dışında, en çok | **2,85 mm** | **2,85 mm** |
| Kumaş köşe taşıması, göğüs tepesi bölgesinde, en çok | 9,2 mm | 9,1 mm |
| Kumaş köşe taşıması, ortalama | 0,27 mm | 0,29 mm |

| Siluet (kumaş yüzeyinden yoğun örnek, 1 cm yükseklik dilimleri) | Fark |
|---|---|
| Önden (sol/sağ dış hat) | 0,0 mm |
| Yandan, ön hat, göğüs bandı dışında | 1,6 mm |
| Yandan, ön hat, göğüs bandında | 2,85 mm |
| Yandan, arka hat | 2,98 mm |

Diğer ağlar bit düzeyinde aynı (en büyük fark 0,0 mm):
- Body, Head, Eyes, Hair, Headscarf, Earrings,
- LOD0 ve LOD1.

Bütçe, malzeme ve dokular da değişmedi:
- üçgen 24.925 / 9.977,
- materyal 4 / 3,
- kemik 65,
- doku PNG'leri değişmedi.

**İçe geçme:**
- Blender (`check_clips.py`, 12 klip, her 2 kare): kol→gövde 0 köşe, örtü→kol 0.
- Unity (`TeacherPenetrationTests`): 12 klipte en derin 0,0 mm.

## 4. CI

- Çalışma 49531964016 (commit f7f580e):
  - EditMode 198/198,
  - Unity içe geçme: kadın 12 klipte en derin 0,0 mm,
  - gözler ve avatar iskeleti testleri yeşil,
  - Android: yeşil, APK 57.806.673 bayt (57,8 MB ≤ 60 MB).
