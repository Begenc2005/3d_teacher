# Umman Mekdep — 3D Öğretmen

Umman Mekdep mobil eğitim uygulamasının 3D öğretmen modülü (Unity 6.3 LTS, URP, Android).

Sunucu video göndermez. Telefona tek bir JSON paketi gelir: ses dosyası, zamanlı vizem listesi,
jest ve bakış işaretleri. Telefon sesi çalar ve aynı anda modelin blendshape'lerini ve animasyon
kliplerini sürer.

```json
{"audio":"reply_0412.ogg",
 "visemes":[{"t":0.00,"v":"sil"},{"t":0.08,"v":"SS"},{"t":0.15,"v":"aa"}],
 "gestures":[{"t":0.0,"g":"greet"},{"t":2.4,"g":"point_board"}],
 "gaze":[{"t":2.3,"to":"board"},{"t":4.0,"to":"student"}]}
```

Tüm adlar ve teknik sınırlar için referans: [docs/kilavuz.md](docs/kilavuz.md).
Koddaki adların tek kaynağı: [`TeacherNames.cs`](Assets/Scripts/Teacher/TeacherNames.cs).

## Yapı

| Dosya | Görev |
|---|---|
| `Assets/Scripts/Teacher/TeacherNames.cs` | 15 vizem, 13 ARKit mimiği, 12 klip, bakış hedefleri, göz kemiği adları |
| `PacketParser.cs`, `TeacherPacket.cs` | JSON paketini okur, doğrular, zamana göre sıralar. Asla istisna fırlatmaz |
| `VisemeTimeline.cs` | Saf zamanlama mantığı: verilen zamandaki 15 vizem ağırlığı (testlenebilir) |
| `VisemeDriver.cs` | `AudioSource.time`'a göre `viseme_*` blendshape'lerini sürer (LateUpdate) |
| `BlinkController.cs` | `eyeBlinkLeft/Right` ile 2–6 sn rastgele aralıklı, ara sıra çift göz kırpma |
| `GazeController.cs` | Göz kemiklerini `student` (kameraya) / `board` (izleyiciye göre sol, biraz aşağı) yönüne, en fazla 25° döndürür |
| `GestureController.cs` | Animator durumlarını adıyla tetikler: taban `idle_breathe`, konuşurken `talk_1/2/3` döngüsü, tek seferlik jestler |
| `TeacherPacketPlayer.cs` | Paketi uçtan uca oynatır: ses + vizemler + jest/bakış işaretleri |
| `CueCursor.cs` | Jest/bakış işaretlerini ses zamanına göre bir kez tetikleyen imleç |
| `TeacherRigCheck.cs` | Bir modelin kılavuz adlarına uyup uymadığını raporlar (Editor menüsü ile) |
| `TeacherDemo.cs` | Model/sunucu olmadan örnek paketi oynatan demo |
| `TeacherFraming.cs` | Öğretmen kamerası: göz hizası, 27° (≈50 mm); pencerenin en/boy oranına göre uzaklığı ayarlar (telefon 1:1,85 → baş-omuz-göğüs-eller, tablet 3:4 → bele kadar) |
| `FaceMood.cs`, `FaceMoodController.cs` | Sıcak dinlenme yüzü (gülümseme %18, göz kısma %7) ve jestlere göre mimik: greet/praise gülümseme, listen kaş, think dudak bastırma, encourage yumuşak gülümseme; konuşurken gülümseme kısılır |
| `Assets/Scripts/Editor/` | URP + Android ayarları, demo sahnesi, GameCI derleme metodu, model/klip içe aktarma (`TeacherModelPostprocessor`), Animator Controller ve demo modeli (`TeacherAnimationSetup`) |
| `Assets/Tests/EditMode/` | PacketParser, vizem zamanlaması, adlar, bakış matematiği, modeller, klipler/controller/sahne testleri; CI'da URP ekran görüntüleri |

### Vizem zamanlaması

- Paket kodu `"aa"` → blendshape `viseme_aa`. Bilinmeyen kod `sil` olur (zamanlama bozulmaz),
  yalnızca harf büyüklüğü farklı kod (`"AA"`) düzeltilir; her ikisi de uyarı üretir.
- Her vizem bir sonraki işarete kadar sürer. Komşu vizemler sınır zamanı etrafında smoothstep ile
  çapraz geçer (varsayılan 80 ms; kısa vizemlerde süreye göre daralır). Sınırda tam %50/%50.
