# Telefon testi: APK'yı indirme, kurma ve 30 FPS denemesi

Bu belge, 3D öğretmen demosunu bir Android telefona kurmak için adım adım anlatım içerir.
Teknik bilgi gerekmez. Bilgisayar şart değildir; ama dosyayı indirmek için bir GitHub hesabı gerekir.

---

## 1. APK dosyasını indirme

APK (Android uygulama dosyası) her derlemede GitHub'da kendiliğinden üretilir ve **1 gün** saklanır.

1. Bilgisayarda ya da telefonda tarayıcıyla GitHub'a giriş yapın.
2. Depoyu açın: **https://github.com/Begenc2005/3d_teacher**
3. Üstteki **Actions** sekmesine dokunun.
4. Soldaki listeden **Unity CI**'ı seçin.
5. Listedeki en üstteki **yeşil tikli** (✓) çalıştırmayı açın. (Sarı daire: hâlâ çalışıyor, bekleyin.
   Kırmızı çarpı: başarısız, bir öncekini açın.)
6. Sayfanın en altındaki **Artifacts** bölümünde **UmmanMekdep-Android** satırına dokunun.
   Bir **.zip** dosyası iner.
7. Zip dosyasını açın (telefonda "Dosyalar" uygulamasında zip'e dokunup **Çıkart**).
   İçinden **UmmanMekdep.apk** çıkar.

**Artifacts bölümü boşsa veya "expired" (süresi dolmuş) yazıyorsa:** dosya 1 günden eski.
Yeni bir tane üretmek için: **Actions → Unity CI → Run workflow** düğmesi → dal olarak **main** →
**build_android** kutusunu işaretleyin → yeşil **Run workflow**. Yaklaşık 30–40 dakika sonra
yeni çalıştırmanın altında APK görünür. (Bu düğme yalnızca depoya yazma izni olanlarda görünür.)

**APK bilgisayara indiyse** telefona şu yollardan biriyle aktarın: USB kablosuyla "Dosya aktarımı"
modunda telefonun **Download** klasörüne kopyalayın, ya da dosyayı kendinize Telegram/WhatsApp/e-posta
ile gönderip telefonda indirin, ya da Google Drive'a yükleyip telefondan indirin.

---

## 2. Telefona kurma

1. Telefonda **Dosyalar** (veya "Dosya yöneticisi", "İndirilenler") uygulamasını açın ve
   **UmmanMekdep.apk** dosyasına dokunun.
2. "**Bilinmeyen uygulamaları yükleme**" / "**Bu kaynaktan izin ver**" uyarısı çıkarsa:
   **Ayarlar**'a dokunun → açılan sayfada **Bu kaynaktan izin ver** anahtarını açın → geri tuşuna basın.
   (Bu izin yalnızca o uygulama — ör. Dosyalar veya Chrome — için verilir; işiniz bitince kapatabilirsiniz.)
3. **Yükle**'ye dokunun.
4. **Google Play Protect** "Güvenli olmayan uygulama engellendi" ya da "Tanınmayan geliştirici" derse:
   **Daha fazla ayrıntı** → **Yine de yükle** seçin. Uygulama test imzasıyla (debug) imzalandığı ve
   Play Store'dan gelmediği için bu uyarı normaldir.
5. Kurulum bitince **Aç**'a dokunun. Uygulama, ana ekranda **Umman Mekdep** adıyla da görünür.

Gereksinim: Android 7.1 veya üstü, 64 bit (ARM64) telefon. Eski bir sürüm kuruluysa yenisi üzerine kurulur;
"Uygulama yüklenmedi" hatası alırsanız önce eski **Umman Mekdep**'i kaldırıp yeniden deneyin.

---

## 3. Ekranda ne var?

Telefonu **dik** tutun.

| Yer | İçerik |
|---|---|
| Sağ üst | Öğretmen penceresi (yaklaşık 1 : 1,85) |
| Sol üst | Boş yeşil tahta; köşesinde **FPS** kutusu (saniyedeki kare sayısı) |
| Alt | Düğmeler |

Düğmeler:

- **Erkek öğretmen / Kadın öğretmen** — öğretmeni değiştirir.
- **LOD0 / LOD1 (ucuz)** — LOD0 orta ve üst seviye telefonlar için, LOD1 ucuz telefonlar için hafif model.
- **Hedef 60 FPS / Hedef 30 FPS** — uygulamanın çalışmaya çalıştığı kare hızı (dokundukça değişir).
- **Örnek cümle (TK + RU)** — öğretmen «Salam! Geliň, bilelikde çözeliň.» ve «Привет! Давай решим вместе.»
  cümlelerini sesli söyler: dudaklar sesle, jestler ve bakış cümleyle birlikte oynar. Sesi açın.
- **12 jest düğmesi** (idle_breathe, talk_1 … encourage) — her jesti bir kez oynatır.
- En alttaki satır: seçili öğretmen, LOD ve üçgen sayısı.

---

## 4. 30 FPS testi (kılavuz bölüm 8, kabul adımı 2)

1. Uygulamayı açın, telefonu şarj kablosundan çıkarın, ekran parlaklığını normal bırakın.
2. **LOD1 (ucuz)**'a dokunun.
3. **Hedef 30 FPS** yazana kadar FPS düğmesine dokunun.
4. **Örnek cümle**'ye ve birkaç jest düğmesine dokunun; bu sırada sol üstteki FPS kutusuna bakın.
   - Yeşil ve **30'a yakın** (29–30) ise test geçti.
   - Kırmızıysa (29'un altı) not alın: hangi öğretmen, hangi jest, kaç FPS, "en uzun kare" kaç ms.
5. Aynısını **Kadın öğretmen** için tekrarlayın (başörtüsü ve saç kartları biraz daha ağırdır).
6. İsterseniz **Hedef 60 FPS**'te ne kadar yükseldiğine bakın (telefonun ne kadar pay bıraktığını gösterir)
   ve **LOD0** ile karşılaştırın.
7. 3–5 dakika açık bırakıp telefon ısınınca FPS'in düşüp düşmediğine bakın.

Sonucu bildirirken yazın: **telefon modeli**, Android sürümü, öğretmen, LOD, hedef, ortalama FPS,
"en uzun kare" ms. Ekran görüntüsü de yeterlidir.

---

## Sık sorunlar

- **Ses gelmiyor:** telefonun sessiz modunu kapatıp medya sesini açın.
- **"Ayrıştırma hatası" / "Paket yüklenemedi":** APK bozuk inmiş olabilir; zip'i yeniden indirip kurun.
- **Uygulama açılmıyor veya hemen kapanıyor:** telefon 64 bit değilse çalışmaz (çok eski telefonlar).
- **Kurulum düğmesi gri:** ekranda başka bir uygulamanın kayan penceresi (ör. ekran filtresi) varsa kapatın.
