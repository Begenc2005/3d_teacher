"""Fonem zamanlarından paket formatında vizem listesi üretir (standart kütüphane).

Girdi:  [(başlangıç_sn, ipa_fonem), ...] ve toplam süre.
Çıktı:  [{"t": 0.0, "v": "sil"}, {"t": 0.08, "v": "SS"}, ...]  (docs/kilavuz.md örnek paketi)

Kurallar:
- Aynı vizem art arda gelirse birleştirilir.
- 40 ms'den kısa vizemler komşusuna katılır (telefonda görünmez, titreşim yapar).
- Başta ve sonda "sil"; 150 ms'den uzun sessizlikler "sil" olarak korunur.
- Dudak kapanan ünsüzler (PP) en az 60 ms tutulur: dudak kapanması gözle görülsün.
"""
from phoneme_map import normalize, to_viseme

MIN_DURATION = 0.040
MIN_LIPS_CLOSED = 0.060


def build(phonemes, total, lang="tk", lead_in=0.0):
    """phonemes: [(t, ipa)] artan zamanla; 'pause' / boş fonem sessizlik demektir."""
    raw = []
    for t, ph in phonemes:
        if ph is None or not ph.strip() or ph in ("pause", "_"):
            v = "sil"                                   # kelime/cümle arası duraklama
        elif not normalize(ph):
            continue                                    # yalnızca işaret (ör. ʲ): önceki fonemin parçası
        else:
            v = to_viseme(ph, lang)
        raw.append([max(0.0, t + lead_in), v])
    if not raw or raw[0][0] > 0.0:
        raw.insert(0, [0.0, "sil"])
    # süreleri hesapla
    for i, item in enumerate(raw):
        end = raw[i + 1][0] if i + 1 < len(raw) else total
        item.append(max(0.0, end - item[0]))
    # PP en az 60 ms: komşunun başlangıcını öteler
    for i, (t, v, d) in enumerate(raw):
        if v == "PP" and d < MIN_LIPS_CLOSED and i + 1 < len(raw):
            shift = MIN_LIPS_CLOSED - d
            nxt = raw[i + 1]
            take = min(shift, max(0.0, nxt[2] - MIN_DURATION))
            nxt[0] += take
            nxt[2] -= take
            raw[i][2] += take
    # çok kısa vizemleri öncekine kat
    merged = []
    for t, v, d in raw:
        if merged and (v == merged[-1][1] or (d < MIN_DURATION and v != "PP")):
            merged[-1][2] += d
            continue
        merged.append([t, v, d])
    # sonda sessizlik
    if merged[-1][1] != "sil":
        end = merged[-1][0] + merged[-1][2]
        merged.append([min(end, total), "sil", 0.0])
    return [{"t": round(t, 3), "v": v} for t, v, _ in merged]


def packet(audio_name, cues, gestures=None, gaze=None):
    """Kılavuzdaki paket biçimi."""
    return {"audio": audio_name, "visemes": cues, "gestures": gestures or [], "gaze": gaze or []}
