"""Faz 4 videosu: iki öğretmenin CI videosu (TeacherFaz4Previews.Render_Faz4Video) yan yana, altta o anki
durum (jest) ve örnek cümle etiketi.

  python3 Tools/ci/compose_faz4_video.py <TeacherMale.mp4> <TeacherFemale.mp4> <ci.log> <çıktı.mp4>

Durumlar CI günlüğündeki "[Faz4] TeacherMale video: ... durumlar: 2.00:greet | ..." satırından okunur.
Örnek cümle zamanları TeacherFaz4Previews.Simulation.Speech ile aynıdır (sessiz video: gerçek ses yok).
"""
import re
import subprocess
import sys

SPEECH = [2.0, 14.5, 20.0, 24.0]
SPEECH_LEN = 3.1
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def events(log):
    for line in open(log, encoding="utf-8", errors="replace"):
        m = re.search(r"\[Faz4\] TeacherMale video: \d+ kare, durumlar: (.*)$", line)
        if m:
            out = [(0.0, "idle")]
            for part in m.group(1).split(" | "):
                t, s = part.strip().split(":", 1)
                out.append((float(t), s))
            return out
    raise SystemExit("günlükte [Faz4] durum satırı yok")


def esc(s):
    return s.replace(":", r"\:").replace("'", r"\'")


def main(male, female, log, out):
    ev = events(log)
    filters = []
    for i, (t, s) in enumerate(ev):
        t1 = ev[i + 1][0] if i + 1 < len(ev) else 30.0
        label = "idle_breathe" if s == "idle" else s
        filters.append("drawtext=fontfile=%s:text='%s':x=(w-text_w)/2:y=h-62:fontsize=30:fontcolor=0x222222:"
                       "enable='gte(t,%.3f)*lt(t,%.3f)'" % (FONT, esc(label), t - 0.025, t1 - 0.025))
    for t in SPEECH:
        filters.append("drawtext=fontfile=%s:text='%s':x=(w-text_w)/2:y=h-28:fontsize=20:fontcolor=0x8a2a2a:"
                       "enable='gte(t,%.3f)*lt(t,%.3f)'" % (FONT, esc("örnek cümle (vizemler; ses yok)"), t - 0.025, t + SPEECH_LEN))
    graph = ("[0:v][1:v]hstack=inputs=2,pad=iw:ih+70:0:0:color=0xf7f7f5," + ",".join(filters) + "[v]")
    subprocess.check_call(["ffmpeg", "-loglevel", "error", "-y", "-i", male, "-i", female, "-filter_complex", graph,
                           "-map", "[v]", "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", out])
    print("tamam:", out)


if __name__ == "__main__":
    main(*sys.argv[1:5])
