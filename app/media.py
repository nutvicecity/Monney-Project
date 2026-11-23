"""Image and video rendering: marketing clips, the LINE rich menu and the profile logo.

Thai needs proper text shaping (stacked vowels and tone marks), so Pillow must have
libraqm (included in Pillow's PyPI wheels) and a Thai font (Debian: fonts-tlwg-loma-otf).
Videos are encoded with the ffmpeg binary.
"""

import asyncio
import os
import re
import shutil
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    os.environ.get("THAI_FONT_BOLD", ""),
    "/usr/share/fonts/opentype/tlwg/Loma-Bold.otf",
    "/usr/share/fonts/truetype/tlwg/Loma-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf",
]
FONT_REGULAR_CANDIDATES = [
    os.environ.get("THAI_FONT_REGULAR", ""),
    "/usr/share/fonts/opentype/tlwg/Loma.otf",
    "/usr/share/fonts/truetype/tlwg/Loma.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf",
]

# Brand colours
GREEN = (6, 199, 85)        # LINE-like green
DARK = (17, 24, 39)
INK = (31, 41, 55)
WHITE = (255, 255, 255)
CREAM = (255, 248, 231)
YELLOW = (255, 214, 10)
MUTED = (107, 114, 128)

W, H = 1080, 1920  # 9:16 for TikTok / Reels / Shorts


def _first_existing(paths: list[str]) -> str:
    for p in paths:
        if p and Path(p).is_file():
            return p
    raise FileNotFoundError("No Thai font found; install fonts-tlwg-loma-otf or set THAI_FONT_BOLD")


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    path = _first_existing(FONT_CANDIDATES if bold else FONT_REGULAR_CANDIDATES)
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


_EMOJI = re.compile("[\U0001F000-\U0001FFFF☀-➿⬀-⯿️‍⃣]")


def clean(text: str) -> str:
    """Drop emoji (the Thai font can't draw them) and squeeze spaces."""
    return re.sub(r"[ \t]+", " ", _EMOJI.sub("", text)).strip()


def _clusters(text: str) -> list[str]:
    """Split into units that must not be broken: a base char plus its combining marks."""
    out: list[str] = []
    for ch in text:
        if out and unicodedata.combining(ch):
            out[-1] += ch
        else:
            out.append(ch)
    return out


def wrap(text: str, f: ImageFont.FreeTypeFont, max_width: int, break_words: bool = True) -> list[str] | None:
    """Wrap Thai/English text at spaces. A chunk wider than a line is split by character
    cluster, or, with break_words=False, makes the function return None (so callers can
    try a smaller font instead of cutting a Thai word in half)."""
    lines: list[str] = []
    for paragraph in clean(text).split("\n"):
        line = ""
        for word in re.split(r"(\s+)", paragraph):
            candidate = line + word
            if f.getlength(candidate) <= max_width:
                line = candidate
                continue
            if line.strip():
                lines.append(line.strip())
                line = ""
            word = word.strip()
            if not break_words and f.getlength(word) > max_width:
                return None
            for cluster in _clusters(word):  # word longer than a line: break by cluster
                if f.getlength(line + cluster) > max_width and line:
                    lines.append(line)
                    line = ""
                line += cluster
        lines.append(line.strip())
    return [ln for ln in lines if ln] or [""]


def fit_font(text: str, max_width: int, size: int, max_lines: int, bold: bool = True,
             min_size: int = 36) -> ImageFont.FreeTypeFont:
    """Largest font (<= size) that fits in max_lines without splitting a word."""
    for s in range(size, min_size - 1, -4):
        f = font(s, bold)
        lines = wrap(text, f, max_width, break_words=False)
        if lines is not None and len(lines) <= max_lines:
            return f
    return font(min_size, bold)


def draw_block(d: ImageDraw.ImageDraw, text: str, f, x: int, y: int, max_width: int, fill,
               line_gap: float = 1.35, align: str = "left", max_lines: int | None = None) -> int:
    """Draw wrapped text; returns the y below the block. Pass f as (size, bold) to auto-fit."""
    if isinstance(f, tuple):
        f = fit_font(text, max_width, f[0], max_lines or 3, f[1])
    lines = wrap(text, f, max_width)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip() + "…"
    step = int(f.size * line_gap)
    for ln in lines:
        lx = x + (max_width - f.getlength(ln)) / 2 if align == "center" else x
        d.text((lx, y), ln, font=f, fill=fill)
        y += step
    return y


def _gradient(size: tuple[int, int], top, bottom) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size, top)
    px = ImageDraw.Draw(img)
    for i in range(h):
        t = i / max(h - 1, 1)
        px.line([(0, i), (w, i)], fill=tuple(int(top[k] + (bottom[k] - top[k]) * t) for k in range(3)))
    return img


