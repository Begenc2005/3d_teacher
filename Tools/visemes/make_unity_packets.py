"""Telefon demosu için test paketleri: Assets/StreamingAssets/TeacherPackets/<ad>.{json,ogg}

python3 Tools/visemes/make_unity_packets.py [çıktı_klasörü]

make_speech.py'nin ürettiği iki test cümlesi (kılavuz bölüm 8: «Salam! Geliň, bilelikde çözeliň.» ve
«Привет! Давай решим вместе.») için ses (OGG Vorbis, ffmpeg) + vizem listesine jest ve bakış işaretleri
eklenir. Paket biçimi kılavuz bölüm 1 ile aynıdır; "audio" alanı paketle aynı klasördeki dosya adıdır.
Gerekenler: espeak-ng (apt install espeak-ng), ffmpeg.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_speech  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_OUT = os.path.join(ROOT, "Assets", "StreamingAssets", "TeacherPackets")

# Cümle başına jest ve bakış işaretleri (adlar: TeacherNames.cs / kılavuz bölüm 5-6)
CUES = {
    "salam_tk": {
        "gestures": [{"t": 0.0, "g": "greet"}, {"t": 1.3, "g": "explain"}],
        "gaze": [{"t": 0.0, "to": "student"}, {"t": 1.9, "to": "board"}, {"t": 2.7, "to": "student"}],
    },
    "privet_ru": {
        "gestures": [{"t": 0.0, "g": "nod"}, {"t": 0.9, "g": "point_board"}],
        "gaze": [{"t": 0.0, "to": "student"}, {"t": 0.9, "to": "board"}, {"t": 2.0, "to": "student"}],
    },
}


def main(out):
    os.makedirs(out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        make_speech.main(tmp)
        for name, cues in CUES.items():
            with open(os.path.join(tmp, name + ".json"), encoding="utf-8") as f:
                packet = json.load(f)
            packet["audio"] = name + ".ogg"
            packet["gestures"] = cues["gestures"]
            packet["gaze"] = cues["gaze"]
            with open(os.path.join(out, name + ".json"), "w", encoding="utf-8") as f:
                json.dump(packet, f, ensure_ascii=False, separators=(",", ":"))
                f.write("\n")
            # Vorbis, mono, 22,05 kHz (espeak-ng çıktısı), orta kalite: küçük dosya, telefonda hızlı çözülür
            subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(tmp, name + ".wav"),
                                   "-c:a", "libvorbis", "-q:a", "4", "-ac", "1", os.path.join(out, name + ".ogg")])
            print(name, len(packet["visemes"]), "vizem")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT)
