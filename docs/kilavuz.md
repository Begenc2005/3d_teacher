# Umman Mekdep — 3D Tasarımcı Kılavuzu

Nov 30, 2026 · @Begenchmyrat

> Kaynak: «Umman Mekdep — 3D Tasarımcı Kılavuzu» (.docx), Markdown'a çevrildi.
> Koddaki tüm adlar (vizem, mimik, klip, bakış hedefi) bu belgeye dayanır:
> `Assets/Scripts/Teacher/TeacherNames.cs`.

## 1. Görev ve sistemin çalışma şekli

Öğretmen öğrencinin telefonunda yaşar: Unity uygulaması 3D modeli
kendisi hareket ettirir. Sunucu video göndermez — yalnızca ses ve zaman
işaretleri gönderir. Sizin göreviniz; uygulamanın yöneteceği modelleri,
ağız şekillerini (vizemleri), mimikleri ve jestleri hazırlamaktır.

Öğretmenin tek bir repliği şöyle işler:

1.  Öğrenci bir soru sorar. Sunucu cevabı metin olarak hazırlar.

2.  Sunucu cevabı öğretmenin sesiyle seslendirir ve hangi sesin hangi
    anda duyulduğunu hesaplar.

3.  Telefona tek bir paket gelir: ses, zamanlı vizem listesi ve jest
    işaretleri.

4.  Telefon sesi çalar ve aynı milisaniyelerde sizin setinizdeki ağız
    şekillerini devreye sokar.

5.  Jest işaretlerine göre telefon sizin kliplerinizi başlatır: «tahtayı
    göster», «başını salla», «övgü».

6.  Replikler arasında öğretmen «yaşar»: nefes alır, göz kırpar,
    öğrenciye bakar. Bu, dinlenme katmanıdır.

*Bir repliğin yolu · sorudan animasyona*

Video aktarılmaz: tüm animasyonu telefon, sizin şekillerinizden ve
kliplerinizden oluşturur.

Örnek paket (basitleştirilmiş):

```json
{
  "audio": "reply_0412.ogg",
  "visemes": [
    { "t": 0.0, "v": "sil" },
    { "t": 0.08, "v": "SS" },
    { "t": 0.15, "v": "aa" },
    { "t": 0.24, "v": "nn" }
  ],
  "gestures": [
    { "t": 0.0, "g": "greet" },
    { "t": 2.4, "g": "point_board" }
  ],
  "gaze": [
    { "t": 2.3, "to": "board" },
    { "t": 4.0, "to": "student" }
  ]
}
```

Buradan ana gereksinim çıkar: **vizem, mimik ve jest adları bu
kılavuzdakilerle harfi harfine aynı olmalıdır.** Uygulama onları adıyla
arar.

Bu aşamadaki karakter görselleri ön niteliktedir ve büyük olasılıkla
değişecektir. Bu nedenle iskelet, adlar ve şekil seti her iki öğretmende
aynı olmalıdır: böylece yeni bir görünüm, uygulamayı yeniden yapmadan
yerine takılabilir.

## 2. İlk sürümün karakterleri

İlk sürümde iki öğretmen var. Referansları (önden, yarım profil, yandan,
arkadan görünümler ve portreler) müşteri iletecektir.

| Karakter                 | Kıyafet                                                                                                      | Önemli ayrıntılar                                                                         |
|--------------------------|--------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------|
| Erkek öğretmen           | Lacivert takım elbise, beyaz gömlek, Türkmen motifli bordo kravat                                            | Kısa koyu saç, sakalsız; kravat motifi küçük ekranda bile seçilebilir                     |
| Başörtülü kadın öğretmen | Yakasında, göğüsünde ve manşetlerinde nakış bulunan bordo kadife elbise; arkadan bağlanmış motifli başörtüsü | Gümüş küpeler; başörtüsünün düğümleri ve uçları, baş dönerken omuzların içinden geçmemeli |

- **Stil:** referanslardaki gibi gerçekçi ve sevecen. «Tekinsiz vadi»
  etkisi yaratmaması için yüz biraz yumuşatılmış.

- **Tüm pozlarda yalnızca bel hizasına kadar görünür.** Bacaklar ve
  vücudun alt kısmı gerekmez: model kalçaya kadar, kesit düzgünce
  kapatılmış.

- **Ortak yüz tabanı.** İkisinde de tek bir iskelet ve tek bir şekil
  adları seti. En iyisi, iki yüze göre geliştirilmiş tek bir temel baş
  topolojisidir.

- **İleride** başörtüsüz bir kadın öğretmen ve kıyafet değişiklikleri
  olabilir. Kıyafeti, saçı ve başörtüsünü ayrı mesh'ler olarak tutmak
  gerekir.

## 3. Model için teknik gereksinimler

