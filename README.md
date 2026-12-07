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
| `FaceMood.cs`, `FaceMoodController.cs` | Sıcak dinlenme yüzü (gülümseme %18, göz kısma %7) ve jestlere göre mimik: greet/praise gülümseme, listen kaş, think dudak bastırma, encourage yumuşak gülümseme; konuşurken gülümseme kısılır |
| `Assets/Scripts/Editor/` | URP + Android ayarları, demo sahnesi, GameCI derleme metodu |
| `Assets/Tests/EditMode/` | PacketParser, vizem zamanlaması, adlar, bakış matematiği testleri |

### Vizem zamanlaması

- Paket kodu `"aa"` → blendshape `viseme_aa`. Bilinmeyen kod `sil` olur (zamanlama bozulmaz),
  yalnızca harf büyüklüğü farklı kod (`"AA"`) düzeltilir; her ikisi de uyarı üretir.
- Her vizem bir sonraki işarete kadar sürer. Komşu vizemler sınır zamanı etrafında smoothstep ile
  çapraz geçer (varsayılan 80 ms; kısa vizemlerde süreye göre daralır). Sınırda tam %50/%50.
- Tepe ağırlığı süreye göre %60–90: hızlı konuşmadaki kısa vizemler az, uzunlar çok açılır.
- `audioLatency` alanı Android ses çıkış gecikmesini telafi eder (varsayılan 0).

### Beklenen Animator yapısı

- `Base Layer`: varsayılan durum `idle_breathe` (döngü).
- `Gestures` katmanı (Override, tercihen üst gövde maskesi): `talk_1`, `talk_2`, `talk_3`, `listen`,
  `greet`, `point_board`, `explain`, `think`, `nod`, `praise`, `encourage`. Durum adları = klip adları.
  Geçiş (transition) çizmek gerekmez; `GestureController` CrossFade ve katman ağırlığını kendisi yönetir.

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

### Eksik model/klipler

Modeller var; animasyon klipleri ve Animator Controller Faz 2'de. Bütün bileşenler eksik blendshape, kemik, Animator veya durumda çökmez:
bir kez uyarı loglar ve o parçayı atlar. Model geldiğinde sahnede seçip
**Umman Mekdep > Seçili Öğretmeni Doğrula** menüsüyle eksik vizem/mimik/kemik/klipleri listeleyin.

## Kurulum

1. Unity Hub ile **6000.3.29f1** (Unity 6.3 LTS) + Android Build Support kurun. Git LFS kurulu olsun.
2. Projeyi açın, **Umman Mekdep > Proje Kurulumu (URP + Android + Demo Sahne)** menüsünü bir kez çalıştırın.
   URP varlığı (`Assets/Settings`), Android ayarları (IL2CPP, ARM64, Linear, dikey) ve
   `Assets/Scenes/TeacherDemo.unity` oluşur. Çıkan dosyaları commit edin.
3. Modeli `TeacherDemo` sahnesindeki `Teacher` nesnesinin altına koyun ve Play'e basın.

## CI (GitHub Actions + GameCI)

`.github/workflows/unity-ci.yml`:

- Her push'ta **EditMode testleri** (`game-ci/unity-test-runner@v4`), sonuçlar check run ve artefakt olarak.
- `main` dalına push'ta ayrıca **Android APK** (`game-ci/unity-builder@v4`,
  `UmmanMekdep.Teacher.Editor.AndroidBuild.Build`). Başka dalda derlemek için commit mesajına
  `[android]` yazın ya da Actions > Unity CI > Run workflow > `build_android` (iş akışı main'e girdikten sonra).
- Artefakt yükleme adımları `continue-on-error` ve `retention-days: 1`: hesabın Actions depolama kotası
  dolarsa iş düşmez, test sonuçları yine check run olarak görünür. APK yalnızca `main`'de ve `[android]`
  etiketli commit'te yüklenir.
- Git LFS dosyaları `.git/lfs` önbelleğinden gelir (LFS bant genişliği kotası her çalıştırmada harcanmaz).
- Gerekli secret'lar: `UNITY_LICENSE`, `UNITY_EMAIL`, `UNITY_PASSWORD` (Unity Personal).

## Durum

**Yapıldı**

- Unity 6.3 LTS + URP proje iskeleti, Unity `.gitignore`, ikili dosyalar için Git LFS `.gitattributes`.
- PacketParser, VisemeDriver, BlinkController, GazeController, GestureController ve paket oynatıcı.
- Adlar tek dosyada (`TeacherNames.cs`), kılavuzla harfi harfine aynı; testler bunu da doğrular.
- EditMode testleri ve GameCI iş akışı.

**Eksik / sonraki adımlar**

- Animator Controller ve 12 klip yok (Faz 2: Rocketbox retarget + elle animasyon, demo sahnesi).
- Ses dosyasının indirilmesi/çözülmesi (`audio` alanı → `AudioClip`) yazılmadı; `TeacherPacketPlayer.Play(packet, clip)` klibi çağırandan bekler.
- URP varlığı, ProjectSettings ve demo sahnesi depoda değil, koddan üretiliyor (yukarıdaki kurulum adımı).
- PlayMode testleri, gerçek cihazda dudak-ses senkron ölçümü ve LOD1 performans testi yapılmadı.
- APK debug anahtarıyla imzalanır; Play Store için keystore secret'ları eklenmeli.
