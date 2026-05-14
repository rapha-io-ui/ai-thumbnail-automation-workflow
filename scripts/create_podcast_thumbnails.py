from __future__ import annotations

import json
import math
import shutil
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps


ROOT = Path(r"C:\Users\DC Gaming\Documents\New project 5")
SOURCE_PHOTOS = [
    Path(r"C:\Users\DC Gaming\Downloads\DSC09679.JPG"),
    Path(r"C:\Users\DC Gaming\Downloads\DSC09745.JPG"),
]
INPUTS = ROOT / "inputs"
PROCESSED = INPUTS / "processed"
OUTPUTS = ROOT / "outputs" / "podcast"
LOGS = ROOT / "logs"

W, H = 1280, 720
GOLD = (255, 190, 62)
AMBER = (255, 118, 31)
WHITE = (250, 250, 246)
BLACK = (8, 9, 12)
RED = (220, 42, 35)
CYAN = (42, 214, 245)


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default(size=size)


def cover(img: Image.Image, size: tuple[int, int], focus=(0.5, 0.5)) -> Image.Image:
    tw, th = size
    scale = max(tw / img.width, th / img.height)
    nw, nh = int(img.width * scale), int(img.height * scale)
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    fx, fy = focus
    left = int((nw - tw) * fx)
    top = int((nh - th) * fy)
    left = max(0, min(left, nw - tw))
    top = max(0, min(top, nh - th))
    return resized.crop((left, top, left + tw, top + th))


def fit_height(img: Image.Image, height: int) -> Image.Image:
    width = int(img.width * (height / img.height))
    return img.resize((width, height), Image.Resampling.LANCZOS)


def load_photo(path: Path) -> Image.Image:
    img = Image.open(path)
    return ImageOps.exif_transpose(img).convert("RGB")


def color_grade(img: Image.Image, saturation=1.18, contrast=1.18, brightness=0.96) -> Image.Image:
    img = ImageEnhance.Color(img).enhance(saturation)
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Brightness(img).enhance(brightness)
    return img


def gradient_bg(base: Image.Image, left=(6, 8, 12), right=(56, 27, 11), blur=14) -> Image.Image:
    bg = cover(base, (W, H), focus=(0.5, 0.45)).filter(ImageFilter.GaussianBlur(blur))
    bg = color_grade(bg, 0.8, 1.08, 0.58)
    overlay = Image.new("RGB", (W, H), left)
    px = overlay.load()
    for x in range(W):
        t = x / (W - 1)
        for y in range(H):
            v = y / (H - 1)
            mix = min(1, t * 0.85 + v * 0.18)
            px[x, y] = tuple(int(left[i] * (1 - mix) + right[i] * mix) for i in range(3))
    return Image.blend(bg, overlay, 0.58)


def add_vignette(img: Image.Image, strength=155) -> Image.Image:
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse((-230, -170, W + 230, H + 230), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(120))
    dark = Image.new("RGB", (W, H), BLACK)
    inv = ImageOps.invert(mask).point(lambda p: int(p * strength / 255))
    return Image.composite(dark, img, inv)


def panel_mask(size: tuple[int, int], side: str) -> Image.Image:
    mw, mh = size
    mask = Image.new("L", size, 0)
    d = ImageDraw.Draw(mask)
    d.rounded_rectangle((0, 0, mw, mh), radius=34, fill=255)
    fade = Image.new("L", size, 255)
    fp = fade.load()
    for x in range(mw):
        edge = x if side == "left" else mw - 1 - x
        if edge < 120:
            val = int(255 * edge / 120)
            for y in range(mh):
                fp[x, y] = min(fp[x, y], val)
    return ImageChops.multiply(mask, fade) if False else mask.filter(ImageFilter.GaussianBlur(0.2))


