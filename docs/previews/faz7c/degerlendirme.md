# Faz 7c — değerlendirme (bilek/el kırılması, tahta yaklaşımı)

Kapsam: telefon ekran görüntülerindeki iki hata. (A) explain / encourage / praise'de el ön koldan kopuk, bilek ~90°
kırık, manşet (kol ağzı) elden ayrı havada halka gibi; (B) point_board'da kol yatay sopa gibi dimdik, bilek geriye
kırık. İnceleme sonrası (D): erkek ceket kol ağzından arka plan görünmesi, havada gömlek halkası, yakın planda
masanın eli örtmesi. **Yüz ve arayüz değişmedi**; modelde yalnız kol ağızları değişti (D), malzemeler ve
blendshape'ler aynı.

Bütün görüntüler Unity'de, telefondaki çalışma anı bileşenleri açıkken çizildi (oynatma kipi: TeacherPhoneDemo,
Animator + GestureController geçişleri, GazeController, FaceMood, Blink, ArmHelperBones, TeacherFraming'in kendi
kadrajı, GPU derisi, Android kalite seviyesi "Medium"), 1080×2400 tam ekran. Sol üstteki FPS yazısı CI makinesinin
(yazılım çizimi) hızıdır; telefonda değil.

## Özet ve CI

CI çalıştırması **49986328880** (commit `664a227`, `[android]`; kol ağzı düzeltmesi D dahil):

- EditMode **217/217** geçti (Faz 7c testleri: `TeacherWristRuntimeTests` — çalışma anında bilek sınırları, Android
  4 kemikli deri; `TeacherWristSleeveTests` — kol ağzı astarı/manşeti ve render tabanlı delik denetimi (D);
  `TeacherWristPreviews` — bu sayfadaki görüntüler).
- Android derlemesi ✔ — APK **58 358 158 bayt** (≤ 60 000 000).
- Android açılış duman testi ✔ — x86_64 Android 14 emülatörü: `STARTUP_READY` açılıştan 23,5 sn sonra (kare 4,
  OpenGLES3), `STARTUP_FRAMES` ile kare döngüsü sürüyor, süreç ölmedi. Gerçek telefonda doğrulanmadı.
- İlk Faz 7c çalıştırması 49922903133 (`10cfceb`): EditMode 216/216, APK 58 359 098 bayt, duman testi ✔.
- Blender denetimi (`check_clips --step 1`, her kare): iki öğretmen × 12 klip, kol→gövde ve örtü→kol içe geçmesi
  **0 köşe**.
- Not: Bu PR'ın ilk CI denemelerinde Docker Hub token isteği 429 / "authentication required" döndü; iş akışına Unity
  imajını önceden çeken (önce `mirror.gcr.io`, sonra Docker Hub, 5 deneme) bir adım eklendi.

## A. Bilek/el kırılması

### Kök neden (ölçüldü)

Bilek açısı her iki tarafta da aynı tanımla ölçüldü (Blender `build_clips.wrist_angles` = Unity `WristProbe.Angles`):
elin çerçevesi (orta parmak kökü yönü, işaret→serçe ekseni, avuç normali) içinde ön kol yönünün açıları; fleksiyon /
ekstansiyon avuç normali yönünde, radyal / ulnar sapma işaret→serçe ekseni yönünde; doğal dinlenme pozuna göre.

1. **Kliplerin bilek eğrileri** (asıl neden). Faz 4–7'de eklenen kol IK hedefleri (`clips_spec.py`: EXPLAIN_R/L,
   `_approve`, `_reach`, HEART, CHIN_HEAD) elin konumunu **ve yönünü** (parmak yönü + avuç yönü) birlikte
   dayatıyordu. Kol IK'sı yalnız omuz-dirsek-bilek üçgenini çözer; istenen el yönü ön kolun ulaştığı yönle uyuşmayınca
   fark bütünüyle bilek eklemine kalıyordu. Faz 7b kliplerinde ölçülen en kötü değerler (Unity, çalışma anı, %25/%50/%75):
   praise sağ el fleksiyon 72°, sapma 91°; encourage 51° / 82°; explain sapma 74°; think sapma 65°; greet 48° / 66°.
   İnsan sınırı fleksiyon/ekstansiyon ±60-70°, radyal/ulnar ~20-30°: "bilek 90° kırık, avuç düz kameraya dönük"
   görüntüsü bunun sonucu.
