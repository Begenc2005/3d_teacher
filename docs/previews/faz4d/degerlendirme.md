# Faz 4d: PR #7 incelemesi sonrası düzeltmeler

Kaynak: CI'daki Unity (URP, TeacherDemo sahnesi, telefon penceresi 1:1,85) görüntüleri ve 30 sn video
(`TeacherFaz4Previews`). Bütün görüntüler bu daldaki son CI çalışmasından (`run 48555596575: EditMode 174/174, Android derlemesi başarılı`) alındı.

| Dosya | İçerik |
|---|---|
| `gestures_TeacherMale.jpg`, `gestures_TeacherFemale.jpg` | 11 jestin her birinden 3 kare (%25, %50, %75) |
| `rest_TeacherMale.jpg`, `rest_TeacherFemale.jpg` | Dinlenme pozu önden ve yarım profilden (telefon kadrajı) |
| `unity/Teacher*_face_front.jpg`, `unity/Teacher*_face_threequarter.jpg` | Yüz yakın planı önden ve 35° yarım profilden |
| `unity/telefon_demo.jpg` | Telefon demosunun ekranı |
| `faz4_video.mp4` | 30 sn, iki öğretmen yan yana: örnek cümle (vizemler) ve araya bütün jestler. **Sessiz** (depoda ses yok) |
| `compare_faz3_faz4.jpg` | Faz 3 / Faz 4d karşılaştırması |

## Madde madde

1. **Boşta kalan el ("garson tepsisi").** Tek elli jestlerde (greet, encourage, point_board, praise) kullanılmayan
   kol artık gövdenin yanına sarkıyor: Rocketbox idle kaynağındaki asılı kol, duruş uygulanmış. Kol kıyafetten
   2 cm dışarıda, avuç içe (bacağa) dönük, parmaklar idle kıvrımında. Kol jestin başında yumuşakça iner, jest
   bitince birleşik ele döner (`clips_spec.SIDE`, `build_clips.side_arm_spec`).
   - talk_1 ve talk_3'te el tek başına bel önüne indiğinde (diğer el hâlâ havadayken) avuç yukarı beklemiyor.
     Alçak el, iki elin alçaklığına göre yumuşatılmış ağırlıkla (Gauss σ = 3 kare) ya yana sarkma pozuna ya da
     birleşik ele doğru karışıyor (`low_to_clasp`). Avuç yukarı yatay havada kalan kare yok.
   - think değişmedi: sol kol dinlenme pozunda, parmaklar gevşek.
2. **Uzanan el.** encourage ve praise'de uzanan el Rocketbox rahat el pozunu kullanıyor: idle kıvrımının %70'i,
   parmaklar bitişik ve hafif kıvrık, başparmak gevşek (`REACH_FINGERS = 0.7`). Önceki 0,15–0,45 gibi yarım açık
   değerler parmakları pençe gibi ayırıyordu.
   - Kadında encourage'ın 2. ve 3. karesinde el, parmaklar kameraya doğru baktığı için önden kısalıp yumruk gibi
     görünüyordu. El yönü öne-dışa çevrildi, avuç yukarı ve öğrenciye açık. Kareler `gestures_TeacherFemale.jpg`'de.
3. **talk_3.** Son vurgudan sonra inen el artık gövdenin önünden öbür kalçaya çaprazlama gitmiyor. Mocap'teki
   uzun çapraz iniş, 1. maddedeki `low_to_clasp` ile kısaltılıyor: el bel hizasına inerken diğer ele doğru
   karışıyor ve iki el göbek önünde ortada, simetrik birleşiyor. Vurgu hareketinin kendisi (göğüs hizası) aynı
   kaldı.
