"""Draws the Nutlab launcher icons (all densities) and the Google Play store graphics.

Run from the repo root:  python3 android-nutlab/store/make_graphics.py
Needs Pillow and the Inter + Loma (Thai) fonts; paths below are for Debian/Ubuntu.
These are a clean starting point in the site's colours; swap in a designer's logo any time.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "app/src/main/res"
OUT = ROOT / "store/graphics"
LATIN = "/usr/share/fonts/opentype/inter/InterDisplay-Bold.otf"
THAI = "/usr/share/fonts/opentype/tlwg/Loma-Bold.otf"
THAI_REG = "/usr/share/fonts/opentype/tlwg/Loma.otf"

BG_TOP = (24, 16, 44)
BG_BOTTOM = (8, 8, 16)
INK = (244, 244, 248)
PINK = (255, 61, 139)
BLUE = (77, 107, 255)


def gradient(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(h - 1, 1)
        d.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)))
    return img


def glow(img: Image.Image, xy: tuple[int, int], r: int, colour: tuple[int, int, int], alpha: int) -> None:
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=(*colour, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.6))
    img.alpha_composite(layer) if img.mode == "RGBA" else img.paste(layer, (0, 0), layer)


def wordmark(size: int, box: int) -> Image.Image:
    """'Nut' white over 'lab' pink, stacked, fitted inside a box x box square (transparent)."""
    img = Image.new("RGBA", (box, box), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(LATIN, size)
    lines = [("Nut", INK), ("lab", PINK)]
    boxes = [d.textbbox((0, 0), t, font=f) for t, _ in lines]
    gap = size * 0.02
    total = sum(b[3] - b[1] for b in boxes) + gap
    y = (box - total) / 2
    for (text, colour), b in zip(lines, boxes):
        w = b[2] - b[0]
        d.text(((box - w) / 2 - b[0], y - b[1]), text, font=f, fill=colour)
        y += b[3] - b[1] + gap
    # the site's "LED" dot
    r = size * 0.075
    cx, cy = box / 2 + boxes[1][2] / 2 + r * 1.6, y - (boxes[1][3] - boxes[1][1]) * 0.2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=PINK)
    return img


def icon_square(px: int) -> Image.Image:
    img = gradient(px, px).convert("RGBA")
    glow(img, (int(px * 0.8), int(px * 0.15)), int(px * 0.35), PINK, 110)
    glow(img, (int(px * 0.15), int(px * 0.9)), int(px * 0.35), BLUE, 90)
    img.alpha_composite(wordmark(int(px * 0.30), px))
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # Play store icon: 512x512, full square (Play applies its own rounded mask)
    icon_square(512).convert("RGB").save(OUT / "icon-512.png")

    # Launcher: adaptive foreground (108dp, art inside the 66dp safe zone) + legacy square icons
    dens = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
    for name, k in dens.items():
        d = RES / f"mipmap-{name}"
        d.mkdir(parents=True, exist_ok=True)
        fg_px = round(108 * k)
        wordmark(round(fg_px * 0.20), fg_px).save(d / "ic_launcher_foreground.png")
        icon_square(round(48 * k)).convert("RGB").save(d / "ic_launcher.png")

    # Feature graphic 1024x500
    fg = gradient(1024, 500).convert("RGBA")
    glow(fg, (880, 80), 260, PINK, 120)
    glow(fg, (120, 470), 240, BLUE, 100)
    fg.alpha_composite(wordmark(150, 420), (40, 40))
    d = ImageDraw.Draw(fg)
    t1 = ImageFont.truetype(THAI, 62)
    t2 = ImageFont.truetype(THAI_REG, 30)
    d.text((470, 150), "ผู้ช่วยขายของ", font=t1, fill=INK)
    d.text((470, 225), "ในแชต LINE", font=t1, fill=PINK)
    d.text((472, 320), "แคปชันขายดี AI · อสังหา · ร้านอาหาร", font=t2, fill=(205, 205, 220))
    fg.convert("RGB").save(OUT / "feature-graphic-1024x500.png")


if __name__ == "__main__":
    main()
