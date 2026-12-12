# Öğretmen karakterleri — Blender boru hattı

İki öğretmen (`TeacherMale`, `TeacherFemale`) tamamen betikle, başsız Blender'da üretilir.
Tasarımcı aracı gerekmez; tüm varlıklar CC0 (bkz. [`docs/CREDITS.md`](../../docs/CREDITS.md)).

## Kurulum (Linux, bir kez)

```bash
curl -LO https://download.blender.org/release/Blender4.2/blender-4.2.9-linux-x64.tar.xz
```

```bash
tar xf blender-4.2.9-linux-x64.tar.xz -C /opt && ln -s /opt/blender-4.2.9-linux-x64/blender /usr/local/bin/blender
```

```bash
git clone --depth 1 https://github.com/makehumancommunity/mpfb2.git && (cd mpfb2/src && zip -qr /tmp/mpfb.zip mpfb -x '*__pycache__*')
```

```bash
blender -b --command extension install-file -r user_default -e /tmp/mpfb.zip
```

MakeHuman asset pack'lerini (<https://static.makehumancommunity.org/assets/assetpacks.html>)
MPFB kullanıcı veri klasörüne açın: `makehuman_system_assets_cc0`, `visemes02`, `faceunits01`,
`skins01_cc0`, `skins02_cc0`, `suits01_cc0`, `shirts01_cc0`, `hair01_cc0` (erkek saçı `culturalibre_hair_02`).

```bash
D=~/.config/blender/4.2/extensions/.user/user_default/mpfb/data; mkdir -p $D && for z in *.zip; do unzip -qo "$z" -d $D; done
```

```bash
pip install numpy pillow
```

```bash
apt install espeak-ng ffmpeg
```

## Üretim

```bash
Tools/blender/build_all.sh --style realistic     # varyant A "gerçekçi-yumuşak"
```

```bash
Tools/blender/build_all.sh --style stylized      # varyant B "yarı stilize"
```

```bash
Tools/blender/build_all.sh --style mid --face female_1   # C "orta" + yüz varyasyonu (faces/female_1.json)
```

```bash
PREVIEWS=choice Tools/blender/build_all.sh --style mid --face male_1 --face male_2 --face male_3
```

```bash
python3 Tools/blender/compose_previews.py --select docs/previews/C   # secim_erkek.jpg / secim_kadin.jpg
```

```bash
PREVIEWS=scarf Tools/blender/build_all.sh --style mid --face female_3 --scarf s1 --scarf s2 --scarf s3   # başörtüsü stilleri
```

```bash
python3 Tools/blender/compose_previews.py --scarf-select docs/previews/C/basortusu   # secim_basortusu.jpg
```

```bash
Tools/blender/make_speech_videos.sh --style realistic   # TTS + vizemler + render -> MP4
```

```bash
Tools/blender/make_speech_videos.sh --style mid --face female_1
```

```bash
TEACHER_PREVIEWS_DIR=docs/previews/final TEACHER_SCARF=s2 Tools/blender/make_speech_videos.sh --style mid --face female_3   # son karakter
```

```bash
blender -b Art/Variants/C/female_1/TeacherFemale/TeacherFemale.blend -P Tools/blender/check_scarf.py   # başörtüsü çakışma (sayısal)
```

```bash
Tools/blender/promote_variant.sh A               # seçilen varyantı Assets/Characters'a taşır
```

```bash
Tools/blender/promote_variant.sh C male_2 female_1   # C: seçilen erkek ve kadın yüzü
```

```bash
Tools/blender/promote_variant.sh C male_1 female_3 s2   # C + başörtüsü stili (Art/Variants/C/female_3/s2/)
```

Boy veya baş ölçüsü değiştiyse taşımadan sonra karakterin `.meta` iskeletini yenileyin (bkz. `anim/meta_skeleton.py`); kadın modeli değiştiyse kadın kliplerini de korumadan geçirip yeniden dışa aktarın (`anim/char_guard.py`, `anim/export_clips.py`, `Assets/Animations/TeacherFemale`):

