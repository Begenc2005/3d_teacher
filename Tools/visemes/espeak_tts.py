"""espeak-ng ile çevrimdışı TTS + fonem zamanları (ctypes, libespeak-ng).

python3 espeak_tts.py <dil: tk|ru|tr|en> "<metin>" <çıktı.wav> [<çıktı.json>]

Çıktı JSON: {"lang", "text", "duration", "phonemes": [[t_sn, "ipa"], ...], "visemes": [{"t","v"}...]}
espeak-ng'nin fonem olayları sesle aynı motor tarafından üretildiği için zamanlar sesle hizalıdır.
Kurulum: apt install espeak-ng libespeak-ng1 (lisans: GPL-3.0; yalnızca araç, çıktı serbest).
"""
import ctypes
import ctypes.util
import json
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timeline  # noqa: E402

AUDIO_OUTPUT_SYNCHRONOUS = 2
INIT_PHONEME_EVENTS = 0x0001
INIT_PHONEME_IPA = 0x0002
POS_CHARACTER = 1
CHARS_UTF8 = 1
EV_WORD, EV_SENTENCE, EV_END, EV_MSG_TERMINATED, EV_PHONEME = 1, 2, 5, 6, 7


class _Id(ctypes.Union):
    _fields_ = [("number", ctypes.c_int), ("name", ctypes.c_char_p), ("string", ctypes.c_char * 8)]


class _Event(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("unique_identifier", ctypes.c_uint), ("text_position", ctypes.c_int),
                ("length", ctypes.c_int), ("audio_position", ctypes.c_int), ("sample", ctypes.c_int),
                ("user_data", ctypes.c_void_p), ("id", _Id)]


_CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.POINTER(_Event))


def _lib():
    name = ctypes.util.find_library("espeak-ng") or "libespeak-ng.so.1"
    lib = ctypes.CDLL(name)
    lib.espeak_Initialize.restype = ctypes.c_int
    lib.espeak_Initialize.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
    lib.espeak_SetSynthCallback.argtypes = [_CB]
    lib.espeak_SetVoiceByName.argtypes = [ctypes.c_char_p]
    lib.espeak_SetParameter.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    lib.espeak_Synth.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint, ctypes.c_int, ctypes.c_uint,
                                 ctypes.c_uint, ctypes.POINTER(ctypes.c_uint), ctypes.c_void_p]
    return lib


def synthesize(text, lang, rate=150, pitch=None):
    """(samples: list[int], sample_rate, phonemes: [(t, ipa)], duration)"""
    lib = _lib()
    rate_hz = lib.espeak_Initialize(AUDIO_OUTPUT_SYNCHRONOUS, 0, None, INIT_PHONEME_EVENTS | INIT_PHONEME_IPA)
    if rate_hz <= 0:
        raise RuntimeError("espeak-ng başlatılamadı")
    samples, phonemes = [], []

    def cb(wav, n, events):
        if wav and n > 0:
            samples.extend(wav[:n])
        i = 0
        while events[i].type != 0:
            e = events[i]
            if e.type == EV_PHONEME:
                ph = bytes(e.id.string).split(b"\0")[0].decode("utf-8", "replace")
                phonemes.append((e.audio_position / 1000.0, ph))
            i += 1
        return 0

    keep = _CB(cb)
    lib.espeak_SetSynthCallback(keep)
    if lib.espeak_SetVoiceByName(lang.encode()) != 0:
        raise RuntimeError("espeak-ng sesi yok: " + lang)
    lib.espeak_SetParameter(1, rate, 0)          # espeakRATE (kelime/dk)
    if pitch is not None:
        lib.espeak_SetParameter(3, pitch, 0)     # espeakPITCH (0-100)
    data = text.encode("utf-8") + b"\0"
    buf = ctypes.create_string_buffer(data)
    lib.espeak_Synth(buf, len(data), 0, POS_CHARACTER, 0, CHARS_UTF8, None, None)
    lib.espeak_Synchronize()
    duration = len(samples) / float(rate_hz)
    return samples, rate_hz, phonemes, duration


def write_wav(path, samples, rate):
    import array
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(array.array("h", samples).tobytes())


def main():
    lang, text, wav_path = sys.argv[1], sys.argv[2], sys.argv[3]
    json_path = sys.argv[4] if len(sys.argv) > 4 else os.path.splitext(wav_path)[0] + ".json"
    samples, rate, phonemes, duration = synthesize(text, lang)
    write_wav(wav_path, samples, rate)
    cues = timeline.build(phonemes, duration, lang=lang)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({"lang": lang, "text": text, "duration": round(duration, 3),
                   "phonemes": [[round(t, 3), p] for t, p in phonemes], "visemes": cues}, f, ensure_ascii=False, indent=1)
    print("%s: %.2f sn, %d fonem, %d vizem" % (wav_path, duration, len(phonemes), len(cues)))


if __name__ == "__main__":
    main()