def _tint(rgb, amount: float) -> tuple[int, int, int]:
    """Mix a colour with white (amount=0.9 -> very light)."""
    return tuple(int(c + (255 - c) * amount) for c in rgb)


def _niche(niche):
    if niche is None:
        from .niches import SELLER
        return SELLER
    return niche


def _brand_bar(d: ImageDraw.ImageDraw, line_id: str, niche) -> None:
    d.rounded_rectangle((60, 60, W - 60, 170), radius=55, fill=WHITE)
    d.text((110, 82), niche.brand, font=font(54), fill=niche.primary)
    if line_id:
        f = font(40, bold=False)
        d.text((W - 110 - f.getlength(f"LINE {line_id}"), 92), f"LINE {line_id}", font=f, fill=MUTED)


# ---- marketing clip scenes ---------------------------------------------------
def scene_hook(hook: str, pain: str, line_id: str, niche=None) -> Image.Image:
    niche = _niche(niche)
    img = _gradient((W, H), DARK, (31, 41, 80))
    d = ImageDraw.Draw(img)
    _brand_bar(d, line_id, niche)
    y = draw_block(d, hook, (120, True), 80, 640, W - 160, YELLOW, align="center", max_lines=4)
    draw_block(d, pain, (64, False), 100, y + 60, W - 200, WHITE, align="center", max_lines=4)
    return img


def scene_input(product: str, line_id: str, niche=None) -> Image.Image:
    niche = _niche(niche)
    img = _gradient((W, H), CREAM, (255, 236, 200))
    d = ImageDraw.Draw(img)
    _brand_bar(d, line_id, niche)
    draw_block(d, niche.scene_input_title, (76, True), 80, 330, W - 160, INK, align="center", max_lines=2)
    d.rounded_rectangle((300, 520, W - 80, 1020), radius=48, fill=niche.primary)  # user's chat bubble
    draw_block(d, product, (64, True), 350, 580, W - 480, WHITE, max_lines=6)
    draw_block(d, "รอไม่ถึง 1 นาที...", font(64, bold=False), 80, 1200, W - 160, MUTED, align="center")
    return img


def scene_output(title: str, caption_lines: list[str], shown: int, line_id: str, niche=None) -> Image.Image:
    niche = _niche(niche)
    img = _gradient((W, H), _tint(niche.primary, 0.92), _tint(niche.primary, 0.82))
    d = ImageDraw.Draw(img)
    _brand_bar(d, line_id, niche)
    d.rounded_rectangle((60, 260, W - 220, H - 260), radius=48, fill=WHITE)  # bot's chat bubble
    x, maxw = 110, W - 380
    label1, label2 = niche.scene_output_labels
    y = draw_block(d, label1, font(50), x, 310, maxw, niche.primary)
    y = draw_block(d, title, (56, True), x, y + 10, maxw, INK, max_lines=4)
    y = draw_block(d, label2, font(50), x, y + 50, maxw, niche.primary)
    for line in caption_lines[:shown]:
        y = draw_block(d, line, (50, False), x, y + 14, maxw, INK, max_lines=3)
    return img


def scene_cta(line_id: str, trial_days: int, niche=None) -> Image.Image:
    niche = _niche(niche)
    img = _gradient((W, H), niche.primary, niche.primary_dark)
    d = ImageDraw.Draw(img)
    y = draw_block(d, niche.cta_headline, (84, True), 80, 460, W - 160, WHITE, align="center", max_lines=2)
    y = draw_block(d, f"ทดลองฟรี {trial_days} วัน", font(110), 80, y + 60, W - 160, YELLOW, align="center")
    top = y + 80
    f1, f2 = font(62), font(84)
    d.rounded_rectangle((120, top, W - 120, top + 300), radius=80, fill=WHITE)
    d.text((W / 2, top + 85), "เพิ่มเพื่อน LINE", font=f1, fill=INK, anchor="mm")
    d.text((W / 2, top + 200), line_id, font=f2, fill=niche.primary, anchor="mm")
    draw_block(d, niche.cta_features, (46, False), 80, top + 400, W - 160, WHITE, align="center", max_lines=2)
    return img