```bash
blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/meta_skeleton.py -- Assets/Characters/TeacherFemale/TeacherFemale_LOD0.fbx.meta Assets/Characters/TeacherFemale/TeacherFemale_LOD1.fbx.meta
blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/char_guard.py -- <klip_dir> <kadın_klip_dir>
blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/export_clips.py -- <kadın_klip_dir> Assets/Animations/TeacherFemale
```
Varyant çıktıları (A/B dosyaları artık depoda değil; yeniden üretilebilir) `Art/Variants/<A|B>/<Ad>/` ya da `Art/Variants/C/<yüz>/<Ad>/` (FBX, Textures/, .blend)
ve `docs/previews/<A|B>/`, `docs/previews/C/<yüz>/` altına gider; Unity ve CI yalnızca `Assets/Characters`
setini görür. `Art/Variants/C/` git'e girmez (.gitignore): yüz varyasyonları yalnızca
`Tools/blender/faces/*.json` ve önizlemelerle saklanır, seçilen yüz yeniden üretilip taşınır.
`PREVIEWS=full|choice|scarf|none` önizleme kapsamını seçer (choice: yalnızca görünümler ve seçim yakın planları;
scarf: başörtüsü görünümleri, arkadan yakın plan, çene açık ve çakışma pozları).

| Varyant | Ne değişir |
|---|---|
| A gerçekçi-yumuşak | MakeHuman yüz hedefleri: yuvarlak yüz, dolgun yanak, yumuşak çene, dolgun dudak, nötrde yukarı bakan ağız köşeleri, yüksek kavisli kaş, biraz büyük göz, ağır olmayan göz kapağı; iris ×1,12 |
| B yarı stilize | A + göz bölgesi ×1,18 (göz küresi ~%19 büyük), iris ×1,25, küçük ve sade burun, baş gövdeye göre hafif büyük, cilt dokusunda ince ayrıntı %60 yumuşatılmış |
| C orta | A ile B'nin tek katsayılı karışımı: `TEACHER_STYLE_MIX` (varsayılan 0,5) tüm hedef ağırlıklarını, göz bölgesi ölçeğini (×1,09; göz küresi ~%9–10 büyük), irisi (×1,185) ve cilt yumuşatmasını (%30) A→B arasında doğrusal karıştırır |

### Başörtüsü stilleri (`scarves/*.json`)

Türkmen ýaglyk: başı ve saçı örter, ensede bağlanır; çene ve boyun açık. Üç stil (Ş1 klasik, Ş2 hafif geride,
Ş3 hacimli şal) aynı üretici (`headscarf.py`) ve aynı dokuyla, yalnızca parametreleri farklı; ayrıntı
[`scarves/README.md`](scarves/README.md). `--scarf <id>` verilince kadın çıktıları
`Art/Variants/C/<yüz>/<stil>/` ve `docs/previews/C/basortusu/<stil>/` altına gider; verilmezse varsayılan
stil (`teacher_spec.DEFAULT_SCARF`) eski yollara üretilir. Ş2'de görünen ön saç (`Hair`, Cards materyali, alfa kesimli,
prosedürel doku) iki parçadır: deriden üretilen ince saç kabuğu (taranma yönünde teller; saç çizgisinin 0–9 mm altına
seyrelen ince tüyler: yumuşak saç çizgisi) ve üstünde saç çizgisi boyunca dizilmiş tutam kartları (iki kat, 16 üçgen/kart;
üst kat yalnızca LOD0: yüz özniteliği `lod0_only`). Kartlar taranma yönünde (`teacher_spec.HAIR_FLOW`) başa yaslanır ve
başörtüsü kenarının altına girer; kumaşın iç yüzeyinin altında kalmaları B aşamasının sonunda zorlanır.
Örtülü stillerde kadında saç nesnesi yoktur.

### Yüz varyasyonları (`faces/*.json`, yalnızca C)

Her dosya bir karakterin bir yüzüdür: `macro` (yaş, kilo, kas, boy, oran, köken karışımı
Avrupa/Asya/Afrika), `targets` (MakeHuman yüz hedefleri; aynı ad stil hedefini ezer), `skin.source`
(MakeHuman cilt), `hair`/`eyebrows`/`eyelashes` (varlık dosyaları) ve `look`: hedef cilt tonu
(albedo, yüz ortancası bu renge çekilir), allık, sakal gölgesi (erkek), yaş çizgileri (burun-dudak,
göz altı), iris/kaş/saç rengi, kaş yoğunluğu (`brow_density`). `summary` seçim görselinde etiketin altında görünür.

