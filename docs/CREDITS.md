# Atıflar ve lisanslar — 3D öğretmen karakterleri

Bu belge `Assets/Characters/`, `Art/Characters/`, `Art/Variants/` ve `docs/previews/` altındaki 3D içeriğin
**kaynaklarını ve lisanslarını** listeler. Kullanılan varlıkların **tamamı CC0 1.0** (kamu malı
eşdeğeri; ticari kullanım serbest, atıf zorunlu değil). CC-BY lisanslı hiçbir varlık
kullanılmadı. Atıflar nezaketen verilmiştir.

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

## Faz 2 için not

Animasyonlar Microsoft Rocketbox (MIT) kütüphanesinden retarget edilecek; Mixamo kullanılmayacak.
Rocketbox atfı Faz 2'de bu belgeye eklenecek.
