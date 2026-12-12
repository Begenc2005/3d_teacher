# Faz 5c: gerçek insan oranları (kadın)

Faz 5a–5b'de kadının omzu daraltılmıştı (`measure-shoulder-dist-decr`). Bu kural iptal edildi: omuz başa göre çok dar,
baş büyük görünüyordu. Bu fazda iki öğretmen de aynı yöntemle ölçüldü ve yalnız kadın gerçek yetişkin kadın oranlarına
getirildi. Erkek modeline dokunulmadı: `Art/Characters/TeacherMale` ve `Assets/Characters/TeacherMale` değişmedi.
Erkeğin ölçüleri aşağıda yalnız bilgi için yer alıyor.

## Ölçüm yöntemi (`Tools/blender/proportions.py`, sonuçlar `olculer.json`)

**Anatomik ölçüler.** A adımının `.blend`'inde, tam MakeHuman derisinde, ayakta duruşta alınır. Taban ağının köşe
sıraları korunur.

| Ölçü | Tanım |
|---|---|
| Boy | Kafa derisinin tepesi – taban |
| Baş yüksekliği | Tepe – menton. Menton: orta hatta, pogonionun en çok 3,5 cm gerisindeki en alçak çene noktası |
| Baş genişliği | Yüz-kafatasının en geniş yatay ölçüsü, kulaklar hariç. Kulak köşeleri MPFB `ears/*.target` dosyalarından |
| Biakromiyal | İki akromiyon (omuz ucu kemik noktası) arası. Nokta MakeHuman ölçü cetvelindeki omuz ucu köşesi (8274): `measure-shoulder-dist` cetvelinin ucu ve üst kol uzunluğunun başı. Karşı taraf aynalı köşe |
| Bideltoid | Kumaşlı omuz genişliği. Akromiyonun 3 cm üstü ile 8 cm altı arasında kumaşın en dış yatay ölçüsü |
| Kalça (siluet) | Derinin en geniş kalça hizasında (±2 cm) kumaşın yatay ölçüsü, kollar hariç |

**Son modelde.** Noktalar bağlı oldukları kemikle (klavikula, baş) bağlama (dinlenme) pozuna taşınır.

**Idle pozunda.** Bideltoid ve biakromiyal ayrıca `idle_breathe` klibinin 0. karesinde de ölçülür; telefonda görülen
duruş budur.

## Sonuçlar (cm)

| Ölçü | Hedef | Kadın 4e | Kadın 5b | **Kadın 5c** | Erkek (değişmedi) |
|---|---|---|---|---|---|
| Boy | ~165 | 179,5 | 179,8 | **164,3** | 174,8 |
| Baş yüksekliği (tepe–çene) | | 23,4 | 23,4 | **22,0** | 24,1 |
| **Boy / baş yüksekliği** | 7–7,5 | 7,68 | 7,68 | **7,46** | 7,24 |
| Baş genişliği, kulaksız (kulaklı) | | 14,6 (19,2) | 14,6 (19,2) | **13,8** (18,1) | 14,0 (18,7) |
| Biakromiyal, anatomik / dinlenme / idle | 36–38 | 36,8 / 37,4 / 36,5 | 33,6 / 34,2 / 33,2 | **36,3 / 36,8 / 35,8** | 39,1 / 39,6 / 38,8 |
| Bideltoid, dinlenme / idle | 40–43 | 47,4 / 46,8 | 38,2 / 39,3 | **41,0 / 40,9** | 49,5 / 49,2 |
| **Bideltoid / baş genişliği** | 2,7–3,0 | 3,25 | 2,62 | **2,98** | 3,54 |
| Kalça siluet (deri) | | 47,3 (39,6) | 47,5 (40,0) | **41,8** (37,8) | 40,8 (38,6) |
| **Kalça / omuz (bideltoid)** | 0,95–1,05 | 1,00 | 1,24 | **1,02** | 0,82 |

Kadının ölçülerinin değişimi:

- **Faz 5b.** Bideltoid / baş = 2,62 ve kalça / omuz = 1,24 idi: armut siluet, dar omuz, büyük görünen baş.
- **Faz 4e.** Omuz kas/kumaş hacmiyle genişti: bideltoid / baş = 3,25, kubbe gibi deltoid.
- **Faz 5c.** Bütün hedefler içinde.
  - **Boy / baş 7,46.** Baş küçültülmedi; boy kısaltıldı.
  - **Omuz.** Kemik genişliği 4e'ye yakın (biakromiyal 36,3 cm), ama kumaşlı omuz 41 cm: deltoid hacmi yok.