- Tepe ağırlığı süreye göre %60–90: hızlı konuşmadaki kısa vizemler az, uzunlar çok açılır.
- `audioLatency` alanı Android ses çıkış gecikmesini telafi eder (varsayılan 0).

### Animator yapısı (`Assets/Animations/Teacher/Teacher.controller`)

- `Base Layer`: varsayılan durum `idle_breathe` (döngü).
- `Gestures` katmanı (Override, üst gövde maskesi `TeacherUpperBody.mask`: kök ve bacaklar taban katmandan):
  `talk_1`, `talk_2`, `talk_3`, `listen`, `greet`, `point_board`, `explain`, `think`, `nod`, `praise`, `encourage`
  ve boş varsayılan `None`. Durum adları = klip adları. Geçiş yok; `GestureController` CrossFade ve katman
  ağırlığını kendisi yönetir.
- Controller ve demo sahnesindeki model **Umman Mekdep > Jestler: Animator Controller ve Demo Sahnesi**
  menüsüyle (ve Proje Kurulumu ile) üretilir; depodakiler CI'da aynı kodla üretildi.

### Jest klipleri (Faz 2)

| Dosya | İçerik |
|---|---|
| `Assets/Animations/Teacher/<klip>.fbx` | Kılavuzdaki 12 klip, adları birebir; 30 fps, Humanoid, idle pozunda başlayıp biter, pelvis sabit. İki öğretmene de aynı set |
| `Assets/Animations/Teacher/*.fbx.meta` | Açık Mixamo → Humanoid eşlemesi ve iskelet: ilk içe aktarmada da doğru avatar (eski "LeftUpperLeg not found" hatası yok). `preserveHierarchy` açık: yalnız iskelet içeren FBX'te kök `Armature` katlanmaz (katlanırsa poz yatık ve 100 kat ölçekli çıkar) |
| `Assets/Animations/Teacher/Teacher.controller`, `TeacherUpperBody.mask` | GestureController yapısı: taban katman `idle_breathe`, `Gestures` katmanı (üst gövde maskesi) 11 jest + boş `None` |
| `Tools/blender/anim/` | Rocketbox (MIT) retarget + elle IK klipleri, kadraj/çakışma denetimi, FBX dışa aktarma, önizleme ([README](Tools/blender/README.md#jest-klipleri-faz-2)) |
| `docs/previews/faz2/` | Blender önizlemesi: kontak sayfası (iki öğretmen, telefon/tablet pencereleri), klip başına MP4, birleşik video |
| `docs/previews/faz2/unity_kontak.jpg`, `unity/` | CI'daki Unity'den (URP, TeacherDemo sahnesi, TeacherFraming) iki öğretmen × 4 poz × telefon/tablet |

- `idle_breathe`, `talk_1..3`, `listen` (Rocketbox hareket yakalama) ve `greet` (sağ el göğse + baş eğme),
  `point_board` (gövde izleyiciye göre sola döner, açık avuç tahtayı gösterir; parmakla işaret yok), `explain`
  (açık avuçlar), `think` (el çenenin önünde, parmak uçları çenede, ağız açık; bakış yukarı-yana), `nod`, `praise` (açık avuçla onay + baş sallama +
  gülümseme), `encourage` (öne eğilme, avuçlar aşağı yatıştırıcı jest).
- Yüz kanallarına dokunulmaz; yalnız `greet` ve `praise` `Head` üzerinde `mouthSmileLeft/Right` eğrisi taşır.
- Eller iki pencerede de kadrajda kalır; ön kol/el gövdeye girmez, başörtüsü uçları kollara değmez
  (sayısal denetim: `check_clips.py`).

### Seçilen görünüm (Faz 1)

C "orta" stil, **Erkek 1** (`male_1`) ve **Kadın 3** (`female_3`) + başörtüsü **Ş2** (`s2`), tek komutla
üretilip taşınır:
`Tools/blender/build_all.sh --style mid --face male_1` · `--face female_3 --scarf s2` ·
`Tools/blender/promote_variant.sh C male_1 female_3 s2`.
Son önizlemeler ve konuşma videoları: `docs/previews/final/`. Eski A/B varyantlarının dosyaları depodan
kaldırıldı (git geçmişinde duruyor); önizlemeleri `docs/previews/A`, `B`, `C` altında.
Fonem → vizem eşlemesi (sunucu için): [`Tools/visemes`](Tools/visemes/README.md).

### Öğretmen modelleri (Faz 1)

| Dosya | İçerik |
|---|---|
| `Assets/Characters/TeacherMale/TeacherMale_LOD0.fbx`, `_LOD1.fbx` | Erkek öğretmen: lacivert takım, beyaz gömlek, Türkmen göl motifli bordo kravat |
| `Assets/Characters/TeacherFemale/TeacherFemale_LOD0.fbx`, `_LOD1.fbx` | Kadın öğretmen: nakışlı bordo kadife elbise, arkadan bağlı motifli başörtüsü, gümüş küpe |
| `Assets/Characters/*/Textures/` | URP Lit dokuları: `<Ad>_<LOD>_<Mat>_{BaseColor,Normal,MetallicSmoothness}.png` |
| `Art/Characters/*/*.blend` | Kaynak dosyalar (iki LOD, iskelet, şekiller) |
| `Tools/blender/` | Modelleri baştan üreten başsız Blender boru hattı ([README](Tools/blender/README.md)) |
| `docs/previews/` | Önizlemeler: önden/yarım profil/yandan, vizem ve mimik ızgaraları, baş dönme ve bakış testleri |
| `docs/CREDITS.md` | Kullanılan tüm varlıklar ve lisansları (hepsi CC0) |

- İki öğretmende aynı iskelet (61 kemik, Mixamo adları, Humanoid) ve aynı nesne/şekil adları.
- 28 yüz şekli (15 vizem + 13 mimik) yalnızca `Head` mesh'inde; dişler, dil, kaş ve kirpik şekillerle birlikte hareket eder.
- LOD0 ≤25.000 üçgen / 4 materyal / 2048 doku; LOD1 ≤10.000 üçgen / 3 materyal / 1024 doku.
- İçe aktarma ayarları `TeacherModelPostprocessor`; kılavuz uyumu `TeacherModelTests` (EditMode, CI'da).

### Görünüm, telefon demosu ve ses (Faz 3)

| Dosya | İçerik |
|---|---|
| `Assets/Shaders/TeacherSkin.shader`, `TeacherSkinForward.hlsl` | Cilt + göz + ağız içi için ucuz URP gölgelendiricisi (tek geçiş, 3 doku): wrap aydınlatma, gölge sınırında kırmızımsı saçılma, sıcak kenar ışığı, doygunluk ayarı; gözde kamera yönlü kornea parıltısı, kırık beyaz sklera ve üst kapak gölgesi; diş/dil karartma. Bölgeler atlas UV dikdörtgenleriyle (`_SkinRect`, `_EyeRect`, `_SilverRect`) seçilir; kumaş URP/Lit |
| `Assets/Shaders/TeacherHair.shader` | Saç/kaş/kirpik kartları: URP Lit aydınlatması, iki geçiş (alfa ≥ 0,85 çekirdek derinlik yazar, yumuşak kenar karışımla); tırtıklı saç çizgisi ve kaş/kirpik noktaları yok |
| `Assets/Scripts/Editor/TeacherLook.cs` | Görünüm değerlerinin tek yeri: materyal parametreleri, URP (HDR 32 bit, yumuşak gölge, tek kaskad, son işlem verisi), sahne ışıkları (ana yumuşak gölgeli + dolgu + arka ışık) |
| `Assets/Scripts/Demo/TeacherStudioLook.cs` | Kamerada: üç renkli ortam SH'si (pişirme gerekmez), 32 px yansıma küpü (yumuşak kutu ışığı), Neutral tonemapping + hafif renk ayarı (Volume), kamerada son işlem |
| `Assets/Scripts/Demo/TeacherPhoneDemo.cs` | APK'daki demo: dikey kadraj (öğretmen sağ üstte ~1:1,85, solda boş tahta), Erkek/Kadın, LOD0/LOD1, örnek cümle (TK + RU paketleri ses + vizem + jest + bakış), 12 jest düğmesi, hedef 30/60 FPS, FPS sayacı |
| `Assets/Scripts/Teacher/TeacherRigBuilder.cs` | Çalışırken modelden tam öğretmen kurar (öğretmen/LOD değiştirme) |
| `Assets/Scripts/Teacher/TeacherAudioLoader.cs` | Paketteki `audio` → `AudioClip`: StreamingAssets (Android'de `jar:` yolu) veya URL (`baseUrl`), UnityWebRequest, .ogg/.wav/.mp3, önbellek. `TeacherPacketPlayer.LoadAndPlay(json, baseUrl)` / `LoadAndPlayFile(yol)` |
| `Assets/StreamingAssets/TeacherPackets/` | Kılavuz test cümleleri: `salam_tk` ve `privet_ru` (.json + .ogg; `Tools/visemes/make_unity_packets.py`, espeak-ng) |
| `docs/previews/faz3/` | Blender önizlemesi ile Unity yakın planlarının karşılaştırması (`compare_*.jpg`: Blender / Unity önce / Unity sonra; `Tools/ci/compose_faz3.py`), telefon demosunun CI'daki ekranı (`telefon_demo.jpg`, 1080x2340'ın yarısı) |
| `*.fbx.meta` (karakterler) | Normaller FBX'ten (eski "blendshape'li mesh'te yeniden hesapla" kapalı): göz/ağız/burun çevresindeki açık lekeler bundandı |
| `docs/telefon_testi.md` | APK'yı indirme, telefona kurma ve 30 FPS testi (adım adım) |

### Doğal duruş, mocap jestler, kıyafet ve yüz (Faz 4)

| Dosya | İçerik |
|---|---|
| `Tools/blender/b2_rest_pose.py`, `anim/apose.py` | Doğal dinlenme pozu (kollar gövdeye yakın, omuzlar aşağı-geri); ağlar bu pozda yeniden bağlandı: A-pozdaki omuz şişmesi yok. Humanoid referansı A-poz kalır |
| `Tools/blender/anim/` | Jestlerin çoğu Rocketbox mocap'inden (MIT): ease in/out, örtüşen hareket (kemik başına gecikme), baş ve gövde jesti izler, ağırlık aktarımı, nefes; idle'da eller önde birleşik ve katmanlı mikro hareket |
| `Assets/Scripts/Teacher/GestureController.cs` | Geçiş 0,3 sn, jest katmanı smoothstep eğrisiyle 0,35 sn |
| `Tools/blender/drape.py`, `textures.py` | Kadın: bol, A-kesim, kıvrımlı kadife elbise; erkek: yaka, cep, dikiş ve dimi normal detayı; simetrik saç çizgisi |
| `Tools/blender/faces/female_3.json`, `FaceMood` | Daha yumuşak kaşlar, gevşek kapaklar, biraz daha belirgin dinlenme gülümsemesi |
| `Assets/Tests/EditMode/TeacherFaz4Previews.cs` | CI kalite kapısı: telefon kadrajında dinlenme pozu (önden, yarım profil), jest başına 3 kare, 30 sn video (örnek cümle + bütün jestler) |
| `docs/previews/faz4/` | `compare_faz3_faz4.jpg` (önce/sonra), `rest_*.jpg`, `gestures_*.jpg`, `faz4_video.mp4` (30 sn, iki öğretmen yan yana), `degerlendirme.md` (dürüst değerlendirme) |

### Eksik model/klipler

Modeller, klipler ve Animator Controller var. Bütün bileşenler eksik blendshape, kemik, Animator veya durumda çökmez:
bir kez uyarı loglar ve o parçayı atlar. Model geldiğinde sahnede seçip
**Umman Mekdep > Seçili Öğretmeni Doğrula** menüsüyle eksik vizem/mimik/kemik/klipleri listeleyin.

## Kurulum

1. Unity Hub ile **6000.3.29f1** (Unity 6.3 LTS) + Android Build Support kurun. Git LFS kurulu olsun.
2. Projeyi açın, **Umman Mekdep > Proje Kurulumu (URP + Android + Demo Sahne)** menüsünü bir kez çalıştırın.
   URP varlığı (`Assets/Settings`), Android ayarları (IL2CPP, ARM64, Linear, dikey) ve
   `Assets/Scenes/TeacherDemo.unity` oluşur. Çıkan dosyaları commit edin.
3. `TeacherDemo` sahnesini açıp Play'e basın: erkek öğretmen örnek paketi (ses + vizem + greet/point_board +
   bakış) 6 sn'de bir oynatır. Kadın öğretmen için `Teacher` altındaki modeli `TeacherFemale_LOD0` ile değiştirip
   Animator'a `Teacher.controller` verin (ya da `TeacherAnimationSetup.SwapDemoModel`).

## CI (GitHub Actions + GameCI)

`.github/workflows/unity-ci.yml`:

- Her push'ta **EditMode testleri** (`game-ci/unity-test-runner@v4`), sonuçlar check run ve artefakt olarak.
  `Render_DemoScreenshots` testi demo sahnesinden iki öğretmenin URP ekran görüntülerini (telefon ve tablet
  oranı, birkaç jest pozu) `artifacts/renders/` altına yazar; `editmode-test-results` artefaktında. Aynı
  görüntüler ve kurulumun ürettiği controller/maske/sahne günlüğe de base64 yazılır (`@@B64` satırları):
  artefakt indirilemeyen ortamda `python3 Tools/ci/extract_log_files.py ci.log çıktı/` ile geri kurulur.
  `Clip_PosesBothTeachersUpright` her klibin iki öğretmeni de dik tuttuğunu (kalça, baş, eller) denetler.
  `TeacherFaz4Previews` telefon kadrajında sabit kareler ve 30 sn'lik video karelerini `artifacts/faz4` altına
  yazar; sonraki adım kareleri ffmpeg ile MP4 yapar ve MP4 ile kareleri günlüğe base64 yazar
  (`Tools/ci/compose_faz4.py` önce/sonra ve kontak sayfalarını üretir).
- `main` dalına push'ta ayrıca **Android APK** (`game-ci/unity-builder@v4`,
  `UmmanMekdep.Teacher.Editor.AndroidBuild.Build`; IL2CPP, ARM64, URP, debug imzalı). Başka dalda derlemek için
  commit mesajına `[android]` yazın ya da Actions > Unity CI > Run workflow > `build_android`.
  APK `UmmanMekdep-Android` artefaktıdır (1 gün); telefona kurulum: [docs/telefon_testi.md](docs/telefon_testi.md).
  Not: CI'nın LFS önbellek anahtarı için ürettiği `.lfs-assets-id` `.gitignore`'dadır; izlenmezse
  unity-builder "Branch is dirty" deyip derlemeyi başlatmıyordu (main'deki Android hatasının nedeni).
- Artefakt yükleme adımları `continue-on-error` ve `retention-days: 1`: hesabın Actions depolama kotası
  dolarsa iş düşmez, test sonuçları yine check run olarak görünür. APK yalnızca `main`'de, `[android]`
  etiketli commit'te ve elle tetiklenen derlemede yüklenir.
- Git LFS dosyaları `.git/lfs` önbelleğinden gelir (LFS bant genişliği kotası her çalıştırmada harcanmaz).
- Gerekli secret'lar: `UNITY_LICENSE`, `UNITY_EMAIL`, `UNITY_PASSWORD` (Unity Personal).

## Durum

**Yapıldı**

- Unity 6.3 LTS + URP proje iskeleti, Unity `.gitignore`, ikili dosyalar için Git LFS `.gitattributes`.
- PacketParser, VisemeDriver, BlinkController, GazeController, GestureController ve paket oynatıcı.
- Adlar tek dosyada (`TeacherNames.cs`), kılavuzla harfi harfine aynı; testler bunu da doğrular.
- EditMode testleri ve GameCI iş akışı.
- Faz 3: Android derlemesi düzeltildi (IL2CPP, ARM64, debug imzalı APK artifact'ı); URP görünümü (cilt/göz
  gölgelendiricisi, stüdyo ışığı, Neutral tonemapping, dinlenme gülümsemesi); telefon demosu (öğretmen seçimi,
  örnek cümle, 12 jest, LOD0/LOD1, FPS); paketin `audio` alanından ses yükleme (StreamingAssets/URL, .ogg).
- Faz 4: doğal dinlenme pozu (omuz şişmesi yok, eller önde birleşik), Rocketbox mocap tabanlı jestler (ease,
  örtüşen hareket, nefes, mikro hareket), yumuşak geçişler (0,3 sn + smoothstep katman), bol kadife elbise,
  ceket detayı, daha yumuşak kadın yüzü, simetrik saç çizgisi; CI kalite kapısı (`docs/previews/faz4`).

**Eksik / sonraki adımlar**

- PlayMode testleri yok. Gerçek cihazda dudak-ses senkron ölçümü ve LOD1 30 FPS testi henüz yapılmadı
  ([docs/telefon_testi.md](docs/telefon_testi.md) bu test için hazırlandı).
- APK debug anahtarıyla imzalanır; Play Store için keystore secret'ları eklenmeli.
