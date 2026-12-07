"""Test cümleleri için ses + vizem listesi (kılavuz bölüm 8, kabul adımı 1).

python3 make_speech.py <çıktı_klasörü>

"Salam! Geliň, bilelikde çözeliň." (Türkmence; espeak-ng 'tk' sesi) ve
"Привет! Давай решим вместе." (Rusça) arka arkaya, aralarında kısa sessizlikle tek bir WAV'a
yazılır. Ayrıca her cümle için ayrı paket JSON'u ve birleşik zaman çizelgesi (speech.json) üretilir.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import espeak_tts as E  # noqa: E402
import timeline as T  # noqa: E402

SENTENCES = [("tk", "Salam! Geliň, bilelikde çözeliň.", "salam_tk"),
             ("ru", "Привет! Давай решим вместе.", "privet_ru")]
LEAD, GAP, TAIL = 0.4, 0.7, 0.6


def main(out):
    os.makedirs(out, exist_ok=True)
    all_samples, all_cues, rate, t0 = [], [{"t": 0.0, "v": "sil"}], None, LEAD
    for lang, text, name in SENTENCES:
        samples, rate, phonemes, duration = E.synthesize(text, lang)
        cues = T.build(phonemes, duration, lang=lang)
        with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(T.packet(name + ".ogg", cues), f, ensure_ascii=False, indent=1)
        E.write_wav(os.path.join(out, name + ".wav"), samples, rate)
        if not all_samples:
            all_samples = [0] * int(LEAD * rate)
        all_samples += samples
        for c in cues:
            if c["t"] == 0 and c["v"] == "sil":
                continue
            if all_cues[-1]["v"] == c["v"]:
                continue                       # yinelenen işaret (ör. cümle sonu sil)
            all_cues.append({"t": round(c["t"] + t0, 3), "v": c["v"]})
        t0 += duration + GAP
        all_samples += [0] * int(GAP * rate)
    all_samples = all_samples[: -int(GAP * rate)] + [0] * int(TAIL * rate)
    total = len(all_samples) / float(rate)
    E.write_wav(os.path.join(out, "speech.wav"), all_samples, rate)
    with open(os.path.join(out, "speech.json"), "w", encoding="utf-8") as f:
        json.dump({"duration": round(total, 3), "visemes": all_cues,
                   "sentences": [s[1] for s in SENTENCES]}, f, ensure_ascii=False, indent=1)
    print("speech.wav %.2f sn, %d vizem" % (total, len(all_cues)))


if __name__ == "__main__":
    main(sys.argv[1])
