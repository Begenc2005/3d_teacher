"""Uygulama ikonu (Faz 7): yeşil tahta, kahverengi çerçeve, tebeşirle "UM" ve küçük bir çizgi.
python3 Tools/icon/make_icon.py Assets/Art/Icon/UmmanMekdepIcon.png
DejaVu Sans Bold (serbest lisans) yazı tipi; çıktı 1024x1024 PNG."""
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 1024
out = sys.argv[1]
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# ahşap çerçeve (yuvarlak köşeli kare: başlatıcılar maskeler)
d.rounded_rectangle([0, 0, S - 1, S - 1], radius=180, fill=(115, 82, 51, 255))
# yeşil yüzey, hafif dikey ışık
m = 92
surf = Image.new("RGBA", (S - 2 * m, S - 2 * m))
sd = ImageDraw.Draw(surf)
for y in range(surf.height):
    t = y / surf.height
    c = (int(36 + 10 * (1 - t)), int(82 + 14 * (1 - t)), int(60 + 10 * (1 - t)), 255)
    sd.line([(0, y), (surf.width, y)], fill=c)
mask = Image.new("L", surf.size, 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, surf.width - 1, surf.height - 1], radius=110, fill=255)
img.paste(surf, (m, m), mask)
# tebeşir yazısı
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 400)
chalk = Image.new("RGBA", (S, S), (0, 0, 0, 0))
cd = ImageDraw.Draw(chalk)
text = "UM"
bb = cd.textbbox((0, 0), text, font=font)
w, h = bb[2] - bb[0], bb[3] - bb[1]
cd.text(((S - w) / 2 - bb[0], (S - h) / 2 - bb[1] - 60), text, font=font, fill=(244, 244, 236, 235))
# altını çizen tebeşir çizgisi
cd.rounded_rectangle([250, 735, 774, 765], radius=15, fill=(244, 244, 236, 210))
chalk = chalk.filter(ImageFilter.GaussianBlur(1.6))
img = Image.alpha_composite(img, chalk)
# tebeşirlik
d = ImageDraw.Draw(img)
d.rounded_rectangle([200, S - m - 10, S - 200, S - m + 30], radius=14, fill=(90, 62, 38, 255))
img.save(out)
print("yazıldı", out)