async def encode_video(frames: list[tuple[Image.Image, float]], out_path: Path, fade: float = 0.4,
                       fade_steps: int = 6) -> None:
    """Join still frames into a 720x1280 H.264 MP4 with short crossfades and a silent audio track.

    Memory matters on small servers: instead of an ffmpeg filter graph that decodes every
    input at once, the crossfade frames are blended here and ffmpeg reads one still at a
    time from a concat list (peak memory ~150 MB instead of ~700 MB)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg is not installed")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        entries: list[tuple[str, float]] = []
        step = fade / fade_steps
        for i, (img, dur) in enumerate(frames):
            hold = dur - (fade if i < len(frames) - 1 else 0)
            p = Path(tmp) / f"f{i}.png"
            img.convert("RGB").save(p)
            entries.append((p.name, hold))
            if i < len(frames) - 1:
                nxt = frames[i + 1][0].convert("RGB")
                for k in range(1, fade_steps + 1):
                    q = Path(tmp) / f"f{i}_{k}.png"
                    Image.blend(img.convert("RGB"), nxt, k / (fade_steps + 1)).save(q)
                    entries.append((q.name, step))
        total = sum(d for _, d in entries)
        lines = []
        for name, d in entries:
            lines += [f"file '{name}'", f"duration {d:.3f}"]
        lines.append(f"file '{entries[-1][0]}'")  # concat demuxer needs the last file repeated
        (Path(tmp) / "list.txt").write_text("\n".join(lines) + "\n")
        args = [ffmpeg, "-y", "-loglevel", "error", "-threads", "2",
                "-f", "concat", "-safe", "0", "-i", str(Path(tmp) / "list.txt"),
                "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-vf", "scale=720:1280:flags=lanczos,fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
                "-crf", "23", "-x264-params", "rc-lookahead=10", "-threads", "2",
                "-c:a", "aac", "-shortest", "-movflags", "+faststart", str(out_path)]
        proc = await asyncio.create_subprocess_exec(*args, stderr=asyncio.subprocess.PIPE)
        _, err = await proc.communicate()
        if proc.returncode != 0:
            hint = " (killed: likely out of memory)" if proc.returncode < 0 or proc.returncode == 137 else ""
            raise RuntimeError(f"ffmpeg exit {proc.returncode}{hint}: {err.decode()[-400:]}")


# ---- LINE rich menu and logo -------------------------------------------------
RICH_MENU_SIZE = (2500, 843)


def rich_menu_buttons(niche=None) -> list[tuple[str, str, str]]:
    """(label, sub-label, text the button sends)"""
    niche = _niche(niche)
    return [
        ("วิธีใช้", niche.menu_how_sub, "ช่วยเหลือ"),
        ("สถานะ", "ดูวันหมดอายุ", "สถานะ"),
        ("ชวนเพื่อน", "ฟรีเพิ่ม 7 วัน", "ชวนเพื่อน"),
        ("สมัคร", "จ่ายผ่าน QR", "สมัคร"),
    ]


RICH_MENU_BUTTONS = rich_menu_buttons()


def rich_menu_image(niche=None) -> Image.Image:
    niche = _niche(niche)
    buttons = rich_menu_buttons(niche)
    w, h = RICH_MENU_SIZE
    img = Image.new("RGB", RICH_MENU_SIZE, WHITE)
    d = ImageDraw.Draw(img)
    col = w // len(buttons)
    main = niche.primary
    for i, (label, sub, _) in enumerate(buttons):
        x0 = i * col
        highlight = i == len(buttons) - 1
        bg = main if highlight else (243, 244, 246)
        fg = WHITE if highlight else INK
        d.rounded_rectangle((x0 + 30, 30, x0 + col - 30, h - 30), radius=60, fill=bg)
        cx, cy = x0 + col // 2, 270
        d.ellipse((cx - 110, cy - 110, cx + 110, cy + 110), fill=WHITE if highlight else main)
        d.text((cx, cy), str(i + 1), font=font(130), fill=main if highlight else WHITE, anchor="mm")
        d.text((cx, 520), label, font=fit_font(label, col - 110, 120, 1), fill=fg, anchor="mm")
        d.text((cx, 670), sub, font=fit_font(sub, col - 110, 70, 1, bold=False), fill=fg, anchor="mm")
    return img


def logo_image(size: int = 1040, niche=None) -> Image.Image:
    niche = _niche(niche)
    img = _gradient((size, size), niche.primary, niche.primary_dark)
    d = ImageDraw.Draw(img)
    s = size / 1040
    top, bottom = niche.logo_lines
    d.text((size / 2, size * 0.36), top, font=fit_font(top, int(size * 0.84), int(230 * s), 1), fill=WHITE,
           anchor="mm")
    d.text((size / 2, size * 0.60), bottom, font=fit_font(bottom, int(size * 0.84), int(230 * s), 1),
           fill=YELLOW, anchor="mm")
    d.rounded_rectangle((size * 0.36, size * 0.75, size * 0.64, size * 0.88), radius=int(60 * s), fill=WHITE)
    d.text((size / 2, size * 0.815), "AI", font=font(int(110 * s)), fill=niche.primary, anchor="mm")
    return img