def paste_panel(canvas: Image.Image, photo: Image.Image, box: tuple[int, int, int, int], focus, glow, side="left") -> None:
    x, y, w, h = box
    subject = cover(photo, (w, h), focus=focus)
    subject = color_grade(subject, 1.12, 1.22, 1.02)
    subject = subject.filter(ImageFilter.UnsharpMask(radius=1.2, percent=150, threshold=3))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, w, h), radius=30, fill=255)
    shadow = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((35, 35, w + 35, h + 35), radius=36, fill=(*glow, 100))
    shadow = shadow.filter(ImageFilter.GaussianBlur(32))
    canvas.alpha_composite(shadow, (x - 40, y - 40))
    canvas.paste(subject.convert("RGBA"), (x, y), mask)
    outline = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(outline)
    od.rounded_rectangle((3, 3, w - 4, h - 4), radius=30, outline=(*glow, 220), width=5)
    canvas.alpha_composite(outline, (x, y))


def add_light_bars(img: Image.Image, color=GOLD, opacity=75) -> None:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x in [140, 1030]:
        d.rounded_rectangle((x, 35, x + 18, 690), radius=9, fill=(*color, opacity))
    for y in [72, 644]:
        d.rounded_rectangle((70, y, 1210, y + 10), radius=5, fill=(*color, int(opacity * 0.58)))
    layer = layer.filter(ImageFilter.GaussianBlur(8))
    img.alpha_composite(layer)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt, stroke_width=0)
    return box[2] - box[0], box[3] - box[1]


def draw_centered_text(draw: ImageDraw.ImageDraw, lines, center_x, top, max_width, align="center") -> int:
    y = top
    for text, size, fill, stroke, sw in lines:
        fnt = font(size)
        while text_size(draw, text, fnt)[0] > max_width and size > 34:
            size -= 4
            fnt = font(size)
        tw, th = text_size(draw, text, fnt)
        x = int(center_x - tw / 2) if align == "center" else int(center_x)
        draw.text((x, y), text, font=fnt, fill=fill, stroke_width=sw, stroke_fill=stroke)
        y += th + 12
    return y


def draw_badge(draw: ImageDraw.ImageDraw, text: str, xy, fill=RED) -> None:
    fnt = font(34)
    x, y = xy
    tw, th = text_size(draw, text, fnt)
    draw.rounded_rectangle((x, y, x + tw + 30, y + th + 18), radius=10, fill=fill)
    draw.text((x + 15, y + 8), text, font=fnt, fill=WHITE)


def add_texture(img: Image.Image) -> Image.Image:
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    p = layer.load()
    for y in range(0, H, 3):
        alpha = 12 if y % 6 == 0 else 5
        for x in range(W):
            p[x, y] = (255, 225, 170, alpha)
    return Image.alpha_composite(img, layer)


