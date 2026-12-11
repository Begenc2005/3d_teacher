# Atıflar ve lisanslar — 3D öğretmen karakterleri

Bu belge `Assets/Characters/`, `Assets/Animations/`, `Art/Characters/`, `Art/Variants/` ve `docs/previews/`
altındaki 3D içeriğin **kaynaklarını ve lisanslarını** listeler. Karakter varlıklarının **tamamı CC0 1.0**
(kamu malı eşdeğeri; ticari kullanım serbest, atıf zorunlu değil). Jest animasyonlarının bir kısmı Microsoft
Rocketbox'tan (MIT) türetildi; bkz. aşağıdaki Faz 2 bölümü. CC-BY lisanslı hiçbir varlık kullanılmadı.

## Araçlar (yalnızca üretim için; çıktıya lisans yüklemez)

| Araç | Sürüm | Lisans | Not |
|---|---|---|---|
| Blender | 4.2.9 LTS (Linux, başsız) | GPL-2.0+ | Blender ile üretilen dosyalar kullanıcıya aittir. |
| MPFB (MakeHuman Plugin for Blender) | 2.0.18, `makehumancommunity/mpfb2` @ `d9648f3` | Kod GPL-3.0, varlıklar CC0 | MPFB lisansı (bölüm D): dışa aktarılan FBX, render ve model dosyaları üzerinde MakeHuman ekibi hak iddia etmez. |
| Python, numpy, Pillow | — | PSF / BSD / HPND | Prosedürel dokular. |
| espeak-ng | 1.51 (Ubuntu paketi) | GPL-3.0 | Önizleme konuşma videolarında çevrimdışı TTS ve fonem zamanları (yalnızca araç). |
| FFmpeg (libx264) | Ubuntu paketi | GPL | Önizleme videolarının kodlanması (yalnızca araç). |

## MakeHuman / MPFB varlıkları (hepsi CC0 1.0)

Kaynak: MPFB ile gelen veri (`LICENSE.ASSETS.md`: CC0) ve
<https://static.makehumancommunity.org/assets/assetpacks.html> asset pack'leri.

