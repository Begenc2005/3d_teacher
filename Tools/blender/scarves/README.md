# Başörtüsü stilleri (Türkmen ýaglyk)

Her dosya bir stilin tüm parametreleridir; üretici `Tools/blender/headscarf.py`, seçim
`TEACHER_SCARF=<id>` ya da `build_all.sh --scarf <id>` ile yapılır (verilmezse `teacher_spec.DEFAULT_SCARF`).

```bash
PREVIEWS=scarf Tools/blender/build_all.sh --style mid --face female_3 --scarf s1 --scarf s2 --scarf s3
```

```bash
python3 Tools/blender/compose_previews.py --scarf-select docs/previews/C/basortusu
```

| Stil | Özet |
|---|---|
| `s1` Ş1 Klasik | Üçgen katlanmış: saç ve kulaklar örtülü, alın yumuşak kenarla çerçeveli; ensede düğüm, sivri uç ve iki uç sırta iner |
| `s2` Ş2 Hafif geride | Başta daha geride: alında ve şakaklarda ön saç görünür (saç kabuğu); kulaklar örtülü, memeleri açık; küçük düğüm, kısa uçlar, sivri uç yok |
| `s3` Ş3 Hacimli şal | Büyük, dökümlü: baş ve kulaklar örtülü, yanlar omuzlara, arkası sırta iner; ensede düğüm, uzun uçlar; geniş motifli kenar şeridi |

Üçünde de çene ve boyun açıktır; renk ve motif aynıdır (doku: `textures.scarf_part`), yalnızca şekil değişir.

## Parametreler

Açılar baş merkezinden (O: göz hizasının 0,5 cm altı, baş kemiğinin 2 cm arkası) derecedir.
Azimut 0 = ön, + = karakterin solu; yükseklik açısı + = yukarı. Arkada O kafatasına yakın olduğundan
küçük açı farkları büyük mesafeye karşılık gelir (ör. kulak arkasında saç çizgisi ≈ −50°).

| Anahtar | Anlamı |
|---|---|
| `boundary` | Kumaş kenarı: `[azimut, yükseklik, yaslanma]` noktaları, 0..180 (sağ taraf aynası). Kapalı Catmull-Rom eğrisi; arkadaki son nokta (180) sırta inen ucun ya da düğümün altı. `yaslanma` 1 = kenar deriye `edge_clear` kadar yaslanır, 0 = serbest sarkar |
| `pole` | Kapak meridyenlerinin toplandığı tepe yönü `[azimut, yükseklik]` |
| `hull` | Kumaşın asıldığı dışbükey zarfa giren bölgeler: baş (28 yüz şeklinin hepsi) her zaman; `neck_back` ense, `upper_back` sırt üstü (uç için), `shoulders` omuz üstü (şal) |
| `clear`, `offset`, `edge_clear` | Deriden en az uzaklık, zarfın dışına pay, kenarın deriye uzaklığı (m) |
| `vol_top`, `vol_back` | Kumaş altındaki saç hacmi: tepede, artkafada (örgü/topuz) (m) |
| `gather` | Düğümün üstünde kumaşın enseye toplanma oranı (0..1) |
| `folds` | Düğümden yayılan gerilme kıvrımları: `count`, `amp` (m); isteğe bağlı `reach` (düğümden erişim, m; varsayılan 0,09 — şakağa uzanması için ~0,15) ve `edge_rings` (yüz kenarında kıvrımsız halka sayısı, varsayılan 4) |
| `brim` | Alında katlanmış kenar (isteğe bağlı): kenarın arkasında hafif kabarık kat ve `w` (m) uzaklıkta yumuşak çukur; `amp` (m), `az` (önden bu azimuta kadar) |
| `drape` | Sarkan kumaşta (kafatası tabanının altı) dikey döküm kıvrımları: `count`, `amp` (m) |
| `knot` | Düğüm: `el` (arkada yükseklik açısı), `scale` |
| `tails` | Uçlar (başörtüsünün köşeleri): `length`, `w0` (düğümde), `w1` (en geniş) (m) |
| `band_m` | Kenar şeridi (nakış) genişliği (m) |
| `ring` | Kenar halkasındaki köşe sayısı (varsayılan 96; döküm kıvrımı çoksa artırılır) |
| `hair_visible` | Ön saç görünür mü (Ş2): `true` ise saç çizgisinin (`headscarf.HAIRLINE`) üstündeki deriden saç kabuğu ve üstüne alfa kesimli tutam kartları (`Hair`) üretilir |
| `earring_hull` | Küpeler kumaşın altında kalıyorsa `true` (kumaş küpelerin üstünden geçer) |
| `label`, `name`, `summary` | Seçim görselindeki etiket ve tek satırlık açıklama |

Kemikler her stilde aynıdır (`Scarf_Knot`, `Scarf_Tail{L,R}{1,2}`; iki karakterde tek iskelet).
Çakışma kontrolü: `blender -b <TeacherFemale.blend> -P Tools/blender/check_scarf.py`.

Kumaş ızgarası seyrek olduğundan (kenar halkası ~1 cm) kulak gibi çıkıntılar köşeler arasından kumaşa taşabilir:
`headscarf._bulge_over_protrusions` kumaşın altındaki her deri köşesi için (tüm yüz şekilleri) kumaşı yerel olarak
dışa şişirir. Kumaşı deriden iten geçişler yalnızca dışa bakan yüzleri ve radyal en dış yüzeyi dikkate alır
(ince kulak kabuğunun arka yüzü kumaşı kulağın içine çekmesin).
