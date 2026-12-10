# Faz 4 / 4b / 4c — dürüst değerlendirme: "robot / manken gibi mi?"

Kaynak: CI'daki Unity (URP, TeacherDemo sahnesi, telefon penceresi 1:1,85) görüntüleri ve 30 sn video
(`TeacherFaz4Previews`). Faz 3 görüntüleri main'deki son CI çalışmasından alındı. Bu sayfadaki bütün
görüntüler Faz 4c (Faz 4b önizlemelerinin incelemesinden sonraki küçük düzeltmeler) sonrasıdır.

| Dosya | İçerik |
|---|---|
| `compare_faz3_faz4.jpg` | Önce (Faz 3) / sonra (Faz 4c): idle, greet, point_board, explain, yüz yakın planı |
| `rest_TeacherMale.jpg`, `rest_TeacherFemale.jpg` | Dinlenme pozu önden ve yarım profilden (telefon kadrajı) |
| `gestures_TeacherMale.jpg`, `gestures_TeacherFemale.jpg` | 11 jestin her birinden 3 kare (%25, %50, %75) |
| `faz4_video.mp4` | 30 sn, iki öğretmen yan yana: örnek cümle 4 kez (vizemler), araya bütün jestler; geçişler GestureController kurallarıyla (0,3 sn crossfade, smoothstep katman). **Sessiz**: depoda örnek cümlenin sesi yok, ağız vizem zamanlarıyla oynar |
| `unity/` | Yüz yakın planları (önden, 35°) ve telefon demosu ekranı |

## Kısa cevap

**Faz 3'e göre belirgin şekilde daha az robotik. PR #6 incelemesindeki yedi madde giderildi.
Yine de "iyi bir oyun karakteri" düzeyinde; gerçek insan gibi değil.**

## Faz 4c: Faz 4b önizleme incelemesi, madde madde

1. **encourage.** Piyano çalar gibi havada duran iki el kaldırıldı. Sağ el göğüs hizasından öğrenciye doğru
   hafifçe uzanıyor; avuç yukarı-öne, parmaklar gevşek. Gövde 5–7° öne eğiliyor, baş hafif yana yatıyor,
   gülümseme artıyor ("olur, yapabilirsin"). Sol el dinlenme pozunda kalıyor.
2. **Bakış ve göz teması.** İki katman:
   - *Kliplerde:* başın aşağı eğimi sınırlandı (`GAZE_LIFT`, `build_clips.py`). Dinlenmeye göre −9°'den
     derin eğimler sıkıştırılıyor. point_board, nod ve think'e dokunulmadı. En derin eğim örnekleri
     şöyle değişti:

     | Klip | Önce | Sonra |
     |---|---|---|
     | praise | −35,9° | −17,1° |
     | explain | −29,7° | −15,2° |
     | listen | −23,5° | −13,4° |
     | greet | −21,9° | −12,9° |
     | talk_3 | −20,0° | −12,3° |

     greet'te boyun eğimi yarıya indi.
   - *Unity'de:* `GazeController` artık gözlerden önce başı da kameraya (öğrenciye) çeviriyor. 5°'lik ölü
     bölgenin dışındaki sapmanın %80'ini düzeltiyor, en çok 30°; düzeltmenin %35'i boyuna dağılıyor.
     Jest başında ve sonunda 0,25 sn'de yumuşakça devreye girip çıkıyor.
   - point_board'da baş ve gözler tahtaya bakıyor. nod ve think'te baş klipteki gibi bırakılıyor, gözler
     yine öğrenciye bakıyor.
   - Yeni birim testi: `HeadTurnsBackTowardStudentBeyondDeadZone`.
3. **think.** Alt koldaki sert yumruk kaldırıldı. Sol kol dinlenme pozunda, parmaklar hafif kıvrık ve
   gevşek.
4. **Erkek saç siluet kenarı.** İki katman:
   - Saç kartlarının açık kenarları (tepe, arka, yan) dokuda 22 piksel boyunca yumuşak alfa ile
     soluyor; önceden yalnız alın çizgisi yumuşaktı.
   - `TeacherHair` shader'ı, kameraya yan duran saç kartlarını (siluet) yumuşakça şeffaflaştırıyor.
     Bloklu tepe ve arka kenar yakın planda ve yarım profilde artık kırık bir kenar gibi görünmüyor.
5. **praise.** Sağ el yaklaşık 11 cm aşağı alındı; göğüs hizasında kalıyor, çeneye yaklaşmıyor. Baş
   sallanması yarıya indi.

## PR #6 incelemesi (Faz 4b): madde madde

1. **point_board omzu (erkek ve kadın).** İki öğretmene 4 kol yardımcı kemiği eklendi: üst kol büküm ve
   ön kol büküm (65 kemik, sınır ≤70). Blender'da ve Unity'de (`ArmHelperBones`) kol dönüşünün yarısını
   taşıyorlar. Omuz ve kol ağırlıkları bunlara yayıldı.
   - point_board yeniden tasarlandı: sağ el göğüs önünde, avuç yukarı "tahtayı sunma" pozu. Kol omuz
     hizasının üstüne çıkmıyor; ceket omzu düz kalıyor.
   - Unity karelerinde omuz kabarması, kol kırılması ve ikinci kolun gövdeye girmesi yok.
   - Düzeltici blendshape eklenmedi: kılavuz testi blendshape'i yalnız Head mesh'inde kabul ediyor.
     Yardımcı kemikler yetti.