| Kullanıldığı yer | Varlık | Paket | Yazar | Lisans |
|---|---|---|---|---|
| İki öğretmen: gövde, baş, kafa topolojisi | MakeHuman taban mesh'i (hm08) + makro hedefleri (cinsiyet, yaş, ırk karışımı, kilo, boy) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| İki öğretmen: iskelet | `mixamo_unity` rig'i ve ağırlıkları (8 kemik çıkarıldı, 5 başörtüsü kemiği eklendi) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| 15 vizem + 13 mimik (Faz 1 düzeltme turu) | ARKit birimleri (`jawOpen, mouthFunnel, mouthPucker, mouthStretch*, mouthUpperUp*, mouthLowerDown*, mouthRoll*, mouthPress*, mouthSmile*, cheekSquint*, eyeSquint*, brow*, tongueOut` …) ayarlı karışımlarla pişirildi (`Tools/blender/teacher_spec.py`) | Faceunits 01 (`faceunits01.zip`) | Mika Suominen | CC0 |
| (yalnızca Faz 1'in ilk sürümü, `Assets/Characters`) | 15 vizem | Visemes 02 (`visemes02.zip`) | Mika Suominen | CC0 |
| Yüz biçimi (varyant A/B) | MakeHuman modelleme hedefleri: `head-round`, `cheek-volume`, `chin-*`, `mouth-*`, `eyebrows-*`, `eye-*`, `nose-*`, `head-scale-*` | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| Erkek: cilt | `toigo_light_skin_male_bronze` | Skins 02 | Margaret Toigo | CC0 |
| Kadın: cilt | `toigo_light_skin_female_bronze` | Skins 01 | Margaret Toigo | CC0 |
| Erkek: takım elbise, gömlek, kravat (geometri) | `toigo_male_suit_3` | Suits 01 | Margaret Toigo | CC0 |
| Kadın: elbise üst gövdesi (geometri) | `toigo_fisherman_sweater` | Shirts 01 | Margaret Toigo | CC0 |
| Erkek: saç (varyant A/B) | `culturalibre_hair_02` | Hair 01 | culturalibre | CC0 |
| Erkek: saç (Faz 1 ilk sürüm) | `short04` | MakeHuman system assets | makehuman_system | CC0 |
| Gözler | `high-poly` göz + `brown` göz dokusu | MakeHuman system assets | makehuman_system | CC0 |
| Kaşlar | `eyebrow001` (erkek), `eyebrow010` (kadın) | MakeHuman system assets | makehuman_system | CC0 |
| Kirpikler | `eyelashes01` (erkek), `eyelashes02` (kadın) | MakeHuman system assets | makehuman_system | CC0 |
| Ağız içi | `teeth_base`, `tongue01` | MakeHuman system assets | makehuman_system | CC0 |
| C yüz varyasyonları: yüz biçimi ve köken karışımı | MakeHuman makro (ırk karışımı Avrupa/Asya/Afrika) ve yüz hedefleri (`eye-epicanthus-*`, `eye-eyefold-*`, `cheek-bones-*`, `nose-hump-*`, `mouth-cupidsbow-*` …; `Tools/blender/faces/*.json`) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| Kadın gövdesi (Faz 5a): ince, kas tanımı olmayan kol, dar omuz | MakeHuman beden hedefleri: `l/r-upperarm-muscle-decr`, `l/r-upperarm-shoulder-muscle-decr`, `l/r-upperarm-fat-decr`, `l/r-upperarm-scale-horiz/depth-decr`, `l/r-lowerarm-muscle-decr`, `measure-shoulder-dist-decr`, `torso-muscle-pectoral-decr`, `torso-muscle-dorsi-decr`, `torso-vshape-decr` (`teacher_spec.CHARACTERS['female']['detail_targets']`) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| Kadın omuz hattı (Faz 5b): trapez eğimi, akromiyon köşesi, düşük kol başı, kol dikişi | MakeHuman hedefi `l/r-upperarm-shoulder-muscle-decr` 1,0 (deltoid); MPFB 2.0.18'de omuz eğimi (shoulder slope) hedefi bulunmadığından eğim/köşe, elbise ağı üzerinde dinlenme pozunda kendi yazdığımız geometrik eşlemeyle (`Tools/blender/shoulder.py`, `teacher_spec.SHOULDER`); kol dikişi doku üreticisinde prosedürel (`textures.SEAM`) | MPFB 2.0.18 dahili + bu depo | MakeHuman Team / proje | CC0 / proje lisansı |
| Kadın beden oranları (Faz 5c): boy ~1,64 m, klavikula ile genişleyen omuz | MakeHuman makroları (`height` 0,56, `cupsize` 0,2) ve hedef `measure-shoulder-dist-incr` 0,75 (önceki `-decr` 0,45 yerine); ölçü noktaları MakeHuman ölçü cetvelinden (omuz ucu köşesi 8274) ve MPFB kulak hedeflerinden (`Tools/blender/proportions.py`) | MPFB 2.0.18 dahili, MakeHuman 1.x `0_modeling_a_measurement.py` (köşe sıraları) | MakeHuman Team | CC0 (varlıklar), AGPL kod yalnız başvuru, kopyalanmadı |
| C, Erkek 1 ve 2: cilt kaynağı | `middleage_asian_male` | MakeHuman system assets | makehuman_system | CC0 |
| C, Erkek 3: cilt kaynağı | `middleage_caucasian_male` | MakeHuman system assets | makehuman_system | CC0 |
| C, Kadın 1–3: cilt kaynağı | `onlytheghosts_young_eurasian_female` | Skins 01 | onlytheghosts | CC0 |
| C, Erkek 1 / 2 / 3: saç | `culturalibre_hair_02` / `short01` / `short02` | Hair 01 / MakeHuman system assets | culturalibre / makehuman_system | CC0 |
| C: kaşlar | `eyebrow008`, `eyebrow004`, `eyebrow012` (erkek 1–3), `eyebrow002`, `eyebrow011`, `eyebrow005` (kadın 1–3) | MakeHuman system assets | makehuman_system | CC0 |
| C: kirpikler (kadın) | `eyelashes02`, `eyelashes03` | MakeHuman system assets | makehuman_system | CC0 |

C varyasyonlarında cilt dokuları kaynak cildin ayrıntısıyla üretilir; ton, allık, sakal gölgesi, yaş
çizgileri, kaş/saç/iris renkleri ve tüm kumaş desenleri (başörtüsündeki güller ve şerit, kravattaki
göl motifi) `Tools/blender/textures.py` içinde prosedürel olarak bu depoda üretildi (CC0).

İndirilen ama sonunda **kullanılmayan** paketler (yalnızca değerlendirildi): Visemes 02 (varyantlarda),
Dress 01, Eyebrows 01, Eyelashes 01 (Mindfront) — hepsi CC0.

## Referans (depoya konmadı)

Vizemler Meta/Oculus Lipsync "Viseme Reference" sayfasındaki referans fotoğraflarla yan yana
karşılaştırılarak ayarlandı (<https://developers.meta.com/horizon/documentation/unity/audio-ovrlipsync-viseme-reference/>).
Fotoğraflar gerçek bir kişiye ait ve Meta'nın telif hakkı altında olduğu için depoya **eklenmedi**;
yalnızca yerelde karşılaştırma için kullanıldı.

## Bu depoda üretilen içerik (CC0 1.0 olarak sunulur)

| İçerik | Nasıl | Kod |
|---|---|---|
| Arkadan bağlı başörtüsü (kukuleta, düğüm, iki uç) ve kemik ağırlıkları | Deri zarfından prosedürel örgü | `Tools/blender/headscarf.py` |
| Gümüş küpeler | Prosedürel (torus + damla) | `Tools/blender/headscarf.py` |
| Türkmen göl motifli bordo kravat dokusu | Analitik desen, takım dokusunun kravat bölgesine | `Tools/blender/textures.py` |
| Bordo kadife elbise + yaka/göğüs/manşet nakışları | 3B konuma göre doku uzayında nakış şeritleri | `Tools/blender/textures.py` |
| Başörtüsü deseni (göl motifleri, kenar şeridi) | Analitik desen | `Tools/blender/textures.py` |
| Atlas dokular, normal ve metalik/pürüzsüzlük haritaları | Kaynak dokulardan birleştirme | `Tools/blender/textures.py` |
| Önizleme görselleri | Blender Cycles render | `Tools/blender/previews.py` |
| Konuşma videoları (espeak-ng sesi) | TTS + vizem zaman çizelgesi + Cycles render | `Tools/visemes/`, `Tools/blender/speech_video.py` |
| Sıcak cilt (allık, dudak rengi), canlı göz (iris halkası, yansıma), diş rengi, dil kaldırma şekli, göz büyütme (B) | Prosedürel | `Tools/blender/textures.py`, `build_a_assemble.py` |

Türkmen göl ve koçak (koç boynuzu) motifleri geleneksel, kamu malı süsleme biçimleridir; buradaki
çizimler sıfırdan, geometrik fonksiyonlarla üretildi.

## Faz 2: jest animasyonları (`Assets/Animations/Teacher/`)

Hareket verisinin kaynağı **Microsoft Rocketbox Avatar Library** animasyonlarıdır — **MIT lisansı**
(© 2020 Microsoft; lisans metni [`docs/licenses/Microsoft-Rocketbox-MIT.txt`](licenses/Microsoft-Rocketbox-MIT.txt),
klip FBX'leriyle birlikte dağıtılmalıdır). Kaynak: <https://github.com/microsoft/Microsoft-Rocketbox> @ `0943055`,
`Assets/Animations/all_animations_max_motextr_static/*.max.fbx`. Mixamo kullanılmadı.

| Klip | Kaynak (Rocketbox) | İşlem |
|---|---|---|
| idle_breathe | `m_idle_breathe_03` (0–135) | retarget |
| talk_1 / talk_2 / talk_3 | `m_gestic_talk_relaxed_01` (175–290), `m_gestic_talk_neutral_01` (10–125), `m_gestic_talk_neutral_03` (530–640) | retarget, baş hareketi %60, kadraja ve gövdeye göre IK düzeltme |
| listen | `m_gestic_listen_neutral_01` (160–250) | retarget, baş hareketi %25 + elle baş eğimi |
| greet, point_board, explain, think, nod, praise, encourage | — | bu depoda elle anahtarlandı (IK, `Tools/blender/anim/clips_spec.py`), nefes katmanı `idle_breathe`'ten |

Retarget, IK, kadraj ve çakışma düzeltmeleri bu depodaki koddur (`Tools/blender/anim/`). Elle anahtarlanan
klipler ve tüm düzeltmeler CC0 1.0 olarak sunulur; Rocketbox'tan türeyen klipler MIT koşullarına tabidir.

## Faz 4: doğal duruş ve mocap tabanlı jestler

Faz 4'te jestlerin çoğu yeniden **Rocketbox mocap**'inden (MIT, yukarıdaki lisans ve depo sürümü) üretildi.
**Mixamo kullanılmadı; ticari olmayan (NC) lisanslı hiçbir veri kullanılmadı.**

| Klip | Kaynak (Rocketbox, kare aralığı) | İşlem |
|---|---|---|
| idle_breathe | `m_idle_breathe_03` (0–135) | retarget, eller önde birleşik (IK), duruş düzeltmesi, katmanlı mikro hareket (nefes, ağırlık salınımı, baş) |
| talk_1 / talk_2 / talk_3 | `m_gestic_talk_relaxed_01` (175–290), `m_gestic_talk_neutral_01` (10–125), `m_gestic_talk_neutral_03` (530–640) | retarget, alçak kollar birleşik ele yumuşak geçer |
| listen | `m_gestic_listen_neutral_01` (160–250) | retarget, eller önde birleşik |
| think | `f_gestic_thoughtful_01` (34–222, zaman bükmeli) | gövde yatıklığı düzeltmesi, sağ el çeneye (IK, baş uzayında) |
| nod | `m_gestic_listen_accept_01` (18–58) | retarget, eller önde birleşik |
| point_board | `m_gestic_presentation_right_01` (20–150, zaman bükmeli) | sağ el tahtaya açık avuçla (IK) |
| explain | `f_gestic_talk_self-assured_02` (150–232, zaman bükmeli) | gövde yatıklığı düzeltmesi |
| praise | `f_gestic_talk_self-assured_02` (248–318, zaman bükmeli) | onay eli (IK), baş onayı, gülümseme eğrisi |
| greet, encourage | — | elle anahtarlandı (IK), zaman yumuşatma ve örtüşen hareket gecikmesi |

Ortak işlemler (`Tools/blender/anim/build_clips.py`): monoton kübik zaman bükme (kılavuz süreleri), kenar
yumuşatma (ease in/out), kemik başına gecikme (omuz → kol → ön kol → el → parmak; boyun → baş: örtüşen
hareket), omuz aşağı/geri ve göğüs açık duruş katmanı, kadraj ve gövdeye girmeme düzeltmeleri.

**CMU Graphics Lab Motion Capture Database** değerlendirildi (lisans: ticari kullanım dahil serbest, verinin
kendisi satılamaz; uygun). Ancak öğretmen jestine uygun ayakta konuşma/sunum kayıtları sınırlı ve bu ortamdan
sunucusuna erişilemedi; kullanılmadı.
