# Faz 7b — değerlendirme (açılış kilidi + point_board eli)

Kapsam yalnız iki hata: (1) Faz 7a APK'sının telefonda koyu gri ekranda kalması, (2) point_board'da elin tahtanın
içine girmesi. **Model, kadraj ve arayüz değişmedi** (tek yeni metin: açılış ekranındaki "Loading…").

## 1. Açılış: koyu gri ekran

**Neden.** Faz 7'de eklenen `TeacherPhoneDemo.Prewarm()` ilk karelerden birinde `Shader.WarmupAllShaders()`
çağırıyordu. Bu çağrı yüklenmiş bütün gölgelendiricilerin bütün varyantlarını ana iş parçacığında GPU programına
çevirir; URP'nin Lit/Unlit varyant sayısıyla mobilde ilk kare hiç sunulmuyor ve ekranda Android'in açılış penceresinin
rengi (koyu gri) kalıyordu. Faz 6a ile karşılaştırıldı: kare hızı ayarı (Swappy), grafik API'leri (otomatik),
`Screen.orientation`, arka plan kamerası Faz 6a'da da aynıydı (sorunsuz açılıyordu) — değiştirilmedi.

**Düzeltme.**
- `Shader.WarmupAllShaders()` kaldırıldı (projede bu çağrı yok; EditMode testi kaynak kodu tarar).
- Yerine `Assets/Settings/TeacherShaderVariants.shadervariants`: yalnız sahnede ve dört model prefabında kullanılan
  malzemelerin varyantları (malzeme anahtar kelimeleri × URP-Mobile'ın ana ışık gölgesi / yumuşak gölge / ek ışık
  birleşimleri, gölge geçişi dahil). Düzenleyicide (`TeacherShaderVariants.Ensure`, Android derlemesinden önce)
  üretilir: **3 gölgelendirici, 30 varyant**.
- Isınma `WarmUpProgressively(2)`: kare başına 2 varyant, her adımdan sonra kare verilir; toplam **en çok 1 sn**
  (bir sonraki adım bütçeyi aşacaksa durur).
- İlk karede tam ekran "Loading…" ekranı (arayüzün en üstünde), ısınma bitince kalkar; örnek cümle paketleri ondan
  sonra eşzamansız yüklenir. `GC.Collect()` de kaldırıldı.

**EditMode testleri (`TeacherStartupTests`).**
- Projede `Shader.WarmupAllShaders(` çağrısı yok (yorumlar ve dizeler hariç).
- Demo sahnesinde ısınma koleksiyonu bağlı, 0 < varyant ≤ 600, bütçe ≤ 1 sn.
- Awake/Start ve kareler (Update + Prewarm eşyordamı) elle ilerletilir: Start **15 ms**, ilk 3 kare en uzun
  **0,3 ms**, bütün ısınma kareleri en uzun **1,1 ms**; 30/30 varyant 15 adımda; ilk karede Loading açık, sonunda
  kapalı. (Düzenleyici bir varyantı ilk kullanımda derler — yüzlerce ms; cihazda varyantlar APK'da derlenmiş gelir.
  Bu yüzden ölçülen çalıştırmada derleme önbelleği önceden doldurulur ve demo ısınmamış bir kopyayla başlar.)

**Cihazda açılış — neyle doğrulandı.** Bkz. §3.

## 2. point_board: el tahtanın önünde

**Neden.** Faz 7a'da tahta öğretmene doğru genişledi (iç kenar 0,42 → 0,22 m). point_board'un dirsek/ön kolu ve
eli artık tahtanın kapsamına giriyordu ve düzlemin arkasında kalıyordu (Blender ölçümü: erkekte 8,4 cm, kadında
4,9 cm arkada).

**Düzeltme (`Tools/blender/anim/clips_spec.py`).** IK hedefi (avuç merkezi) tahta yüzeyinin **18 cm önünde**
(`BOARD_CLEAR`), dirsek aşağı ve öne, avuç tahtaya dönük (başparmak tahtaya uzanmaz). Klip yeniden pişirildi
(3,00 sn, kol-gövde içe geçme ≤ 5 mm: en çok 4,1 mm kadında) ve kadraj sınırları yeniden üretildi.

**Ölçüm (Unity, EditMode `TeacherBoardClearanceTests`, iki öğretmen, bütün klipler 30 fps, 4 ekran oranı).**

| | el/parmak kemiği (uç dahil) | el ağı | ön kol | bilek (gösterme duruşu) |
|---|---|---|---|---|
| Erkek point_board | 8,7 cm | 8,4 cm | 9,7 cm | 18,0 cm |
| Kadın point_board | 10,3 cm | 10,0 cm | 11,3 cm | 19,1 cm |
| Diğer klipler (en az) | 26,9 cm | 24,7 cm | 5,4 cm | — |

Ölçüt: tahtanın kapsamındaki bütün el/parmak kemikleri ve el ağı düzlemin ≥ 5 cm önünde, ön kol önünde; dört
oranda kamera elin önünde. En yakın nokta erkekte başparmak ucu (avuç tahtaya dönük olduğu için başparmak tahtaya
doğru); avuç merkezi 18 cm, bilek 16,5–19 cm önde. Avuç yönü testi: point_board'da sağ avuç tahtaya en çok 76°
dönük (`TeacherPalmTests`).

**Önizlemeler (bu klasör, CI'daki Unity çıktısı).**
- `ozet_male.jpg`, `ozet_female.jpg`: gösterme duruşu (0,96 sn) ve tahtaya en yakın kare (2,43 sn), önden ve
  yandan; kırmızı çubuk tahta yüzeyinden en yakın el noktasına, mesafe başlıkta.
- `yakin_<male|female>_<hold|closest>_<onden|yandan>.jpg`: aynı görüntüler tek tek (720×720). Yandan görünüş
  ortografik, tahta düzlemine paralel (tahta kahverengi dikey şerit olarak görünür).

## 3. Android emülatöründe açılış duman testi (CI)

SONUÇ_BURAYA