def make_waveform(draw: ImageDraw.ImageDraw, x0, y0, w, h, color=GOLD) -> None:
    bars = 30
    for i in range(bars):
        t = i / (bars - 1)
        bh = int(h * (0.25 + 0.75 * abs(math.sin(t * math.pi * 3.4))))
        x = x0 + int(t * w)
        draw.rounded_rectangle((x, y0 + (h - bh) // 2, x + 8, y0 + (h + bh) // 2), radius=4, fill=(*color, 190))


def compose_variants(male: Image.Image, female: Image.Image) -> list[Path]:
    variants = []
    specs = [
        ("01_bold_real_talk", "REAL", "TALK", "THE MOMENT IT GOT HONEST", RED),
        ("02_clean_no_filter", "NO", "FILTER", "RAW PODCAST CONFESSION", GOLD),
        ("03_curiosity_what_she_said", "WHAT", "SHE SAID", "CHANGED THE ROOM", CYAN),
        ("04_authority_hard_truth", "HARD", "TRUTH", "PREMIUM PODCAST CUT", AMBER),
        ("05_cinematic_unspoken", "THE", "UNSPOKEN", "CINEMATIC INTERVIEW", RED),
    ]
    for idx, (name, t1, t2, sub, accent) in enumerate(specs):
        base_photo = female if idx in {2, 4} else male
        bg = gradient_bg(base_photo, right=(68, 28, 10) if accent != CYAN else (7, 48, 62))
        canvas = add_vignette(bg).convert("RGBA")
        add_light_bars(canvas, color=GOLD if accent != CYAN else CYAN, opacity=55)
        d = ImageDraw.Draw(canvas)

        if idx == 0:
            paste_panel(canvas, male, (32, 88, 420, 590), (0.50, 0.23), GOLD, "left")
            paste_panel(canvas, female, (828, 80, 420, 600), (0.47, 0.20), RED, "right")
            d.rounded_rectangle((458, 150, 822, 585), radius=24, fill=(5, 7, 10, 205), outline=(*accent, 230), width=4)
            draw_centered_text(d, [(t1, 116, WHITE, BLACK, 5), (t2, 116, accent, BLACK, 5), (sub, 28, WHITE, BLACK, 2)], 640, 205, 330)
            make_waveform(d, 500, 535, 280, 55, GOLD)
        elif idx == 1:
            paste_panel(canvas, male, (690, 54, 510, 626), (0.53, 0.22), GOLD, "right")
            d.rectangle((0, 0, 640, H), fill=(4, 6, 9, 118))
            draw_centered_text(d, [(t1, 144, GOLD, BLACK, 6), (t2, 124, WHITE, BLACK, 6), (sub, 32, WHITE, BLACK, 2)], 330, 158, 540)
            draw_badge(d, "FULL EPISODE", (78, 70), RED)
            make_waveform(d, 82, 608, 430, 52, GOLD)
        elif idx == 2:
            paste_panel(canvas, female, (44, 48, 520, 632), (0.49, 0.18), CYAN, "left")
            d.rounded_rectangle((585, 116, 1210, 610), radius=22, fill=(3, 12, 17, 212), outline=(*CYAN, 220), width=4)
            draw_centered_text(d, [(t1, 126, WHITE, BLACK, 5), (t2, 104, CYAN, BLACK, 5), (sub, 34, WHITE, BLACK, 2)], 895, 190, 560)
            draw_badge(d, "QUESTION", (632, 70), RED)
        elif idx == 3:
            paste_panel(canvas, male, (72, 52, 520, 630), (0.53, 0.22), AMBER, "left")
            paste_panel(canvas, female, (854, 132, 360, 510), (0.50, 0.19), GOLD, "right")
            draw_centered_text(d, [(t1, 130, AMBER, BLACK, 6), (t2, 118, WHITE, BLACK, 6), (sub, 31, WHITE, BLACK, 2)], 690, 176, 390)
            d.line((650, 98, 650, 626), fill=(*GOLD, 160), width=5)
        else:
            paste_panel(canvas, female, (62, 74, 470, 590), (0.49, 0.19), GOLD, "left")
            paste_panel(canvas, male, (738, 86, 470, 578), (0.53, 0.22), RED, "right")
            d.rounded_rectangle((425, 222, 855, 505), radius=28, fill=(8, 6, 5, 218), outline=(*RED, 220), width=4)
            draw_centered_text(d, [(t1, 96, WHITE, BLACK, 5), (t2, 94, RED, BLACK, 5), (sub, 28, WHITE, BLACK, 2)], 640, 260, 380)
            make_waveform(d, 470, 532, 345, 46, GOLD)

        canvas = add_texture(canvas)
        out_png = OUTPUTS / f"{name}.png"
        out_jpg = OUTPUTS / f"{name}.jpg"
        canvas.convert("RGB").save(out_png)
        canvas.convert("RGB").save(out_jpg, quality=95, subsampling=0)
        variants.append(out_png)
    return variants


def main() -> None:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    INPUTS.mkdir(parents=True, exist_ok=True)

    copied = []
    for src in SOURCE_PHOTOS:
        staged = INPUTS / src.name
        if src.exists():
            shutil.copy2(src, staged)
            copied.append(staged)

    male = load_photo(SOURCE_PHOTOS[0])
    female = load_photo(SOURCE_PHOTOS[1])
    outputs = compose_variants(male, female)

    moved = []
    for staged in copied:
        dest = PROCESSED / staged.name
        if dest.exists():
            dest.unlink()
        shutil.move(str(staged), str(dest))
        moved.append(str(dest))

    record = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "workflow": "podcast",
        "source_photos": [str(p) for p in SOURCE_PHOTOS],
        "identity_protection": "faces composited from original photos; no AI face replacement",
        "outputs": [str(p) for p in outputs],
        "processed_inputs": moved,
    }
    with (LOGS / "thumbnail-automation.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