Öğretmen ucuz Android telefonlarda bile akıcı çalışmalıdır; bu nedenle
her karakter için iki sürüm (LOD) gerekir. Motor: Unity, URP iş hattı.

| Parametre                      | LOD0 (orta ve üst seviye telefonlar) | LOD1 (ucuz Android)   |
|--------------------------------|--------------------------------------|-----------------------|
| Karakter başına üçgen          | en fazla 25.000                      | en fazla 10.000       |
| Dokular                        | 2048 × 2048                          | 1024 × 1024           |
| Materyaller                    | en fazla 4                           | en fazla 3            |
| Yüz şekilleri (blendshape'ler) | tam set (bölüm 4–5)                  | aynı adlarla aynı set |

**Geometri**

- Baş ayrı bir mesh'tir: yüz şekilleri yalnızca onun üzerindedir,
  böylesi telefon için daha ucuzdur.

- Ağızın içi modellenmiştir: dişler, dil, diş etleri. Dil th, d, n, l, r
  seslerinde görünür.

- Gözler kemiklere bağlı ayrı kürelerdir; böylece uygulama bakışı
  yönlendirebilir.

- Saçlar alfa kesimli (alpha cutout) kartlarla yapılır, tel simülasyonu
  yoktur.

**İskelet**

- Unity Humanoid ile uyumlu (kemik adları Mixamo'daki gibi).

- En fazla 70 kemik: pelvis, omurga, boyun, baş, çene, gözler,
  parmaklarıyla birlikte eller. Parmaklar jestler için gereklidir.

- Köşe noktası başına en fazla 4 ağırlık.

- Başörtüsü ve kravat fizik olmadan yapılır. Başörtüsünün uçlarına
  2–3'er kemik; böylece başı takip eder ve omuzların içine batmaz.

**Dosya teslimi**

- Unity için FBX + kaynak dosya (Blender veya kullandığınız paket).

- Ölçek 1 birim = 1 m, Y ekseni yukarı, karakter +Z yönüne bakar.

- Başlangıç pozu: A-pose veya T-pose.

- Dokular: PNG, PBR — renk, normal, pürüzlülük/metalik. ASTC
  sıkıştırmasını Unity'de programcı yapar.

- Başörtüsü, nakış ve kravat motifleri geometride değil, dokuda yer
  alır.

## 4. Vizemler — konuşma için ağız şekilleri

Oculus/Meta standardına göre 15 ağız şekli gerekir. Bu 15 şekil
Türkmence, Rusça ve İngilizce için yeterlidir: Türkmence sesler
bunlardan oluşturulur. Şekil adları tam olarak ilk sütundaki gibidir.

| Şekil adı  | Ağız pozisyonu                       | Türkmence  | Rusça      | İngilizce   |
|------------|--------------------------------------|------------|------------|-------------|
| viseme_sil | ağız kapalı, rahat                   | duraklama  | duraklama  | duraklama   |
| viseme_PP  | dudaklar birleşik                    | p, b, m    | п, б, м    | p, b, m     |
| viseme_FF  | alt dudak üst dişlere değiyor        | f, w       | ф, в       | f, v        |
| viseme_TH  | dil ucu dişlerin arasında            | —          | —          | th          |
| viseme_DD  | dil üst diş etlerinde, ağız aralık   | t, d, l    | т, д, л    | t, d, l     |
| viseme_kk  | dilin arka kısmı kalkık, ağız aralık | k, g, h, ň | к, г, х    | k, g, h, ng |
| viseme_CH  | dudaklar öne çıkık, dişler yaklaşmış | ç, j, ş, ž | ч, щ, ш, ж | ch, j, sh   |
| viseme_SS  | dişler yaklaşmış, dudaklar gerili    | s, z       | с, з, ц    | s, z        |
| viseme_nn  | dil yukarıda, ağız hafif açık        | n          | н          | n           |
| viseme_RR  | dudaklar hafif yuvarlak              | r          | р          | r           |
| viseme_aa  | ağız geniş açık                      | a, ä       | а, я       | a (father)  |
| viseme_E   | orta açık, gerili                    | e          | э, е       | e (bed)     |
| viseme_ih  | dar, gerili                          | i, y, ý    | и, ы, й    | i (sit), y  |
| viseme_oh  | yuvarlak, orta açık                  | o, ö       | о, ё       | o           |
| viseme_ou  | çok yuvarlak, dar                    | u, ü       | у, ю       | u, w        |

- Her şekil %100'de tam ama doğal bir pozisyondur. Uygulama genellikle
  %60–90 değerini kullanır ve şekiller arasında yumuşak geçiş yapar.

- Şekiller ikili olarak güzel karışmalıdır (örneğin aa + E, Türkmence ä
  sesini verir) ve gülümsemeyle birleştiğinde dudaklar kırılmamalıdır.

- Çenenin açılması şeklin içindedir; uygulama çeneyi ayrıca kemikle
  kontrol etmez.

- Dişler ve dil şekille birlikte hareket eder ve dudakların içinden
  geçmez.

## 5. Canlı yüz: mimikler ve dinlenme katmanı

Vizemlere ek olarak 14 mimik şekli gerekir. Adlar Apple ARKit
standardına göredir; böylece ileride gerçek bir insanın mimikleri
telefonla kaydedilebilir.

| Şekil adı                         | Ne yapar                      | Ne için                      |
|-----------------------------------|-------------------------------|------------------------------|
| eyeBlinkLeft, eyeBlinkRight       | göz kapağını kapatır          | göz kırpma                   |
| eyeSquintLeft, eyeSquintRight     | gözü kısar                    | sıcak gülümseme, «düşünüyor» |
| browInnerUp                       | kaşları ortaya doğru kaldırır | soru, ilgi                   |
| browOuterUpLeft, browOuterUpRight | kaşın dış kısmını kaldırır    | şaşkınlık, vurgu             |
| browDownLeft, browDownRight       | kaşları çatar                 | odaklanma                    |
| mouthSmileLeft, mouthSmileRight   | gülümseme                     | övgü, selamlama              |
| mouthPressLeft, mouthPressRight   | dudaklar hafifçe büzülmüş     | dinliyor, düşünüyor          |

Öğretmen sert veya üzgün görünmemeli: öfke ve hüzün şekillerine gerek
yoktur.

**Dinlenme katmanı** — öğretmenin donmuş görünmemesi için:

- **Nefes:** idle_breathe klibi, 4–5 saniye, kesintisiz döngü. Göğüs ve
  omuzlar belli belirsiz hareket eder, buna gövdenin hafif sallanması
  eklenir.

- **Göz kırpma ve göz hareketlerini** programcı, şekiller ve göz
  kemikleri üzerinden kodla yapar. Bunları kliplerde animasyonlamaya
  gerek yoktur.

- **Bakış:** iki yön — öğrenciye (doğrudan kameraya) ve tahtaya
  (izleyiciye göre sola ve biraz aşağı). Gözler, göz kapakları içeri
  çökmeden doğal şekilde 20–25° dönebilmelidir.

## 6. Jestler ve pozlar — temel set

İlk sürümde 12 klip gerekir. Sunucu bunları ilk sütundaki adıyla
çağırır.

| Klip adı               | Hareket                                                                           | Süre          | Ne zaman                           |
|------------------------|-----------------------------------------------------------------------------------|---------------|------------------------------------|
| idle_breathe           | sakin duruş, nefes                                                                | 4–5 sn, döngü | her zaman, tüm jestlerin altında   |
| talk_1, talk_2, talk_3 | konuşurken hafif el ve baş hareketleri, üç varyant                                | 3–4 sn, döngü | öğretmen konuşurken                |
| listen                 | başın hafif eğilmesi, dikkat                                                      | 3 sn, döngü   | öğrenci konuşuyor veya yazıyor     |
| greet                  | el göğsüne, hafif baş eğme — saygılı selamlama                                    | 2 sn          | dersin başı, «salam»               |
| point_board            | gövdeyi çevirip eli tahtaya doğru uzatma (izleyiciye göre sola), sonra geri dönüş | 2–3 sn        | «tahtaya bak»                      |
| explain                | açık avuçlar, açıklayıcı jest                                                     | 2–3 sn        | yeni bir fikir, kural              |
| think                  | yukarı-yana bakış, el çenede                                                      | 2 sn          | cevaptan önceki duraklama          |
| nod                    | «evet, doğru» baş sallaması                                                       | 1 sn          | doğru adım                         |
| praise                 | gülümseme, baş sallama, açık avuçla onaylayıcı jest                               | 2 sn          | problem çözüldü                    |
| encourage              | öne doğru yumuşak eğilme, yatıştırıcı jest                                        | 2 sn          | öğrenci hata yaptı veya «anlamadı» |

Tüm klipler için kurallar:

- Saniyede 30 kare. Her klip, yumuşak karışabilmesi için nötr idle
  pozunda başlar ve biter.

- Yalnızca gövde ve kollar animasyonlanır. Ağız, gözler ve göz kırpmaya
  dokunulmaz: bunları uygulama jestin üzerinden yönetir. İstisna: praise
  ve greet içindeki gülümseme.

- Pelvis yerinde kalır: öğretmen yürümez ve kadrajdan çıkmaz.

- Jestlerde eller, bölüm 7'deki kadrajın içinde kalır.

- Jestler sakin ve öğretmene yakışır olmalı; ani hareketler ve
  Türkmenistan'da kaba karşılanabilecek jestler (öğrenciyi parmakla
  gösterme) olmamalıdır.

- Tek bir klip seti her iki öğretmene de uymalıdır (ortak Humanoid
  iskelet). point_board ve greet sırasında başörtüsünün uçları kolların
  içinden geçmemelidir.

## 7. Kadraj ve kamera

Öğretmen ekranın sağ üst köşesindeki pencerede durur, solunda sanal
tahta bulunur. Kamera sabittir, yalnızca öğretmen hareket eder.

| Cihaz          | Öğretmen penceresi             | Ne görünür                            |
|----------------|--------------------------------|---------------------------------------|
| Telefon, dikey | dar ve uzun, yaklaşık 1 : 1,85 | baş, omuzlar, göğüs, jest yapan eller |
| Tablet         | yaklaşık 3 : 4                 | bele kadar                            |

- Kamera göz hizasında, yüz bozulmasın diye odak uzaklığı yaklaşık 50
  mm.

- Öğretmen doğrudan kameraya bakar — bu, öğrenciye bakıştır.

- Arka plan şeffaf veya referanslardaki gibi nötr açık gri. Arka planı
  uygulama çizer.

- Işık: yumuşak stüdyo ışığı (ana + dolgu), ağır gölgeler olmadan. Unity
  test sahnesine hazır kamera ve ışık ayarını koyun.

- point_board jestinde el kadrajın sol kenarına gider ama kesilmez.
  Sığmıyorsa öğretmen gövdesini biraz çevirir ve elini daha yakına
  getirir.

## 8. Teslim edilecekler ve işin kabulü

Her öğretmen için bir set teslim edilir:

- [ ] İskelet, şekiller ve animasyonlarla birlikte kaynak dosyalar
  (Blender veya kullandığınız paket).

- [ ] FBX: LOD0 ve LOD1; jest klipleri ayrı FBX'ler olarak veya modelin
  içinde.

- [ ] Her iki LOD için PNG dokular.

- [ ] Unity test sahnesi (URP): model, kamera, ışık, tüm klipleri içeren
  Animator, her yüz şekli için kaydırıcı.

- [ ] Önizleme videosu: her vizem ve mimik şekli sırayla, ardından her
  jest.

- [ ] Ad tablosu: şekiller, kemikler, klipler. Bölüm 4–6 ile birebir
  uyuşmalıdır.

Kabul süreci:

1.  **Test cümlesi.** «Salam! Geliň, bilelikde çözeliň.» ve «Привет!
    Давай решим вместе.» («Merhaba! Gel, birlikte çözelim.») cümleleri
    için ses ve vizem dosyası vereceğiz. Dudaklar sesle gözle görülür
    şekilde uyuşmalıdır.

2.  **Telefon.** Ucuz bir Android cihazda ([telefon modeli —
    netleştirilecek]) LOD1, arayüzle birlikte saniyede sabit 30 kare
    vermelidir.

3.  **İç içe geçme kontrolü.** Başörtüsü, yaka, kravat ve saç; hiçbir
    jestte ve bakış dönüşünde vücudun içinden geçmez.

4.  **Adlar.** Tüm şekil, kemik ve klip adları bu kılavuzla uyuşur ve
    her iki öğretmende aynıdır.

5.  **Görünümü** müşteri onaylar.

## 9. Çalışma aşamaları ve açık sorular

İşe tek bir yüz ve vizemlerle başlıyoruz, çünkü çocukların öğretmene
inanıp inanmayacağını asıl dudaklar belirler. Her aşamadan sonra müşteri
kontrol eder ve onaylar.

1.  **Görünüm.** Referanslara göre eskizler veya blocking önerirsiniz;
    nihai görünümü müşteri onaylar.

2.  **Bir öğretmenin başı + 15 vizem.** Bölüm 8'deki test cümleleriyle
    kontrol.

3.  **Mimikler, gözler, gövde ve kol iskeleti.**

4.  **İkinci öğretmen**, aynı taban üzerinde ve aynı adlarla.

5.  **Bölüm 6'daki 12 jest.**

6.  **LOD1 ve optimizasyon**, ucuz telefonda test.

7.  **Setin teslimi** ve Unity programcısına aktarılması.

Açık sorular:

- Öğretmenlerin nihai görünümü: mevcut referanslar ön niteliktedir.

- Hız testi için telefon modeli.

- Süre ve bütçe: [süre] · [tutar].

- Unity kodunu (dudak senkronizasyonu, göz kırpma, bakış, işaretlere
  göre jest başlatma) kim yazacak: bizim programcımız mı, tasarımcı mı?

- İleride: başörtüsüz kadın öğretmen, kıyafet değişiklikleri,
  genişletilmiş jest seti.
