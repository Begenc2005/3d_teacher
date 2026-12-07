"""Faz 2 önizlemeleri: preview_clips.py karelerinden kontak sayfası ve videolar.

python3 Tools/blender/anim/compose_faz2.py <kare_dir> <çıktı_dir>

  <çıktı_dir>/jestler_kontak.jpg   her klip bir satır: iki öğretmen, klip boyunca 6 kare; kesikli turuncu =
                                   telefon penceresi (1:1,85), kesikli mavi = tablet (3:4)
  <çıktı_dir>/<klip>.mp4           klip başına iki öğretmen yan yana (30 fps, H.264)
  <çıktı_dir>/jestler_birlesik.mp4 tüm klipler art arda, ad etiketi ile
"""
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import framing as FR  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
TEACHERS = ["TeacherMale", "TeacherFemale"]
CLIPS = ["idle_breathe", "talk_1", "talk_2", "talk_3", "listen", "greet", "point_board", "explain", "think",
         "nod", "praise", "encourage"]


def font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def boxes(d, w, h):
    b = FR.preview_boxes(w, h)
    dashed(d, b["telefon"], (230, 120, 0))
    dashed(d, b["tablet"], (40, 110, 220))


def frames(teacher, clip):
    d = os.path.join(SRC, teacher, clip)
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".png")) if os.path.isdir(d) else []


def dashed(dr, box, col):
    x0, y0, x1, y1 = box
    for (a, b) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        n = 24
        for k in range(0, n, 2):
            p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            q = (a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n)
            dr.line([p, q], fill=col, width=2)


def contact():
    tw, th = 150, 232
    per = 6
    lab = 120
    rows = [c for c in CLIPS if frames(TEACHERS[0], c)]
    sheet = Image.new("RGB", (lab + 2 * per * tw + 10, len(rows) * th), (250, 250, 250))
    dr = ImageDraw.Draw(sheet)
    f = font(15)
    for r, clip in enumerate(rows):
        dr.text((6, r * th + th / 2 - 10), clip, fill=(20, 20, 20), font=f)
        for ti, t in enumerate(TEACHERS):
            fr = frames(t, clip)
            if not fr:
                continue
            pick = [fr[round(k * (len(fr) - 1) / (per - 1))] for k in range(per)]
            for k, p in enumerate(pick):
                im = Image.open(p).convert("RGB").resize((tw, th), Image.LANCZOS)
                boxes(ImageDraw.Draw(im), tw, th)
                sheet.paste(im, (lab + ti * (per * tw + 10) + k * tw, r * th))
    sheet.save(os.path.join(OUT, "jestler_kontak.jpg"), quality=86)
    print("yazıldı", os.path.join(OUT, "jestler_kontak.jpg"))


def video(clip, label=True):
    fm, ff = frames(TEACHERS[0], clip), frames(TEACHERS[1], clip)
    n = min(len(fm), len(ff))
    if n == 0:
        return None
    tmp = os.path.join(OUT, "_tmp_" + clip)
    os.makedirs(tmp, exist_ok=True)
    f = font(16)
    for k in range(n):
        a = Image.open(fm[k]).convert("RGB")
        b = Image.open(ff[k]).convert("RGB")
        w, h = a.size
        c = Image.new("RGB", (2 * w, h))
        c.paste(a, (0, 0))
        c.paste(b, (w, 0))
        d = ImageDraw.Draw(c)
        boxes(d, w, h)
        b = FR.preview_boxes(w, h)
        for dev, col in (("telefon", (230, 120, 0)), ("tablet", (40, 110, 220))):
            x0, y0, x1, y1 = b[dev]
            dashed(d, (w + x0, y0, w + x1, y1), col)
        if label:
            d.rectangle([0, h - 24, 2 * w, h], fill=(30, 30, 30))
            d.text((8, h - 21), "%s   %d/%d" % (clip, k, n - 1), fill=(255, 255, 255), font=f)
        c.save(os.path.join(tmp, "%04d.png" % k))
    out = os.path.join(OUT, clip + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "30", "-i", os.path.join(tmp, "%04d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28", "-preset", "slow", out], check=True)
    return out, tmp


def main():
    contact()
    parts = []
    for clip in CLIPS:
        r = video(clip)
        if r:
            parts.append(r)
    lst = os.path.join(OUT, "_list.txt")
    with open(lst, "w") as fh:
        for out, _ in parts:
            fh.write("file '%s'\n" % os.path.abspath(out))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
                    os.path.join(OUT, "jestler_birlesik.mp4")], check=True)
    os.remove(lst)
    for _, tmp in parts:
        for f in os.listdir(tmp):
            os.remove(os.path.join(tmp, f))
        os.rmdir(tmp)
    print("videolar:", len(parts))


if __name__ == "__main__":
    main()