2. **Manşetin "ayrı halka" görünümü** bilek kırılmasının sonucu: el ön kola göre 70-90° bükülünce kol ağzının
   ağzı elin yanında açıkta kalıyor ve halka elden kopuk görünüyordu. Ölçü (aşağıda, "kol ağzı"): ağız halkası
   köşelerinin en yakın bilek derisine uzaklığının bağlama pozuna göre artışı; 7b'de de 7c'de de ≤ 6 mm, yani deri
   yırtılmıyor, kopukluk bükülmeden. Ayrıca Android'in kalite seviyesi (Medium) `skinWeights: 2` idi (düzenleyici
   Ultra = sınırsız): bilekteki köşeler el + ön kol burulma yardımcısı + başparmak kemiğine ağırlıklı, üçüncü ağırlık
   telefonda düşüyordu. 7c pozlarında 2 ve 4 kemik arasındaki fark ≤ 1 mm, ama telefon artık düzenleyiciyle aynı
   deriyi çiziyor (4 kemik).
3. Çalışma anı bileşenleri (GazeController yalnız göz/baş; ArmHelperBones yalnız yardımcı kemikler; kol/el kemiğine
   yazan kod yok) ve Humanoid retarget (kol kas sınırları ±170°, açılar aynen geçer) kırılmayı **eklemiyordu**: Unity'de
   ölçülen açılar Blender'daki klip açılarıyla aynı.

### Düzeltme

- **Bilek sınırlı IK** (`build_clips.solve_arm_limited`): IK hedefli her jestte el önce bilek sınırına çekilir
  (yumuşak sınır, `clips_spec.WRIST_LIMIT`: fleksiyon 30°'den sonra 48°'e, sapma 10°'den sonra 18°'e asimptotik),
  sonra kol **avuç merkezi hedefte kalacak şekilde** yeniden çözülür (4 yineleme). El ön kolun devamı olur, temas
  noktası yerinde kalır (think: el yeniden çenede; önce sınır eli çeneden göğse indiriyordu).
- **Son güvence** (`wrist_limit`): bütün kliplerde (idle dahil) her karede iki bilek aynı yumuşak sınırla
  süzülür; idle'daki birleşik ellerde sağ bilek 28° ulnar sapma idi → 18°. Gövdeye girmeyi önleyen itme düz kol
  IK'sıyla çalışır (bilek sınırlı IK ile itme yakınsamıyordu: erkek talk_1'de 17 mm kalıyordu); itme ve bilek sınırı
  klibin sonunda üç kez dönüşümlü uygulanır, **son adım bilek sınırıdır** ve ardından çakışma gerçek ağlarla her
  karede yeniden ölçülür (iki öğretmen × 12 klip: 0 köşe). Faz 7c ilk denemesinde son adım itmeydi ve itme bileği
  yeniden kırıyordu (talk_1 sağ el, çalışma anında 5. karede 25,5° ulnar; CI'daki çalışma anı testi bunu yakaladı).
- **Burulma**: `ArmHelperBones.foreArmShare` 0,5 → 0,7. Avuç yukarı jestlerde (explain, encourage) elin kendi
  ekseni etrafındaki dönüşünün %70'i ön kolun alt ucundaki burulma kemiğine geçer (pronasyon/supinasyon gerçekte
  radiusta olur); el kemiğinin burulma kemiğine göre dönüşü ±30° içinde.
- **Android 4 kemikli deri**: `QualitySettings` Medium `skinWeights: 4` (modeller köşe başına ≤4 ağırlıkla dışa
  aktarılır; bütçe değişmedi).

### EditMode testi (çalışma anında, telefondaki gibi)