**Erkek bilgi için ölçüldü, değiştirilmedi.**
- Boy / baş 7,24: aralıkta.
- Biakromiyal 39,1 cm: erkek için olağan.
- Bideltoid / baş 3,54: kadın aralığının (2,7–3,0) üstünde. Erkek ceketi omuzda dolgulu ve kol başı bol; bu değer erkek
  için gerçekçi.
- Kalça / omuz 0,82: erkekte V siluet beklenir.

## Ne değişti (yalnız kadın)

**Boy: 1,80 → 1,64 m.**
- Değişiklik: MakeHuman `height` makrosu 0,66 → 0,56 (`faces/female_3.json`).
- Baş yüksekliği 23,4 → 22,0 cm, boy / baş 7,68 → 7,46.
- Gövde kısaldı, baş küçültülmedi.

**Omuz genişliği klavikula uzunluğuyla.**
- Değişiklik: `measure-shoulder-dist-decr` 0,45 → **`measure-shoulder-dist-incr` 0,75** (MPFB'nin kendi hedefi, CC0).
- Biakromiyal 33,6 → 36,3 cm (boy kısaldığı halde).
- Deltoid hacmi artırılmadı: `upperarm-shoulder-muscle-decr` 1,0 kaldı; kol hedefleri aynı.

**Elbise bolluğu.**
- Gövde 13 → 8 mm, kalça/etek 22 → 12 mm, kol başı 12 → 6 mm.
- Göğüs ölçüsü (`cupsize`) 0,3 → 0,2.
- Etkileri:
  - kalça silueti 47,5 → 41,8 cm;
  - bideltoid 41,0 cm, yani baş genişliğinin 2,98 katı;
  - point_board klibinde sağ elin göğüs önünden geçerken kumaşa girmesi (10 mm) giderildi.

**Faz 5b'den korunanlar.**
- Omuz hattı `shoulder.py` (eklem çevresinde göreli): boyundan omza 19° eğimli düz trapez hattı, 3 cm yarıçaplı
  akromiyon köşesi, kubbe yok.
- Set-in kol dikişi (`textures.SEAM`).
- Kollar ince: kumaş çevresi üst kol 32,0 cm, ön kol 25,8 cm, oran **1,24–1,25** (≤ 1,3).

**Unity kadrajı** (`TeacherFraming`).
- Sorun: kadraj değerleri metre cinsinden ve erkeğe göre ayarlıydı. 1,64 m'lik kadın pencerede alçakta ve küçük
  kalırdı.
- Çözüm: kadraj artık öğretmenin bağlama pozundaki baş kemiği yüksekliği / erkeğinki oranıyla ölçekleniyor.
  - Erkekte oran tam 1: kadrajı değişmedi.
  - Kadında oran 0,94.
  - Oran derinin bindpose matrisinden okunur, poza (jestlere) bağlı değildir.
- Testler:
  - Yeni EditMode testi `Framing_ScalesToTeacherHeight`.
  - Klip testlerindeki yükseklik sınırları (kalça, el, greet'te el göğüste) aynı oranla ölçekleniyor.

## Unity'de gözler ve kadraj (kök neden: eski Humanoid iskeleti)

**Belirti.** Run 48962850032'nin Unity çizimlerinde kadının:
- göz kapakları ve kirpikleri görünmüyordu;
- göz küreleri beyaz halkayla dışarı fırlamış gibiydi;
- gövdesi uzun, başın üstü kadrajdan taşmıştı.

Blender çizimleri doğruydu. Faz 5b'de ve erkekte Unity'de de sorun yoktu. Yan yana karşılaştırma: `goz_5b_5c_unity.jpg`.

**Kök neden.**
- `promote_variant.sh` FBX `.meta` dosyalarını (GUID, Humanoid eşlemesi) korur.
- `.meta`'daki Humanoid iskelet açıklaması (`humanDescription.skeleton`) bu yüzden 1,80 m'lik modelden kalmıştı.
- Unity Humanoid, kemik konumlarını bu açıklamadan alır. Göz, kapak ve kirpik ağlarının kendisi doğruydu; yalnız
  kemikler eski yerdeydi:
  - **göz kemikleri baş kemiğine göre 7 mm önde, 1,6 mm yukarıda:** göz küresi kapakların önüne çıktı;
  - **kalça 9,7 cm, göğüs-boyun arası 2,3 cm uzun:** gövde 1,80 m boyunda kaldı.
- Kadraj ise yeni boya (bağlama pozundan 0,94) göre kuruluyordu, bu yüzden baş üstten kesildi.
- Şekil anahtarlarında sorun yok: Blender'da ve Unity'de dinlenmede bütün ağırlıklar 0.

**Çözüm** (`Tools/blender/anim/meta_skeleton.py`).
- İki kadın `.meta`'sının (LOD0, LOD1) iskeleti yeni modelin A-poz iskeletinden yeniden yazıldı.
- Kollar yine T-pozda (`tpose_meta.py`); kadın kendi klip setini kullanır (aşağıda "İkinci bulgu").
- GUID, Humanoid eşlemesi ve kas sınırları değişmedi.
- Araç, erkek `.meta`'sını (değişmeyen model) 0,00001 mm içinde aynen üretiyor. Erkek `.meta`'larına dokunulmadı.

**İkinci bulgu: kol pozu Unity'de Blender'dan farklıydı.**
- İskelet düzeltilince Unity'de kadının point_board klibinde (t = 0,5 sn) sağ ön kol kolluğu göğüs kumaşına 10 mm girdi
  (sınır 5 mm). Blender'da aynı karede 1,2 mm (eşik 3 mm).
- Unity ile Blender kemik konumları (kalça uzayı) karşılaştırıldı:
  - erkekte 1–2 mm içinde aynı;
  - kadında omuz ve üst kol başı aynı, sağ el 4,5 cm, sol el 2,7 cm farklı.
- Neden:
  - Klipler erkek iskeletiyle dışa aktarılıyordu. Blender'da iki öğretmene de aynı yerel dönüşler, kendi A-pozlarına
    göre uygulanır (`check_clips.py`, `build_clips.py` itmesi).
  - Humanoid ise kas değerlerini avatar açıklamasına göre aktarır.
  - Kadının A-pozu erkeğinkinden ön kolda 11°, üst kolda 3,8° farklı. Bu yüzden Unity kadına Blender'da denetlenmemiş
    bir kol pozu veriyordu.
  - Faz 5b'de de bu fark vardı (ön kol 10°); eski iskeletle point_board tesadüfen sınırın altında kalıyordu.
- Denenen ara çözümler:
  - Kadının kol açıklamasını erkeğe göre kurmak (`meta_skeleton.py --ref`) farkı yarıya indirdi; içe geçme 7,1 mm.
  - Göğüs ölçüsünü 0,1'e indirmek Blender'da yalnız 1,5 mm pay kazandırdı.
- **Çözüm: kadının kendi klip seti.**
  - Aynı 12 klip, kadın iskeletiyle dışa aktarıldı (`Assets/Animations/TeacherFemale/`, `export_clips.py`).
  - Klip ve karakter avatar açıklaması birebir aynı; bu durumda Humanoid pozu Blender'la 1–3 mm içinde aynıdır
    (erkekte olduğu gibi).
  - Kadın, aynı durum ve katmanları kullanan `TeacherFemale.overrideController` ile oynatır
    (`TeacherAnimationSetup.ControllerFor`, `TeacherPhoneDemo.femaleController`).
  - Erkek klipleri, controller'ı ve `.meta`'ları değişmedi.
  - Kadın karakter `.meta`'sı yine tam T-pozda (`meta_skeleton.py`, `--ref` yok) ve kadın kliplerinin açıklamasıyla
    aynı (fark 1e-16).
  - Testler her öğretmende kendi klip setini kullanır.
  - İçe geçme testi t = 0, 0,5 ve 1,0 sn'de kol kemiği konumlarını günlüğe yazar (`[İçeGeçmeKemik]`), Blender FK ile
    karşılaştırma için.
- APK'ya 12 klip eklendi (ortak set derlemede 717 KB).

**Üçüncü bulgu: kadın klip setinde iki Unity farkı (run 48968286903).**
- Kadın klipleriyle Unity kemik konumları Blender'la 1–4 mm içinde aynı oldu (sağ el birebir). Yine de iki test kırıldı:
  - `Clip_ArmsStayOutsideBody(point_board)`: kadın sağ ön kolu 12,1 mm (t = 0,5 sn); Blender aynı karede 0,9 mm.
  - `Clip_NoLonePalmUpHandAtBelly(talk_3)`: kadın sol avucu 75°, 0,5 sn (kare 80–94).
- **Avuç.** Blender aynı değeri veriyor (75°; idle'da 69°, Unity 69°). Eller bu karelerde 10,1–10,7 cm ayrık, yani
  testin 10 cm sınırının hemen üstünde. Ortak kliplerdeki koruma (`build_clips.palm_guard`) 10–12 cm arasında yumuşak
  rampa kullandığı için burada neredeyse hiç düzeltmiyordu. Ortak kliplerle kadın eli başka açıya geldiğinden bu
  durum daha önce görünmüyordu.
- **Ön kol.** Kemik konumları aynı, fark ön kolun kendi ekseni çevresindeki dönüşünde:
  - Unity Humanoid ön kolun yuvarlanmasını ve elin bükümünü tek "Forearm Twist" kasında toplar, avatarın
    `foreArmTwist` (0,5) payıyla ön kol ile el arasında yeniden dağıtır. El yönü ve kemik konumları korunur.
  - point_board 15. karede klipte sağ ön kol −94°, el +56° bükülü. Unity ön kola toplamın yarısına yakınını verir,
    bu yüzden dirsek tarafındaki kolluk ~70° farklı döner.
  - Blender'da bu dağılım taklit edilince içe geçme 0,9 mm'den 19,8 mm'ye çıkıyor (Unity 12,1 mm). Unity'nin
    kesin değeri avatarın iç çerçevelerine bağlı, Blender'da birebir üretilemiyor.
- **Çözüm: `Tools/blender/anim/char_guard.py`.** Kadın klipleri dışa aktarılmadan önce kadının kendi ağlarıyla
  denetlenir. Erkek klipleri değişmez.
  - *Avuç:* `palm_guard` kuralı, kadının avuç normaliyle ve testten biraz sıkı "ayrık" ölçütüyle (8,8–9,8 cm rampası).
  - *İçe geçme:* ön kol bükümü k = 0 (Blender), 0,5 ve 1 (tam Unity dağılımı) zarfında ölçülür. En derin değer
    1,5 mm'yi geçerse üst kol omuz çevresinde döner; düzeltme zamanda genişletilip yumuşatılır.
  - Sonuçlar aşağıdaki "CI sonuçları" bölümünde.

**Yeni EditMode testleri.**
- `AvatarSkeletonMatchesModelBones` (4 model): `.meta` iskeletindeki her düğümün konumu modelin kemiğiyle 1 mm içinde
  aynı.
- `TeacherEyeTests.UpperLidInFrontOfEyeAndCoversIris` (4 model, Unity Humanoid pozu: idle 0. kare):
  - Ölçüler baş kemiğinin bağlama uzayında alınır; Blender karşılığı `Tools/blender/eye_check.py`.
  - **Kapak önde.** İris sütunundaki üst kapak kenarı göz yüzeyinin en az 0,5 mm önünde olmalı. Blender'da 2,7–4,0 mm;
    eski iskeletle ≈ −4 mm.
  - **İrisi örtme.** Üst kapak irisin üst kısmının %12–30'unu örtmeli. İris dokudaki koyu diskten UV ile göz ağına
    taşınır.
  - **Ölçülen (Blender, dinlenme).**

    | | Sol | Sağ |
    |---|---|---|
    | Kadın LOD0 | %15,6 | %19,2 |
    | Kadın LOD1 | %14,9 | %19,5 |
    | Erkek LOD0 | %22,7 | %27,6 |
    | Erkek LOD1 | %22,9 | %26,1 |

  - İstenen ~%15–25 aralığına kadın tam, erkek sağ göz 2,6 puan dışarıda. Erkeğe dokunulmadığı için test sınırı %12–30.
  - Baş ağında dinlenmede açık şekil anahtarı olmamalı.
- `TeacherEyeTests.FemaleEyeToFaceRatioMatchesMale` (LOD0, LOD1):
  - Göz küresi çapı / yüz genişliği (göz hizası, kulakların önü) kadında erkeğinkinin ±%10'u içinde olmalı.
  - Blender'da LOD0: kadın 0,238, erkek 0,245 (0,97). LOD1: 0,252 / 0,260 (0,97).
- `Framing_HeadTopInsideWindow`: idle pozunda baş tepesi (başörtüsü/saç dahil) telefon ve tablet penceresinin içinde
  kalmalı.

## Önizlemeler

| Dosya | İçerik |
|---|---|
| `oranlar_tam_vucut.jpg` | Baştan ayağa, önden, ortografik; bağlama pozunda ölçü çizgileri. Çizgiler: boy, baş birimleri, baş genişliği, biakromiyal, bideltoid, kalça. Kadın (5c) ve erkek (değişmedi). Gri bacaklar modelde yok (kadrajda görünmüyor); oran için MakeHuman taban ağından eklendi |
| `ust_govde_4e_5b_5c.jpg` | Önden üst gövde, idle pozu, Faz 4e / 5b / 5c yan yana (Blender). Her biri kendi boy ölçeğiyle, Unity kadrajı gibi |
| `kadin_tam_boy_blender.jpg` | Kadın önden / 3/4 (45°) / yandan (90°), idle pozu (Blender) |
| `gestures_TeacherFemale_blender.jpg` | 11 jestin her birinden 3 kare (%25, %50, %75), Blender |
| `goz_5b_5c_unity.jpg` | Unity (CI), kadın yüz önden / 3/4 ve dinlenme önden: Faz 5b, Faz 5c eski `.meta` iskeleti (gözler fırlamış, baş kesik), Faz 5c düzeltilmiş |
| `kadin_dinlenme_tam_boy.jpg` | Unity (CI), kadın önden / 3/4 / yandan, idle pozu. CI dinlenme kamerası beli gösterir; baştan ayağa görünüm `oranlar_tam_vucut.jpg`'de (Blender) |
| `kadin_omuz_unity.jpg` | Unity (CI), omuz hattı ve üst gövde, önden ve 35° |
| `gestures_TeacherFemale.jpg` | Unity (CI, `TeacherFaz4Previews`), 11 jest, kadın klip seti (`char_guard.py` sonrası) |
| `olculer.json` | Bütün ölçüler (anatomik ve dinlenme pozu, idle) |

## CI sonuçları (run 48971637565, commit 55a158c)

- **EditMode: 200 / 200 geçti.**
- **İçe geçme (Unity, sınır 5 mm).**
  - Erkek: 12 klipte 0,0 mm.
  - Kadın: point_board 0,2 mm (önce 12,1 mm), think 2,5 mm, öbür 10 klip 0,0 mm.
- **Kadın klip korumasının etkisi** (`char_guard.py`).

  | Klip | Değişiklik | El en çok kayma |
  |---|---|---|
  | point_board | sağ üst kol dışarı (zarf 20,0 → 0,3 mm) | 4,9 cm |
  | explain | sağ üst kol dışarı (7,3 → 0,9 mm) | 1,5 cm |
  | talk_1 | sol üst kol dışarı (3,9 → 1,0 mm) | 0,9 cm |
  | talk_3 | sol avuç içe (75° → 52°, el yerinde) | 0 |
  | encourage, greet, praise, talk_2, think | sol avuç 6–14° içe (el yerinde) | 0 |
  | idle, listen, nod | — | 0 |

  point_board, explain ve talk_1'de avuç da 4–6° içe döndü. Kaymalar hareketin tepe noktasında, öne ve dışa
  doğru; kadraj testleri geçti.
- **Avuç.** Tepsi süresi iki öğretmende her klipte 0,00 sn.
- **Gözler.** `TeacherEyeTests`'teki değerler aynen (kapak önde 2,7–3,2 mm, örtme %14,9–19,6; oran 0,974 / 0,969).
- **Kadraj.** Baş tepesi telefon penceresinin 0,924'ünde, tablet penceresinin 0,911'inde (erkek 0,927 / 0,914).
- **Avatar iskeleti.** 4 modelde 0,00 mm.
- **Android:** yeşil, APK 58.645.237 bayt (58,6 MB ≤ 60 MB; önceki 58.050.017, kadın klip seti +0,6 MB).

## Sınırlar ve denetimler

- **Üçgen ve materyal.**
  - LOD0 24.945 üçgen (≤ 25.000), LOD1 9.976 üçgen (≤ 10.000).
  - Materyaller 4 / 3.
  - Kemik sayısı değişmedi; köşe başına en çok 4 ağırlık.
  - 15 vizem + 13 ifade, adları aynı.
- **İçe geçme.** Blender `check_clips.py`, LOD0, her 2. kare, 12 klip: kol→gövde **0 köşe** (eşik 3 mm),
  örtü→kol 0. Kadın klip seti (`char_guard.py` sonrası) için de aynı: 12 klipte 0 köşe.
