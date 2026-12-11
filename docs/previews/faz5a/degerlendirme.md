# Faz 5a: kadın gövdesi (kollar, göğüs, bel dikişi)

Kaynak: Blender önce/sonra yakın planları (aynı sahne, ışık ve kamera; önce = Faz 4e modeli, sonra = bu dal) ve
CI'daki Unity (URP, TeacherDemo sahnesi) çizimleri (`TeacherFaz4Previews`, çalışma `48789035344`, commit `9d90f0d`). Erkek modeline
dokunulmadı: `Art/Characters/TeacherMale` ve `Assets/Characters/TeacherMale` değişmedi.

| Dosya | İçerik |
|---|---|
| `kadin_dinlenme_tam_boy.jpg` | Unity, dinlenme pozu önden / 3/4 (45°) / yandan (90°), telefon kadrajı |
| `kadin_yakin_plan_unity.jpg` | Unity, üst gövde ve bel yakın planı, önden ve 35° |
| `ust_govde_once_sonra.jpg` | Blender, üst gövde yakın planı: Faz 4e / Faz 5a (önden, 35°, yandan) |
| `bel_dikisi_once_sonra.jpg` | Blender, bel (eski üst/etek birleşimi) yakın planı: Faz 4e / Faz 5a |
| `tam_boy_once_sonra_blender.jpg` | Blender, tam boy: Faz 4e / Faz 5a |
| `gestures_TeacherFemale.jpg` | Unity, 11 jestin her birinden 3 kare (%25, %50, %75) |

## 1. Kollar: ince, yumuşak, kas tanımı yok

- **Beden (MPFB, CC0 hedefler).** Kas makrosu 0,45 → 0,22, kilo 0,47 → 0,45 (`faces/female_3.json`).
  Yalnız kadında (`teacher_spec.CHARACTERS['female']['detail_targets']`):
  - kol hedefleri: üst kol kası, omuz kası, kol yağı ve üst kol ölçeği (yatay/derinlik) azaltıldı, ön kol kası azaltıldı;
  - gövde hedefleri: omuz genişliği, göğüs kası, sırt kası ve V gövde azaltıldı.
- **Kol kumaşı** (`drape._sleeves`). Kumaş artık kazağın vücuda yapışık kolunu izlemiyor. Deri profilinden hafif bol,
  düz düşen bir tüp:
  - bolluk omuzda 12 mm, bilekte 10 mm;
  - bilekten yukarı kumaş daralmıyor, dirsekten yukarı en çok 3 cm/m genişliyor;
  - kesit %60 yuvarlak;
  - Gauss ile yumuşatıldı.
  Deltoid ve biseps şişkinliği kalmadı.
- **Normal haritası** (`textures.dress_part`). Kollardaki dirsek akordeonu, koltuk altı kırışıkları ve sırttaki yatay
  gerginlik kaldırıldı. Hav kabartısı 0,25 → 0,06; ezik kadife renk ve pürüzsüzlük lekeleri azaltıldı. Telefonda
  kas tümseği gibi okunan benekler yok.
- **Ölçüm** (kemik eksenine dik dilimlerin dışbükey çevresi, segmentteki en büyük değer):

  | | üst kol | ön kol | oran |
  |---|---|---|---|
  | deri, önce | 29,2 cm | 23,2 cm | 1,26 |
  | deri, sonra | 26,7 cm | 22,1 cm | 1,21 |
  | kumaş, önce | 37,2 cm | 28,1 cm | 1,32 |
  | kumaş, sonra | 32,4–32,7 cm | 26,9–27,5 cm | **1,18–1,22** (≤ 1,3) |

## 2. Göğüs: yumuşak, alçakgönüllü hat

- **Neden.** Önceki döküm iki şey yapıyordu:
  - göğüs hizasından aşağı dik bir kumaş "perdesi" kuruyordu;
  - hedef yarıçapı 1,5 cm'lik dilimlerde basamaklı (en yakın dilim, enterpolasyonsuz) alıyordu.

  Göğüs altında yatay bir çıkıntı/çizgi ve kutu gibi düz bir ön yüz bunlardan çıkıyordu.
- **Şimdi** (`drape.loosen`):
  - Her açıda kesit yarıçapının dikeyde en küçük içbükey üst zarfı alınıyor (gergin kumaş: göğüs ucundan kalçaya
    düz hat). Bu zarf %80 oranında uygulanıyor; bel ve göğüs altında hafif bir çizgi kalıyor.
  - Hedef (z, θ) ızgarasında Gauss ile yuvarlatılıyor ve hep kumaşın dışında kalıyor.
  - Köşeler çift doğrusal enterpolasyonla taşınıyor; basamak yok.
  - Yanlarda zarf koltuk altının altından başlıyor (kollarla çakışmasın diye pay %15). Zarf kalça hizasında
    bitiyor; altında etek kendi A kesimiyle açılıyor.

## 3. Bel dikişi kalktı

- **Neden.** Etek halkaları alt kenar köşesinin tek bir UV'sini kopyalıyordu. Sonuçlar:
  - eteğin dokusu dikeyde sonsuz gerilmişti (dikey çizgiler);
  - yan dikişte etek yüzleri iki ada arasında atlıyordu;
  - belde renk, doku ve normal kesiği vardı.
- **UV** (`drape.extend_skirt`). Etek UV'si, üstündeki kazak yüzünün adasının aynı yoğunlukta devamı. Her sütunda
  aşağı yön alt kenara dik; yoğunluk = UV uzunluğu / 3B uzunluk. Yan dikiş aşağı doğru sürüyor; ön ve arka gövde
  belden eteğe tek ada.
- **Paketleme** (`drape.repack_uv`):
  - adalar 3B alanlarına göre aynı ölçeğe getiriliyor;
  - 2:1 atlas bölgesi için v ölçekleniyor, kare piksel elde ediliyor;
  - adalar döndürülmeden paketleniyor; ölçülen doku yoğunluğunun medyanı ~1150 px/m.

  Ağ zaten kaynaklı (etek halkaları alt kenar köşelerini paylaşıyor); normaller dikişte süreklidir.

## Sınırlar ve denetimler

- **Üçgen ve materyal.** LOD0 24.929 / LOD1 9.978 üçgen (≤ 25.000 / 10.000). Materyaller 4 / 3, kemik sayısı
  değişmedi, köşe başına en çok 4 ağırlık; 15 vizem + 13 ifade adları aynı.
- **İçe geçme.** Mevcut 12 klip yeni kadın ağıyla denendi (`check_clips.py`, LOD0, her 2. kare):
  bütün kliplerde kol→gövde **0 köşe** (eşik 3 mm). Unity TeacherPenetrationTests (Humanoid eşlemesiyle, 12 klip): kadında bütün kliplerde en derin **0,0 mm**, >5 mm köşe-kare 0.
- **CI.** EditMode 188/188 geçti; Android derlemesi başarılı, APK **58,1 MB** (58.057.169 bayt ≤ 60.000.000).