`TeacherWristRuntimeTests.AllClips_WristWithinHumanLimits_AtRuntime`: demo sahnesi oynatma kipinde, Android kalite
seviyesi, kare süresi sabit 1/30 sn; iki öğretmen × 12 klip, her klip demo düğmesindeki gibi (`PlayGesture`) baştan
sona + katmanın kapanışı (15 kare), **her karede** (Animator, GazeController, ArmHelperBones'un LateUpdate'inden sonra):
fleksiyon/ekstansiyon ≤ ±60°, radyal/ulnar ≤ ±25°, el kemiğinin ön kol burulma kemiğine göre burulması ≤ ±30°,
kol ağzı ayrılması ≤ 15 mm (ağız halkası köşelerinin en yakın bilek derisine uzaklık artışı, %90'lık değer; köşeler
Android ayarındaki kemik sayısıyla CPU'da derilenir). Ayrıca `AndroidQuality_SkinsWithFourBones`.

Sonuç (CI çalıştırması 49922903133, iki öğretmen × 12 klip × her kare, iki el; değerler en kötü kare):

| ölçü | sınır | erkek | kadın |
|---|---|---|---|
| fleksiyon / ekstansiyon | ±60° | 39,1° (talk_1 sol) | 39,5° (talk_1 sol) |
| radyal / ulnar sapma | ±25° | 17,9° | 17,7° |
| el kemiğinin burulması (ön kol burulma kemiğine göre) | ±30° | 28,2° (encourage sağ) | 27,9° (encourage sağ) |
| kol ağzı açılması (Android, 4 kemik) | 15 mm | 1,8 mm | 5,5 mm (explain sol) |

Ön kolun toplam burulması (dirsekten ele) en çok 94° (encourage, avuç yukarı); bunun %70'i alt ön koldaki burulma
kemiğinde. Günlükte her klip ve el için ayrı satır var (`[Bilek]`).

### Önce / sonra (Unity, %25/%50/%75'in en kötüsü, iki el)

| öğretmen | jest | 7b fleks | 7c fleks | 7b sapma | 7c sapma | 7b el burulması | 7c el burulması | 7b kol ağzı | 7c kol ağzı |
|---|---|---|---|---|---|---|---|---|---|
| erkek | explain | 20° | **23°** | 74° | **12°** | 14° | **24°** | 2 mm | **1 mm** |
| erkek | encourage | 51° | **34°** | 82° | **14°** | 13° | **24°** | 1 mm | **2 mm** |
| erkek | praise | 72° | **36°** | 91° | **11°** | 10° | **15°** | 0 mm | **0 mm** |
| erkek | point_board | 18° | **20°** | 8° | **13°** | 18° | **10°** | 2 mm | **1 mm** |
| erkek | think | 12° | **11°** | 65° | **13°** | 14° | **15°** | 3 mm | **2 mm** |
| erkek | greet | 48° | **35°** | 66° | **14°** | 11° | **10°** | 2 mm | **1 mm** |
| kadın | explain | 23° | **23°** | 74° | **11°** | 14° | **24°** | 6 mm | **5 mm** |
| kadın | encourage | 53° | **34°** | 81° | **14°** | 13° | **24°** | 2 mm | **3 mm** |
| kadın | praise | 73° | **36°** | 91° | **9°** | 10° | **15°** | 2 mm | **3 mm** |
| kadın | point_board | 19° | **20°** | 8° | **13°** | 18° | **10°** | 2 mm | **3 mm** |
| kadın | think | 11° | **11°** | 64° | **13°** | 14° | **14°** | 3 mm | **3 mm** |
| kadın | greet | 47° | **35°** | 66° | **15°** | 10° | **10°** | 3 mm | **3 mm** |

## B. Tahta: öğretmen tahtanın önünde

Faz 7b'de el IK hedefi tahtanın 18 cm önünde tutuluyordu (BOARD_CLEAR): kol hedefe uzanıp dimdik kalıyor, el yönü
tahtaya bükülüyordu. Faz 7c'de yaklaşım değişti:

- Tahta öğretmen düzleminin **70 cm gerisinde** (`TeacherBoard.SurfaceZ` −0,06 → −0,70; Blender `BOARD.y` 0,70).
  Yanal kapsam, yükseklik, çerçeve, masa ve kadraj kuralları Faz 7a'daki gibi.
- point_board **doğal mocap**: kaynaktaki sunma hareketi (açık avuç, dirsek hafif bükük, omuz doğal) kol ve elde
  olduğu gibi; kol/el IK'sı, kol genliğini kısma ve kol nişanı **yok** (`arm_ik`, `low_to_clasp`, BOARD_CLEAR,
  POINT_BOARD_R kaldırıldı). Yalnız gövde (18°) ve baş (56°) tahtaya döner, gözler GazeController ile tahtadaki
  noktaya bakar. (Bir ara sürümde kol genliği idle'a doğru %45'e kısılmıştı: el göğüs hizasında kalıp kol yine düz
  sopa gibi görünüyordu; kaldırıldı.)
