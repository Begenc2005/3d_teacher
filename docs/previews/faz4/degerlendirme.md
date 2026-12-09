# Faz 4 — dürüst değerlendirme: "robot / manken gibi mi?"

Kaynak: CI'daki Unity (URP, TeacherDemo sahnesi, telefon penceresi 1:1,85) görüntüleri ve 30 sn video
(`TeacherFaz4Previews`). Faz 3 görüntüleri main'deki son CI çalışmasından alındı.

| Dosya | İçerik |
|---|---|
| `compare_faz3_faz4.jpg` | Önce (Faz 3) / sonra (Faz 4): idle, greet, point_board, explain, yüz yakın planı |
| `rest_TeacherMale.jpg`, `rest_TeacherFemale.jpg` | Dinlenme pozu önden ve yarım profilden (telefon kadrajı) |
| `gestures_TeacherMale.jpg`, `gestures_TeacherFemale.jpg` | 11 jestin her birinden 3 kare (%25, %50, %75) |
| `faz4_video.mp4` | 30 sn, iki öğretmen yan yana: örnek cümle 4 kez (vizemler), araya bütün jestler; geçişler GestureController kurallarıyla (0,3 sn crossfade, smoothstep katman). **Sessiz**: depoda örnek cümlenin sesi yok, ağız vizem zamanlarıyla oynar |
| `unity/` | Yüz yakın planları (önden, 35°) ve telefon demosu ekranı |

## Kısa cevap

**Faz 3'e göre belirgin şekilde daha az robotik; ama hâlâ "oyun karakteri" düzeyinde, gerçek insan gibi değil.**

## Ne düzeldi (görüntüde açıkça görülüyor)

- **Duruş:** A-pozu ve kalkık omuzlar yok. Kollar gövdeye yakın, dirsekler bükük, eller önde hafifçe birleşik;
  omuzlar aşağıda, boyun daha uzun görünüyor. Bekleme pozu artık "manken" değil, dinleyen bir öğretmen gibi.
- **Hareket:** Jestler gerçek hareket yakalamadan (Rocketbox, MIT). Başlangıç/bitişte yavaşlama, omuz → kol → el
  → parmak sırasıyla gecikme, baş ve gövde jesti izliyor, beklemede nefes ve küçük ağırlık salınımı var.
  Videoda jestler arası geçişlerde sıçrama yok.
- **Eller:** Telefon penceresinde bütün karelerde ve videonun tamamında eller kadrajın içinde.
- **Kıyafet:** Omuz balonu yok. Kadın elbisesi bol, A-kesim, kıvrımlı; göğüs dar/yapışık değil.
  Ceket yaka, cep ve dikiş detayı ve kumaş dokusu taşıyor. Ceket kolundaki beyaz üçgen (gömlek taşması) giderildi.
- **Yüz:** Kadında kaşlar daha yüksek ve yumuşak, dinlenme gülümsemesi biraz belirgin. Erkekte saç çizgisindeki
  basamak yok.

## Hâlâ zayıf olanlar (dürüstçe)

- **Kadın yüzü hâlâ biraz ciddi.** Kaşlar yumuşadı ama koyu ve düz kaş çizgisi ile ağır üst kapak gölgesi
  yüzünden telefonda "sıcak" değil, "nötr-ciddi" okunuyor. Daha fazlası için kaş dokusu ve göz kapağı
  geometrisi (A aşaması) yeniden ele alınmalı.
- **Omuz deformasyonu:** Kol öne/yana kalkınca (point_board, talk_1, praise) karşı omuzda ceket/elbise
  kabarıyor; tek iskelet ve ≤4 ağırlık sınırında yardımcı kemik yok.
- **Kol gövdeye giriyor:** Birkaç karede ön kol gövdeye giriyor: explain'de 25–27 mm, point_board'da 14–18 mm,
  talk_1'de (kadın) 16 mm. Bol elbisede ve ceket önünde fark ediliyor.
- **Parmaklar:** Birleşik ellerde parmaklar iç içe geçmiyor, üst üste duruyor. Yakın planda yapay.
- **Yüz kası:** Konuşurken yalnız ağız, kaş ve gülümseme oynuyor. Yanak, çene altı ve göz çevresi sabit kalıyor:
  "konuşan maske" hissi büyük ölçüde buradan geliyor.
- **Manşet:** Erkekte bekleme pozunda beyaz gömlek manşeti eskisinden ince görünüyor (taşmayı gidermenin bedeli).
- **Video sessiz:** Dudak-ses senkronu cihazda gerçek sesle ayrıca denenmeli (`docs/telefon_testi.md`).

## Kılavuz sınırları

- 15 vizem + 13 mimik, adlar değişmedi.
- Tek iskelet, 61 kemik, köşe başına ≤4 ağırlık.
- Malzeme: LOD0'da 4, LOD1'de 3.
- Üçgen sayıları:

  | Öğretmen | LOD0 | LOD1 |
  |---|---|---|
  | Erkek | 24.727 | 8.737 |
  | Kadın | 24.885 | 9.977 |

- LOD1'in üçgen ve malzeme bütçesi Faz 3 ile aynı. Telefonda FPS ölçümü bu fazda yeniden yapılmadı.
