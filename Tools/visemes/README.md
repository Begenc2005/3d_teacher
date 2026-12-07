# Fonem → vizem (sunucu için)

Sunucunun paketteki `visemes` listesini üretmesi için küçük, bağımlılıksız Python modülleri.
Eşleme `docs/kilavuz.md` bölüm 4 tablosuna göredir; kodlar `TeacherNames.cs` ile aynıdır.

| Dosya | Görev |
|---|---|
| `phoneme_map.py` | IPA fonem → vizem kodu (`to_viseme("ʃ", "tk") == "CH"`). Dil farkları: Türkmence s/z (dişler arası [θ ð]) → `SS`, `w` → `FF`; Rusça yumuşak ünsüzler sertiyle aynı. Yalnızca standart kütüphane. |
| `timeline.py` | `[(t, ipa)]` → `[{"t": 0.0, "v": "sil"}, ...]`; aynı vizemleri birleştirir, 40 ms altını komşuya katar, dudak kapanmasını (PP) en az 60 ms tutar, başta/sonda `sil`. `packet()` kılavuzdaki paket biçimi. |
| `espeak_tts.py` | Çevrimdışı TTS: espeak-ng (libespeak-ng, ctypes) ses + aynı motordan fonem olayları (sesle hizalı zamanlar). `python3 espeak_tts.py tk "Salam!" out.wav` |
| `make_speech.py` | Kılavuzun test cümleleri (TK + RU) için WAV + paket JSON'ları (`Tools/blender/make_speech_videos.sh` kullanır). |
| `test_visemes.py` | `python3 -m unittest discover Tools/visemes` |

Sunucuda başka bir TTS (ör. Piper, bulut TTS) fonem zamanı veriyorsa yalnızca `timeline.build()`
kullanılır: fonemler IPA olmalı (espeak-ng/Piper fonem seti IPA'dır).

Kurulum (yalnızca `espeak_tts.py` için): `apt install espeak-ng`. espeak-ng GPL-3.0'dır; yalnızca araç
olarak çağrılır, üretilen ses ve zamanlar serbesttir. espeak-ng'nin Türkmence sesi (`tk`) vardır;
kalitesi robotiktir — kabul testi için yeterli, ürün sesi değil.