- Bilek yalnız ortak bilek sınırından geçer (point_board'da sağ el, çalışma anında en çok fleksiyon 22°, sapma 18°).

Ölçümler (CI, Unity, çalışma anı):

- `TeacherBoardClearanceTests`, point_board, el/parmak → tahta yüzeyi: erkek **44,6 cm** (el ağı), kadın **43,6 cm**
  (sınır ≥ 5 cm); kemiklerde 45,9 / 44,5 cm, ön kolda 37,7 / 36,2 cm. Diğer klipler ≥ 85 cm.
- Kadraj (`TeacherCompositionTests`): dört ekran oranında tahta ekranın **%38–44**'ü, baş tepesi üstten %10,4–10,5,
  masa kenarı alttan %19, öğretmen yatayda 0,53–0,56 (Faz 7a kuralları); point_board'da eller kenardan ≥ 52 px içeride.
- Masa, duvar, ışık ve kamera kuralları Faz 7a'daki gibi; tahta yalnız arkaya kaydı (yanal kapsam ve yükseklik aynı).

## C. Genel

- Hiçbir klipte çalışma anı kodu kol/el kemiğine yazmaz (GazeController göz/baş/gövde, ArmHelperBones yalnız
  yardımcı kemikler). Kliplerdeki IK'nın el yönü artık bilek sınırına bağlı (A).
- Çakışma (kol→gövde, örtü→kol): Blender'da her karede (adım 1) iki öğretmen × 12 klip **0 köşe**; Unity
  `TeacherPenetrationTests` ≤ 5 mm.

## D. Kol ağzı: astar, manşet, delik testi (PR incelemesinden sonra)

### Kök neden

- **Erkek:** Faz 4'te ceket kolunun altındaki gömlek yüzleri silinmişti (`c3_finalize.drop_covered_shirt`).
  Kolun içinde ne gömlek tüpü ne astar vardı; ceket kolunun arka iç yüzü arka yüz ayıklamasıyla çizilmediği için
  kol ağzından içeri bakınca arkadaki tahta görünüyordu (explain / encourage'da sağ bilekte yeşil şerit). Kol
  ağzının dışında kalan ince gömlek halkası ceketten ayrı ağırlıklıydı; bilek dönünce havada kavis gibi duruyordu.
- **Kadın:** elbise kol ağzı (yarıçap 27 mm) ile bilek derisi (23 mm) arasında halka biçiminde boşluk vardı ve kol
  derisi kol ağzının 2 cm gerisinde bitiyordu (Faz 4: örtülü deri silindi). Eğik bakışta arka plan görünüyordu
  (Blender eşleniğinde 12 klibin hepsinde, kol ağzı başına 100–270 piksel).

### Düzeltme (`Tools/blender/sleeve_lining.py`, `sleeve_patches.py`)

- **Erkek:** kol ağzındaki havada kalan gömlek halkası silindi. Ceket kol ağzından bilek derisine içe/geriye
  giden iki bantlı huni eklendi: dışta **koyu lacivert astar** (ceket lacivertinin %55'i), içte **beyaz gömlek
  manşeti**. İç halka kol ağzının 3 cm gerisinde, derinin içinde (LOD0 4 mm, LOD1 12 mm). Ağırlıklar: dış halka =
  ceket kol ağzı köşesinin ağırlıkları (ayrılmaz), iç halka = bilek derisinin ağırlıkları (manşet bilekle ve ön
  kolla birlikte döner, deride gömülü kalır), orta halka ikisinin ortalaması. LOD1'de bantların arka yüzleri de
  var (güçlü dönüşte kendi üstüne katlanan üçgen ayıklanıp tek piksel delik bırakıyordu).
- **Kadın:** elbise kol ağzından derinin içine tek bant **koyu bordo astar** (elbise renginin %55'i); iç halka
  ağırlıkları çarpılan deri üçgeninden ağırlık merkezine göre. LOD1 bütçesi için (9.977 + 56 > 10.000) üstün yalnız
  gövde kemiklerine bağlı kısmından 40 üçgen azaltıldı (biçim korumalı; en büyük yüzey sapması 0,44 mm).
- Renkler kumaş atlasının iki öğretmende de boş bir köşesine düz yama olarak boyandı (normal düz, pürüzlülük
  kumaşınki); malzeme sayısı aynı.
- Bütçe: erkek LOD0 **24.874** / LOD1 **9.023**, kadın LOD0 **24.981** / LOD1 **9.993** üçgen; köşe başına ≤ 4 kemik.

### EditMode testi `TeacherWristSleeveTests` (çalışma anında, telefondaki bileşenlerle)

İki öğretmen; LOD0'da 12 klibin hepsi, LOD1'de 6 jest; her kare (Animator + bütün çalışma anı bileşenleri,
Android 4 kemikli deri):

| | bileğe bağlılık (kol ağzı/astar/manşet köşesi, ön kol kemiğine göre) | kol dışına taşma | kol ağzının önüne | delik |
|---|---|---|---|---|
| sınır | ≤ 30 mm | ≤ 3 mm | ≤ 5 mm | 0 piksel |
| erkek LOD0 / LOD1 | 24,9 / 24,9 mm | 0 | 0 | **0** |
| kadın LOD0 / LOD1 | 12,0 / 12,0 mm | 0,6 / 0 mm | 0 | **0** |

Delik denetimi render tabanlı: her 4. karede her bilek için kol ağzına telefon kamerası yönünden ve ±25° yandan
200 px yakın plan (sınıf/tahta/masa gizli, düz macenta arka plan), kol ağzı halkasının ekrandaki çokgeninin içinde
(kenardan 2,5 px içeride) arka plan renginde piksel sayılır: toplam 1.456 yakın planda **0**. Delik bulunursa
görüntüsü (delik pikselleri yeşil) CI günlüğüne yazılır.

Not: testin ilk sürümü arka plan rengini ayrı bir çizimin orta pikselinden okuyordu; ilk öğretmenden sonra çizim
hedefinde önceki yakın plan kaldığı için referans el derisi rengi oluyordu (kadında deri pikselleri "delik"
sayılıyor, erkek LOD1'deki gerçek 5–16 piksellik boşluk görünmüyordu). Artık piksel temizleme rengine göre
sınıflanıyor ve yakın planlarda arka plan hiç bulunamazsa test başarısız oluyor.

### Önizleme

Bilek yakın planlarında (`bilek/`, `karsilastirma/` alt sırası) masa gizli; el ve kol ağzı açık görünüyor.

## Önizlemeler

- `telefon/` — 7c, 1080×2400 tam ekran, iki öğretmen × explain / encourage / praise / point_board / think / greet ×
  %25/%50/%75 (36 görüntü).
- `bilek/` — aynı kareler için iki elin bilek yakın planı (sol: sağ el, sağ: sol el).
- `karsilastirma/` — her öğretmen ve jest için Faz 7b (üst sıra) ve Faz 7c (alt sıra) yan yana, en altta %50
  karesinin bilek yakın planları. Faz 7b kareleri aynı çalıştırmada, Faz 7b klipleri (`Assets/Tests/Faz7bReference`,
  `AnimatorOverrideController`) ve Faz 7b'nin Android deri ayarıyla (2 kemik) çizildi.
- `ozet_erkek.jpg`, `ozet_kadin.jpg` — altı jest, %50, 7b üstte 7c altta.

Üretim: `Assets/Tests/EditMode/TeacherWristPreviews.cs` (CI'da `artifacts/faz4/stills`), sayfalar PIL ile.