2. **Kol-gövde içe geçmesi.** Yeni CI testi `TeacherPenetrationTests`, 12 klibi iki öğretmende Unity'nin
   kendi deri bağlamasıyla tarar. Örnekleme aralığı 0,1 sn, eşik 5 mm. Sonuç: bütün kliplerde iki
   öğretmen eşiğin altında; değerler aşağıdaki tabloda.
   - Klipler üretilirken kol, iki öğretmenin gerçek LOD0 ağlarıyla ölçülerek dışarı itiliyor
     (`mesh_pen.py`). İtme öne eğik; eller kadrajda kalıyor.
   - Asıl kök neden Unity tarafındaydı: Humanoid avatar açıklamasındaki iskelet Faz 1'in A-pozundaydı.
     Unity bu pozu T-poz sayınca kol pozları 5–15 cm yanlış çıkıyordu. Avatar iskeleti T-poza
     getirildi (`tpose_meta.py`); Unity kol pozu artık Blender ile 1–3 mm içinde aynı.
   - Kadına klipler kas eşlemesiyle geçtiği için sağ ön kolu birkaç mm farklı duruyor. Bunun için kadında
     ek 10 mm boşluk payı bırakıldı.
3. **Birleşik eller.** Sağ el sol elin üstünde, parmakları onu kavrıyor. Sol el avuç yukarı, sağ eli
   taşıyor. Bilekler düz, manşet kenarı yumuşak; kol ağzı ağırlıkları halka boyunca yumuşatıldı.
4. **Kadın yüzü.**
   - Kaş dokusu daha ince ve açık kahve.
   - Kaşın iç ucu, kaş kartlarının geometrisinde 2,8 mm kaldırıldı: iç uçlar artık burna doğru inmiyor,
     "V" kalmadı.
   - Üst kapak gölgesi 0,45'ten 0,25'e indi.
   - Dinlenme gülümsemesi nötr yüze pişirildi; yanak da kalkıyor (cheekSquint).
5. **Erkek saç çizgisi.** Alfa kenarı 14 mm boyunca yumuşak geçişli ve geniş ölçekte hafifçe dalgalı.
   Yakın planda testere dişi görünmüyor.
6. **Kadın elbisesi.** Kadife daha mat (parlaklık 0,30 → 0,12, ışıltı farkı yarıya indi). Göğüs ve gövde
   daha bol.
7. **Konuşurken yüz.** `FaceMoodController` vizemle birlikte şunları ekliyor:
   - küçük eyeSquint ve browInnerUp vurguları;
   - baş kemiğine küçük iniş, yan salınım ve eğilme.

   "Konuşan maske" hissi azaldı.

## İçe geçme (CI, Unity, eşik 5 mm)

`TeacherPenetrationTests`, CI çalıştırması 48521087666 (Faz 4c, 173/173 test geçti). En derin temas:

| Klip | Erkek | Kadın |
|---|---|---|
| idle_breathe, talk_1, talk_2, listen, think, nod, explain, praise, greet, encourage | 0,0 mm | 0,0 mm |
| point_board | 0,0 mm | 0,0 mm |
| talk_3 | 0,0 mm | 1,8 mm |

İncelemedeki değerlerle karşılaştırma:

- explain: 25–27 mm → 0 mm
- point_board: 14–18 mm → 0 mm
- talk_1 (kadın): 16 mm → 0 mm

## Hâlâ zayıf olanlar (dürüstçe)

- **Yüz kası sınırlı.** Konuşmada yanak ve göz çevresi artık oynuyor, ama yalnız 28 şekil anahtarıyla.
  Çene altı ve dudak çevresi kas hareketi yok. Yakın planda yüz hâlâ biraz "maske" okunabilir.
- **Kumaş simülasyonu yok.** Elbise ve ceket deri bağlamayla hareket ediyor; hızlı jestlerde kumaş
  sallanmıyor.
- **Parmaklar.** Birleşik ellerde parmaklar kavrıyor ama tam iç içe geçmiyor (kavrama, kenetlenme değil).
- **Video sessiz.** Dudak-ses senkronu cihazda gerçek sesle ayrıca denenmeli (`docs/telefon_testi.md`).

## Kılavuz sınırları

- 15 vizem + 13 mimik, adlar değişmedi.
- Tek iskelet, 65 kemik (61 + 4 kol yardımcısı; sınır ≤70), köşe başına ≤4 ağırlık.
- Malzeme: LOD0'da 4, LOD1'de 3.
- Üçgen sayıları:

  | Öğretmen | LOD0 | LOD1 |
  |---|---|---|
  | Erkek | 24.799 | 8.738 |
  | Kadın | 24.927 | 9.978 |

- LOD1 bütçesi Faz 3 sınırlarının içinde. Telefonda FPS ölçümü bu fazda yeniden yapılmadı.