| Aşama | Betik | Ne yapar |
|---|---|---|
| A | `build_a_assemble.py` | MPFB taban mesh (makrolar + varyantın yüz hedefleri), `mixamo_unity` rig, cilt/göz/kaş/kirpik/diş/dil, saç, kıyafet. 15 vizem ve 13 mimik faceunits01 ARKit birimlerinin ayarlı karışımlarıdır (tarifler `teacher_spec.py`); vizemler sol-sağ simetrik, mimikler aynalı çift (Right = Left'in aynası). "Dil yukarı" şekli dil yardımcısı döndürülerek üretilir; alt diş sırası 2 mm aşağı. Diş, dil, kaş, kirpik her şekil için MHCLO formülüyle yeniden oturtulur. |
| B | `build_b_geometry.py` (+ `drape.py`) | Yardımcı geometri ve kıyafet altındaki deri silinir; belden düzlemle kesilir, kesit kapatılır; başörtüsü (stil `scarves/<id>.json`), gerekirse ön saç kabuğu ve küpeler (`headscarf.py`); baş mesh'i ayrılır (şekiller yalnızca `Head`'de); ağız içi/kaş/kirpik başa katılır; gözler ayrı küre, göz kemiğine %100 bağlı ve kemik başı göz merkezinde; 8 kemik çıkarılır, 5 başörtüsü kemiği eklenir; köşe başına ≤4 ağırlık. Faz 4 (`drape.py`): kadın elbisesi bol ve A-kesim (gövdeden asılır, etek kıvrımlı, etek ucu yumuşatılmış), kollar hafif bol. |
| C1 | `c1_export_tris.py` | Doku üretimi için üçgen verisi (UV, 3B konum). |
| C2 | `textures.py` | Atlas dokular (BaseColor, Normal, MetallicSmoothness) ve prosedürel Türkmen motifleri. Faz 4: elbisede dirsek/koltuk altı/gövde kıvrımları ve kadife ezilmesi; cekette yaka, cep ve dikiş oyukları + dimi normal haritası; erkekte simetrik saç çizgisi. Faz 4c: erkek saç kabuğunun açık kenarlarında (tepe/arka pul kartlar, ense) alfa UV'de 22 px boyunca yumuşakça sıfıra iner (`feather_open_borders`, `teacher_spec.HAIR_EDGE_FEATHER_PX`). Faz 4d: erkek alın çizgisi alfası yalnız 3B konumun düzgün fonksiyonu (20 mm geçiş, piksel gürültüsü yok, geçiş bandında tel kontrastı bulanık renge karışır; `teacher_spec.HAIRLINE_SOFT`); alın çizgisinin altındaki ağ sınırı kenarları açık kenar yumuşatmasından muaf. Faz 4d (kadın): yan dişler ağız ortasından yanlara koyulaşır (`teeth_shade`, `TEETH_SHADE`; gülümsemede dudak köşesinden parlak diş görünmesin), dudak parlaklığı düşük (`LIP_GLOSS`). Faz 4e (kadın): başörtüsü altındaki ön saç kabuğunun (`haircap_part`) alın çizgisi de yumuşak alfa geçişi: alfa saç çizgisinden geriye uzaklığın düzgün fonksiyonu (12 mm geçiş, ~3 cm periyotlu ±0,8 mm dalga; `HAIRLINE_SOFT["female"]`), çizginin altına inen alfa kesimli kısa teller kaldırıldı (yalnız opak bölgede renk), geçiş bandında tel kontrastı bulanık renge karışır. |
| B2 | `b2_rest_pose.py` | (Faz 4) Doğal dinlenme pozu: kollar gövdeye yakın, dirsek hafif bükük, omuzlar aşağı-geri. Ağlar bu pozda yeniden bağlanır (A-pozdaki omuz şişmesi ve bağlama gerilmesi kalkar); A-poz kemikleri iskelette `apose_rest` olarak saklanır. Unity Humanoid referansı (karakter `.meta`) A-poz kalır, klipler A-poz iskelette üretilir (`anim/apose.py`). |
| C3 | `c3_finalize.py` | Atlas UV + materyaller, LOD1 (şekiller LOD0'dan aktarılır), FBX ve kaynak `.blend`. Faz 4: kadında nötr yüze hafif kaş kaldırma pişirilir (`NEUTRAL_BAKE`, sert bakış yumuşar); Faz 4d: kadında pişmiş gülümseme 0,40 (0,55 yarım profilde sırıtma gibiydi), erkekte ceket kolunun altında kalan gömlek yüzleri silinir (`COVERED_SHIRT`; pozda kolda beyaz üçgen taşıyordu). |
| C3 | `arm_helpers.py` | (Faz 4b) Kol yardımcı (twist) kemikleri: taraf başına `ArmTwist` (omuz altı, kolun bükümünün yarısı) ve `ForeArmTwist` (ön kol ortası, bilek bükümünün yarısı); omuz/üst kol ve ön kol ağırlıkları bu kemiklere yayılır (kol kalkınca ceket omzu kabarmaz, ön kol burulup kırılmaz). 61 → 65 kemik. Unity'de `ArmHelperBones.cs` aynı kuralı uygular. |
| Önizleme | `previews.py`, `compose_previews.py` | `docs/previews/<A|B>/*.png`, `docs/previews/compare_*.png` |
| Video | `make_speech_videos.sh`, `speech_video.py`, `../visemes/` | espeak-ng TTS → fonem zamanları → vizemler (Unity'deki VisemeTimeline ile aynı zamanlama) + dinlenme gülümsemesi + göz kırpma → 720p H.264 |

Ayarlar ve adlar tek yerde: `teacher_spec.py` (adlar `Assets/Scripts/Teacher/TeacherNames.cs` ile birebir).
Yeni Unity dosyalarına `.meta`: `python3 Tools/blender/make_metas.py`.

## Çıktılar

- `Assets/Characters/<Ad>/<Ad>_LOD0.fbx`, `<Ad>_LOD1.fbx` — iki dosyada aynı nesne adları:
  `Armature`, `Head`, `Body`, `Eyes`, `Outfit`, `Hair` (erkek; kadında yalnızca ön saç görünen stilde) /
  `Headscarf` + `Earrings` (kadın).
- `Assets/Characters/<Ad>/Textures/<Ad>_<LOD>_<Materyal>_{BaseColor,Normal,MetallicSmoothness}.png`
- `Art/Characters/<Ad>/<Ad>.blend` — kaynak (iki LOD koleksiyonu, iskelet, şekiller), `<Ad>_report.json`.

FBX: 1 birim = 1 m, Y yukarı, karakter +Z'ye bakar, A-pozu. Unity içe aktarma ayarlarını
`Assets/Scripts/Editor/TeacherModelPostprocessor.cs` koyar; kılavuz uyumunu
`Assets/Tests/EditMode/TeacherModelTests.cs` denetler.

## Jest klipleri (Faz 2)

12 klip (`docs/kilavuz.md` bölüm 6) erkek öğretmenin iskeletinde üretilir ve Humanoid ile iki öğretmene de
uyar. Kaynak: Microsoft Rocketbox animasyonları (MIT, bkz. `docs/CREDITS.md`); Mixamo kullanılmaz.

```bash
git clone --filter=blob:none --sparse https://github.com/microsoft/Microsoft-Rocketbox /opt/dl/rb
```

```bash
git -C /opt/dl/rb sparse-checkout set Assets/Animations/all_animations_max_motextr_static
```

```bash
apt install xvfb libegl1 libegl-mesa0
```

```bash
Tools/blender/anim/build_anim.sh /opt/dl/rb/Assets/Animations/all_animations_max_motextr_static
```

| Betik | Görev |
|---|---|
| `anim/retarget.py` | Rocketbox Bip01 → Mixamo iskeleti; kemik başına dünya uzayında kalibrasyonlu yön eşleme, pelvis sabit |
| `anim/clips_spec.py` | 12 klibin tarifi: mocap bölümleri (kaynak kareleri, baş kısma) ve elle anahtarlanan pozlar (avuç merkezi hedefleri, avuç/parmak yönü, dirsek yönü, omurga/boyun açıları, gülümseme). Faz 4c: `GAZE_LIFT` başın aşağı eğimini sınırlar (öğrenciyle göz teması; `build_clips.gaze_lift`, `BAKIŞ` raporu). Faz 4d: kol anahtarlarında `SIDE` ("side") = gövde yanında sarkan kol; tek elli jestlerde (greet, encourage, point_board, praise) boşta kalan el yana iner (`arm_keys`, `arm_ik`); uzanan el Rocketbox rahat el pozu (`REACH_FINGERS`). Faz 4e: talk_2 dinlenmedeki gibi birleşik ellerle (`hands=CLASP`; karın önünde avuç yukarı tepsi eli yok); `PALM_GUARD` (avuç koruması sınırı 52°, ayrık el ölçütü 10 cm) ve `PALM_NF` (iki öğretmenin avuç normali, eklem çerçevesinde) |
| `anim/apose.py` | (Faz 4) Doğal dinlenme pozu ↔ A-poz köprüsü: klipler A-poz iskelette üretilir ve dışa aktarılır |
| `anim/build_clips.py` | Klipleri üretir (Faz 4: mocap zaman bükme, ease in/out, kemik başına gecikme ile örtüşen hareket, duruş ve mikro hareket katmanı, eller önde birleşik bekleme, gövde yatıklığı düzeltmesi): yeniden örnekleme, IK (iki kemik, bilek bükümünün yarısı ön kola), idle'dan nefes katmanı, uçlarda idle'a kesin bağlama; **kadraja sığdırma** (eller iki pencerede de içeride) ve **gövdeye girmeme** (LOD0 gövde vekiline göre ön kol/el itilir), kadraj raporu. Faz 4d: `side_arm_spec` (Rocketbox idle kolu + duruş), `low_to_clasp` alçaktaki eli diğer el de alçaktaysa birleşik ele, değilse yana sarkan kola karıştırır ("garson tepsisi" yok). Faz 4e: `palm_guard` — karın hizasında, öbür elden ayrı (avuç merkezleri > 10 cm; birleşik eller muaf) ve avuç normali yataydan 52°'den fazla yukarı bakan el, ön kol kendi ekseni çevresinde içe çevrilerek düzeltilir (yarısı ön kol, yarısı el; zamanda genişletilip yumuşatılır), klip başına `AVUÇ` raporu |
| `anim/mesh_pen.py` | (Faz 4b) Gerçek ağlarla kol-gövde içe geçmesi: iki öğretmenin `.blend`'i (LOD0 Body/Outfit/Headscarf, kol yardımcı kemikleri dahil) sahneye kopyalanır, klip karesi iki iskelete uygulanır; ön kol/el köşelerinin en yakın dışa bakan gövde yüzeyine (ara değerli köşe normali, Unity `TeacherPenetrationTests` ile aynı ölçü) işaretli uzaklığı. `build_clips` itmesi vekil ile bunun büyüğünü kullanır ve klip başına `İÇE GEÇME` raporu yazar (`PEN_MESH=0`: yalnız vekil) |
| `anim/palm_normals.py` | (Faz 4e) Avuç normalini ölçer: bağlama pozunda el ağının (el kemiğine ağırlığı > 0,9 köşeler) en ince ekseni, işareti avuç içine (parmak kıvrımı), elin eklem çerçevesinde (f: bilek→orta parmak kökü, a: serçe→işaret kökü, u = f×a). Çıktı `clips_spec.PALM_NF`; bir kez ölçülür ve tanım olarak sabittir (en ince eksen köşe kümesine duyarlı), Unity `TeacherPalmTests` aynı sayıları kullanır (u işareti ters) |
| `anim/human_limits.py` | (Faz 4b) Humanoid kol kas sınırları: omuz, üst kol, ön kol ve el için karakter ve klip `.meta`'larında aynı geniş aralık (±170°, merkez 0). Varsayılan aralıklar (ör. Arm Front-Back ±100°, Hand In-Out ±40°) üst kol göğsün önünden karşıya geçince Unity'de dirseği 5-15 cm kırpıyor, kol gövdeye giriyordu. `export_clips.py` klip `.meta`'larına uygular; karakter `.meta`'ları için `python3 human_limits.py Assets/Characters/Teacher*/Teacher*_LOD*.fbx.meta` |
| `anim/tpose_meta.py` | (Faz 4b) Humanoid avatar açıklamasında (karakter ve klip `.meta`'ları) üst kol, ön kol ve el T-poza hizalanır. Açıklama A-pozdayken (kollar aşağıda, dirsek 45° bükük) Unity üst kolun öne salınımını büküm olarak okuyor, dirseği 5-15 cm geride/içeride oynatıyordu; T-pozla Humanoid poz, Generic (kemik dönüşleri birebir) ile 1-3 mm içinde aynı. `export_clips.py` klip `.meta`'larına uygular; karakterler için `python3 tpose_meta.py Assets/Characters/Teacher*/Teacher*_LOD*.fbx.meta` (tekrar uygulamak bir şey değiştirmez) |
| `anim/meta_skeleton.py` | (Faz 5c) Karakter `.meta`'sındaki Humanoid iskelet açıklamasının kemik konum/dönüşlerini yeni modelden yazar (A-poz, `unity_skeleton.compute`, ardından `tpose_meta.patch`); GUID, human listesi ve diğer satırlar değişmez. `promote_variant.sh` `.meta`'ları koruduğu için **boy veya baş ölçüsü değişince** çalıştırılmalı, yoksa Unity kemikleri eski boyda tutar (Faz 5c: kadında kalça 9,7 cm yüksek, gözler 7 mm önde). `blender -b Art/Characters/<Ad>/<Ad>.blend -P Tools/blender/anim/meta_skeleton.py -- Assets/Characters/<Ad>/<Ad>_LOD0.fbx.meta Assets/Characters/<Ad>/<Ad>_LOD1.fbx.meta`; Unity `TeacherModelTests.AvatarSkeletonMatchesModelBones` farkı 1 mm ile sınırlar. `--ref` (kol açıklaması başka öğretmene göre) denendi, kullanılmıyor: kadın kendi klip setiyle oynatır (`export_clips.py`) |
| `anim/framing.py` | Kadraj tanımı (göz hizası, 27°, telefon 1:1,85 / tablet 3:4; uzaklık pencereye göre) — Unity'de `TeacherFraming.cs` |
| `anim/check_clips.py` | LOD0 ağlarıyla çakışma raporu: ön kol/el → gövde (kravat dahil), başörtüsü → kol |
| `anim/export_clips.py` | `Assets/Animations/Teacher/<klip>.fbx` + `.meta` (Humanoid eşlemesi `unity_skeleton.py`), `Art/Animations/clips_report.json`. Faz 5c: kadın için aynı klipler kadın iskeletiyle `Assets/Animations/TeacherFemale/` altına (`blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/export_clips.py -- <klip_dir> Assets/Animations/TeacherFemale`; rapor `clips_report_TeacherFemale.json`). Unity'de kadın `TeacherFemale.overrideController` ile oynatır |
| `anim/char_guard.py` | (Faz 5c) Kadın klip seti için, dışa aktarmadan önce kadının kendi ağlarıyla koruma: (1) avuç "tepsi" koruması kadının avuç normaliyle (`palm_guard` kuralı, ayrık ölçütü testten sıkı), (2) Unity Humanoid'in ön kol/el bükümünü `foreArmTwist` payıyla yeniden dağıtmasına karşı içe geçme zarfı (k = 0 / 0,5 / 1), 1,5 mm'yi aşarsa üst kol omuz çevresinde dışarı döner. `blender -b Art/Characters/TeacherFemale/TeacherFemale.blend -P Tools/blender/anim/char_guard.py -- <klip_dir> <çıktı_dir> [klip ...]`; satırlar `KORUMA ...` |
| `anim/preview_clips.py`, `anim/compose_faz2.py` | EEVEE önizleme kareleri → `docs/previews/faz2` kontak sayfası ve videolar |
| `unity_skeleton.py` | Unity'nin yazdığı `humanDescription` (human + skeleton) ile birebir aynı listeyi Blender iskeletinden hesaplar |

Koordinatlar (Blender): karakter -Y'ye bakar, +X karakterin solu = izleyicinin sağı; tahta izleyiciye göre
solda (-X). Klip tarifleri değişince `build_anim.sh` yeniden çalıştırılır; Unity klip ayarlarını (ad, döngü,
kök kilidi) `TeacherModelPostprocessor.OnPreprocessAnimation` verir.
