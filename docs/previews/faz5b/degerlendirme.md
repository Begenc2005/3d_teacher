# Faz 5b: kadın omuz hattı

Kaynaklar:
- **Blender önce/sonra yakın planları.** Aynı sahne, ışık ve kamera. Poz, `idle_breathe` klibinin ilk karesi: telefonda
  görülen duruş, kubbe en çok burada görünüyordu. Başörtüsü gizli. Önce = Faz 5a modeli (main), sonra = bu dal.
- **CI'daki Unity çizimleri** (URP, TeacherDemo sahnesi, `TeacherFaz4Previews`, çalışma `48808904416`, commit `b6fe7c4`).

Erkek modeline dokunulmadı: `Art/Characters/TeacherMale` ve `Assets/Characters/TeacherMale` değişmedi.

| Dosya | İçerik |
|---|---|
| `omuz_once_sonra_onden.jpg` | Blender, omuz yakın planı önden: Faz 5a / Faz 5b |
| `omuz_once_sonra_uc_ceyrek.jpg` | Blender, omuz yakın planı 3/4 (35°): Faz 5a / Faz 5b |
| `kadin_omuz_unity.jpg` | Unity, omuz hattı ve üst gövde yakın planı, önden ve 35° |
| `kadin_dinlenme_tam_boy.jpg` | Unity, dinlenme pozu önden / 3/4 (45°) / yandan (90°), telefon kadrajı |
| `gestures_TeacherFemale.jpg` | Unity, 11 jestin her birinden 3 kare (%25, %50, %75) |

## 1. Trapez hattı + akromiyon köşesi (kubbe yok)

- **Neden.** Gövde derisi elbisenin altında silindiği için omzun görünüşünü tamamen elbise ağı belirliyor. Faz 5a'da
  önden bakınca boyundan omuza ~27° bir eğim vardı; omuz ucunda ise ~7 cm yarıçaplı bir yay doğrudan kola iniyordu.
  Sonuç kubbe/top gibi bir omuzdu.
- **MPFB'de omuz eğimi (shoulder slope) hedefi yok.** MPFB 2.0.18'deki omuz hedefleri yalnız şunlar:
  - `measure-shoulder-dist-*` (genişlik),
  - `l/r-upperarm-shoulder-muscle-*` (deltoid),
  - boyun hedefleri.

  Bu yüzden eğim ve köşe, kendi yazdığımız geometrik eşlemeyle yapıldı (`Tools/blender/shoulder.py`, ayarlar
  `teacher_spec.SHOULDER`, B2 adımında dinlenme pozunda yalnız kadın elbisesine uygulanıyor).
- **Hedef siluet** (önden, her omuz için):
  - boyun dibinden (x 8,8 cm) omuz ucuna **19° aşağı eğimli düz çizgi**;
  - omuz ucunda (x 19,4 cm, z 1,479 m) **3 cm yarıçaplı yumuşak köşe**;
  - oradan aşağı neredeyse dikey düşen kol hattı (%14 dışa eğim).

  Kumaş köşeleri, omuz eklemi çevresinde açıya göre bu siluete oranlanarak taşındı:
  - en çok 15,8 mm, her omuzda ~74 köşe;
  - uçlarda 20° yumuşak geçiş;
  - ardından 3 adım gevşetme.

  Omuz ucu artık dışa/yukarı şişmiyor.
- **Deltoid hacmi.** `l/r-upperarm-shoulder-muscle-decr` 0,8 → **1,0**. Omuz genişliği hedefi
  (`measure-shoulder-dist-decr`) Faz 5a'daki gibi kaldı; omuz dar.

## 2. Kol dikişi omuz ucunda (set-in sleeve)

- Elbisenin kol başı artık yukarı kabarmıyor; kumaş trapez hattından köşeyi dönüp kola iniyor. Böylece kol başı
  (sleeve cap) alçak ve düz kalıyor.
- Normal ve renk haritasına prosedürel bir **kol dikişi** eklendi (`textures.SEAM`):
  - dar oluk (1,8 mm) ve iki yanında hafif kenar kabarıklığı, rengi %8 koyu;
  - dikiş düzlemi omuz ekleminin 3,5 cm dışından dikey geçiyor; önde ve arkada koltuk altına iniyor;
  - akromiyon köşesine oturuyor (Unity omuz yakın planında görülüyor).

## 3. Omuz genişliği ≤ kalça genişliği

Önden siluet genişliği, dinlenme pozunda kollar dahil, omuz eklemi ±7 cm içinde en geniş değer:

| | omuz siluetinin en genişi | kalça (z 0,96–1,00) |
|---|---|---|
| önce (Faz 5a) | 0,431 m | ~0,40 m |
| sonra (Faz 5b) | **0,394 m** | ~0,40 m |

Omuz artık kalçadan geniş değil.

## Sınırlar ve denetimler

- **Üçgen ve materyal.** LOD0 24.929 / LOD1 9.977 üçgen (≤ 25.000 / 10.000). Materyaller 4 / 3, kemik 65, köşe başına
  en çok 4 ağırlık. 15 vizem + 13 ifade, adları aynı.
- **İçe geçme.**
  - Blender (`check_clips.py`, LOD0, her 2. kare): 12 klibin hepsinde kol→gövde **0 köşe** (eşik 3 mm).
  - Unity TeacherPenetrationTests (Humanoid eşlemesiyle, 12 klip): kadında bütün kliplerde en derin **0,0 mm**,
    >5 mm köşe-kare 0.
- **CI.** EditMode 188/188 geçti; Android derlemesi başarılı, APK **58,1 MB** (58.062.309 bayt ≤ 60.000.000).