4. **Kadın gülümsemesi (yarım profilde sırıtma).** Nedenleri tek tek ölçüldü:
   - Blendshape'ler: Blender'da mouthSmileLeft/Right ve taban ağ tam ayna simetrik (en büyük fark 0,00 mm).
     Unity'de dinlenmede L = R = 20,0, asimetri %0. Konuşma videosu boyunca en büyük L/R farkı
     %0,0 (sınır %10). İki ölçüm de CI'da test olarak kontrol ediliyor
     (`RenderFaceShots`, `Render_Faz4Video`).
   - Çene: `FaceMoodController` artık çene kemiğini her karede bağlama pozuna kilitliyor (`lockJaw`). Ölçülen
     sapma 0,00°.
   - Baş yatıklığı: `GazeController` öğrenciye bakarken başın yana yatıklığının %75'ini (en çok 10°) geri alıyor.
     Yatık bir baş, simetrik bir ağzı bile eğik gösterir. Yakın planda ölçülen değerler: kadın yuvarlanma −0,7°, kameraya göre sapma −0,5°; erkek −0,2° / −0,3°.
   - Asıl görünür neden: gülümsemede dudak köşeleri hafifçe aralanıyor ve aralıktan yan dişler görünüyor.
     Telefonda ortam kapatması (AO) olmadığından bu dişler ağzın içinde gölgede kalmıyor, parlak beyaz
     çıkıyordu. Yarım profilde yalnız uzak köşedeki bu ince beyaz çizgi görünüyor ve ağız tek taraftan
     kalkıyormuş gibi okunuyordu: "sırıtma". Blender'da diş malzemesini kırmızıya boyayarak doğrulandı.
   - Çözüm, üç adım:
     - Yan dişler dokuda ağız ortasından yanlara doğru %70'e kadar koyulaştırıldı (`textures.teeth_shade`,
       `teacher_spec.TEETH_SHADE`). Ön kesiciler, yani konuşurken görünen dişler, aynı kaldı.
     - Nötr yüze pişirilen gülümseme 0,55'ten 0,40'a indi (`NEUTRAL_BAKE`).
     - Dudak parlaklığı azaltıldı (`LIP_GLOSS`).
   - Yüz hâlâ sıcak ve güler yüzlü.
5. **Erkek alın saç çizgisi.** Piksel gürültüsü ve tel uçları kaldırıldı. Alın çizgisi artık 20 mm'lik yumuşak
   alfa geçişi (smoothstep) ile bitiyor, üstünde yalnız geniş ölçekli hafif bir dalga var
   (`teacher_spec.HAIRLINE_SOFT`).
   - Kartların açık kenarlarına uygulanan Faz 4c yumuşatması alın çizgisi kenarlarında atlanıyor (40 kenar).
     Böylece kart dikdörtgenleri alın çizgisinde görünmüyor.
   - Unity'de opak çekirdek alfa ≥ 0,85'te başladığından tel uçları testere dişi yapıyordu, bu yüzden kapalı.

## Kol-gövde içe geçme (CI, sınır 5 mm)

| Klip | Erkek | Kadın |
|---|---|---|
| idle_breathe, talk_1, talk_2, listen, greet, point_board, explain, think, nod, praise | 0,0 mm | 0,0 mm |
| talk_3 | 0,0 mm | 1,8 mm |
| encourage | 0,0 mm | 1,5 mm |

5 mm'yi aşan köşe-kare yok. Sayılar EditMode testi `TeacherAnimationTests` günlüğünden alındı.

## Kılavuz sınırları (değişmedi)

- 15 vizem ve 13 mimik; adlar aynı.
- Üçgen sayısı: erkek LOD0 24.799 / LOD1 8.738, kadın LOD0 24.927 / LOD1 9.978. Sınır ≤25.000 / ≤10.000.
- Malzeme: 4 (LOD0) / 3 (LOD1).
- 65 kemik (sınır ≤70), köşe başına ≤4 ağırlık, tek iskelet.
- Mixamo ve NC lisans yok; `docs/CREDITS.md` değişmedi (yeni kaynak eklenmedi).
