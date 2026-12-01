# Atıflar ve lisanslar — 3D öğretmen karakterleri

Bu belge `Assets/Characters/`, `Art/Characters/` ve `docs/previews/` altındaki 3D içeriğin
**kaynaklarını ve lisanslarını** listeler. Kullanılan varlıkların **tamamı CC0 1.0** (kamu malı
eşdeğeri; ticari kullanım serbest, atıf zorunlu değil). CC-BY lisanslı hiçbir varlık
kullanılmadı. Atıflar nezaketen verilmiştir.

## Araçlar (yalnızca üretim için; çıktıya lisans yüklemez)

| Araç | Sürüm | Lisans | Not |
|---|---|---|---|
| Blender | 4.2.9 LTS (Linux, başsız) | GPL-2.0+ | Blender ile üretilen dosyalar kullanıcıya aittir. |
| MPFB (MakeHuman Plugin for Blender) | 2.0.18, `makehumancommunity/mpfb2` @ `d9648f3` | Kod GPL-3.0, varlıklar CC0 | MPFB lisansı (bölüm D): dışa aktarılan FBX, render ve model dosyaları üzerinde MakeHuman ekibi hak iddia etmez. |
| Python, numpy, Pillow | — | PSF / BSD / HPND | Prosedürel dokular. |

## MakeHuman / MPFB varlıkları (hepsi CC0 1.0)

Kaynak: MPFB ile gelen veri (`LICENSE.ASSETS.md`: CC0) ve
<https://static.makehumancommunity.org/assets/assetpacks.html> asset pack'leri.

| Kullanıldığı yer | Varlık | Paket | Yazar | Lisans |
|---|---|---|---|---|
| İki öğretmen: gövde, baş, kafa topolojisi | MakeHuman taban mesh'i (hm08) + makro hedefleri (cinsiyet, yaş, ırk karışımı, kilo, boy) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| İki öğretmen: iskelet | `mixamo_unity` rig'i ve ağırlıkları (8 kemik çıkarıldı, 5 başörtüsü kemiği eklendi) | MPFB 2.0.18 dahili | MakeHuman Team | CC0 |
| 15 vizem | `viseme_sil, PP, FF, TH, DD, kk, CH, SS, nn, RR, aa, E, I→ih, O→oh, U→ou` | Visemes 02 (`visemes02.zip`) | Mika Suominen | CC0 |
| 13 mimik | `eyeBlink*, eyeSquint*, browInnerUp, browOuterUp*, browDown*, mouthSmile*, mouthPress*` | Faceunits 01 (`faceunits01.zip`) | Mika Suominen | CC0 |
| Erkek: cilt | `toigo_light_skin_male_bronze` | Skins 02 | Margaret Toigo | CC0 |
| Kadın: cilt | `toigo_light_skin_female_bronze` | Skins 01 | Margaret Toigo | CC0 |
| Erkek: takım elbise, gömlek, kravat (geometri) | `toigo_male_suit_3` | Suits 01 | Margaret Toigo | CC0 |
| Kadın: elbise üst gövdesi (geometri) | `toigo_fisherman_sweater` | Shirts 01 | Margaret Toigo | CC0 |
| Erkek: saç | `short04` | MakeHuman system assets | makehuman_system | CC0 |
| Gözler | `high-poly` göz + `brown` göz dokusu | MakeHuman system assets | makehuman_system | CC0 |
| Kaşlar | `eyebrow001` (erkek), `eyebrow010` (kadın) | MakeHuman system assets | makehuman_system | CC0 |
| Kirpikler | `eyelashes01` (erkek), `eyelashes02` (kadın) | MakeHuman system assets | makehuman_system | CC0 |
| Ağız içi | `teeth_base`, `tongue01` | MakeHuman system assets | makehuman_system | CC0 |

İndirilen ama sonunda **kullanılmayan** paketler (yalnızca değerlendirildi): Dress 01, Eyebrows 01,
Eyelashes 01 (Mindfront), Hair 01 — hepsi CC0.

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

Türkmen göl ve koçak (koç boynuzu) motifleri geleneksel, kamu malı süsleme biçimleridir; buradaki
çizimler sıfırdan, geometrik fonksiyonlarla üretildi.

## Faz 2 için not

Animasyonlar Microsoft Rocketbox (MIT) kütüphanesinden retarget edilecek; Mixamo kullanılmayacak.
Rocketbox atfı Faz 2'de bu belgeye eklenecek.
