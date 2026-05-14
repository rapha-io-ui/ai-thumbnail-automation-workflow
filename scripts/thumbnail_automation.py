#!/usr/bin/env python3
"""MVP podcast thumbnail automation.

Processes images from every clients/*/inputs folder and creates one
identity-preserving podcast-style 1280x720 PNG per image in that client's
outputs folder.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
except ImportError as exc:  # pragma: no cover - runtime dependency guard
    raise SystemExit("Missing dependency: Pillow. Install it with: python -m pip install Pillow") from exc


CANVAS_SIZE = (1280, 720)
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
IDENTITY_SAFEGUARD = (
    "Preserve facial identity. Only improve crop, lighting, sharpness, contrast, "
    "background blur, glow, text, and layout. Do not alter facial structure, skin "
    "tone, expression, or replace facial features."
)


@dataclass(frozen=True)
class ClientJob:
    client_dir: Path
    inputs_dir: Path
    outputs_dir: Path


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return slug or "thumbnail"


def iter_client_jobs(root: Path) -> list[ClientJob]:
    clients_dir = root / "clients"
    if not clients_dir.exists():
        return []

    jobs: list[ClientJob] = []
    for client_dir in sorted(path for path in clients_dir.iterdir() if path.is_dir()):
        inputs_dir = client_dir / "inputs"
        if inputs_dir.exists():
            jobs.append(
                ClientJob(
                    client_dir=client_dir,
                    inputs_dir=inputs_dir,
                    outputs_dir=client_dir / "outputs",
                )
            )
    return jobs


def iter_images(inputs_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in inputs_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
    )


def load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def cover_resize(image: Image.Image, size: tuple[int, int]) -> Image.Image:
    src = ImageOps.exif_transpose(image).convert("RGB")
    src_w, src_h = src.size
    target_w, target_h = size
    scale = max(target_w / src_w, target_h / src_h)
    resized = src.resize((round(src_w * scale), round(src_h * scale)), Image.Resampling.LANCZOS)
    left = (resized.width - target_w) // 2
    top = (resized.height - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def contain_resize(image: Image.Image, max_size: tuple[int, int]) -> Image.Image:
    src = ImageOps.exif_transpose(image).convert("RGBA")
    src.thumbnail(max_size, Image.Resampling.LANCZOS)
    return src


def add_gradient_overlay(base: Image.Image) -> Image.Image:
    overlay = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for x in range(CANVAS_SIZE[0]):
        alpha = int(190 * (1 - x / CANVAS_SIZE[0]))
        draw.line((x, 0, x, CANVAS_SIZE[1]), fill=(4, 8, 18, max(35, alpha)))
    base.alpha_composite(overlay)
    return base


def add_vignette(base: Image.Image) -> Image.Image:
    width, height = base.size
    mask = Image.new("L", base.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((-120, -220, width + 120, height + 260), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGBA", base.size, (0, 0, 0, 145))
    base.alpha_composite(Image.composite(Image.new("RGBA", base.size, (0, 0, 0, 0)), dark, ImageOps.invert(mask)))
    return base


def paste_subject(base: Image.Image, image: Image.Image) -> None:
    # Identity-safe compositing: this uses the original image only, with crop,
    # contrast, sharpness, shadow, and glow. It does not generate or alter faces.
    subject = contain_resize(image, (610, 660))
    subject = ImageEnhance.Contrast(subject).enhance(1.10)
    subject = ImageEnhance.Sharpness(subject).enhance(1.22)

    x = CANVAS_SIZE[0] - subject.width - 58
    y = CANVAS_SIZE[1] - subject.height - 28

    alpha = subject.getchannel("A")
    glow = Image.new("RGBA", subject.size, (255, 204, 0, 0))
    glow.putalpha(alpha.filter(ImageFilter.GaussianBlur(28)).point(lambda p: min(150, p * 2)))
    base.alpha_composite(glow, (x - 10, y - 8))

    shadow = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(24)).point(lambda p: int(p * 0.58)))
    base.alpha_composite(shadow, (x + 18, y + 22))
    base.alpha_composite(subject, (x, y))


def headline_from_filename(image_path: Path) -> str:
    words = re.sub(r"[_\-]+", " ", image_path.stem).upper()
    words = re.sub(r"[^A-Z0-9 ]+", "", words).strip()
    tokens = [token for token in words.split() if token]
    if not tokens:
        return "THE REAL STORY"
    if len(tokens) <= 4:
        return " ".join(tokens)
    return " ".join(tokens[:4])


def split_headline(headline: str) -> list[str]:
    tokens = headline.split()
    if len(tokens) <= 2:
        return tokens
    midpoint = (len(tokens) + 1) // 2
    return [" ".join(tokens[:midpoint]), " ".join(tokens[midpoint:])]


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_width: int, start_size: int) -> ImageFont.ImageFont:
    for size in range(start_size, 35, -4):
        font = load_font(size)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font, stroke_width=0)
        if right - left <= max_width:
            return font
    return load_font(36)


def draw_headline(base: Image.Image, headline: str) -> None:
    draw = ImageDraw.Draw(base)
    lines = split_headline(headline)
    x = 62
    y = 170 if len(lines) == 2 else 230
    max_width = 560
    for index, line in enumerate(lines):
        font = fit_font(draw, line, max_width, 104 if index == 0 else 88)
        fill = (255, 214, 38) if index == 0 else (255, 255, 255)
        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill,
            stroke_width=7,
            stroke_fill=(3, 6, 14),
        )
        _, top, _, bottom = draw.textbbox((x, y), line, font=font, stroke_width=7)
        y += bottom - top + 12


def draw_podcast_badge(base: Image.Image, client_name: str) -> None:
    draw = ImageDraw.Draw(base)
    label = f"{client_name.upper()} PODCAST"
    font = load_font(36)
    left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
    padding_x = 22
    padding_y = 10
    rect = (62, 54, 62 + (right - left) + padding_x * 2, 54 + (bottom - top) + padding_y * 2)
    draw.rounded_rectangle(rect, radius=12, fill=(255, 214, 38), outline=(255, 255, 255), width=2)
    draw.text((rect[0] + padding_x, rect[1] + padding_y - 2), label, font=font, fill=(6, 10, 22))


def create_podcast_thumbnail(image_path: Path, output_path: Path, client_name: str) -> None:
    source = Image.open(image_path)
    background = cover_resize(source, CANVAS_SIZE)
    background = background.filter(ImageFilter.GaussianBlur(16))
    background = ImageEnhance.Contrast(background).enhance(1.38)
    background = ImageEnhance.Color(background).enhance(1.18)
    base = background.convert("RGBA")

    add_gradient_overlay(base)
    add_vignette(base)
    paste_subject(base, source)
    draw_podcast_badge(base, client_name)
    draw_headline(base, headline_from_filename(image_path))

    final = ImageEnhance.Sharpness(base.convert("RGB")).enhance(1.16)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final.save(output_path, "PNG", optimize=True)


def append_log(log_path: Path, event: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"time": datetime.now().isoformat(timespec="seconds"), **event}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def process_client(job: ClientJob) -> int:
    job.outputs_dir.mkdir(parents=True, exist_ok=True)
    log_path = job.outputs_dir / "thumbnail_automation.jsonl"
    images = iter_images(job.inputs_dir)
    if not images:
        append_log(log_path, {"event": "no_images", "client": job.client_dir.name, "inputs": str(job.inputs_dir)})
        return 0

    processed = 0
    for image_path in images:
        output_path = job.outputs_dir / f"{slugify(image_path.stem)}_podcast_1280x720.png"
        try:
            create_podcast_thumbnail(image_path, output_path, job.client_dir.name)
            append_log(
                log_path,
                {
                    "event": "generated",
                    "client": job.client_dir.name,
                    "input": str(image_path),
                    "output": str(output_path),
                    "size": "1280x720",
                    "style": "podcast",
                    "identity_safeguard": IDENTITY_SAFEGUARD,
                },
            )
            processed += 1
        except Exception as exc:  # pragma: no cover - keeps batch processing resilient
            append_log(
                log_path,
                {
                    "event": "failed",
                    "client": job.client_dir.name,
                    "input": str(image_path),
                    "error": str(exc),
                    "identity_safeguard": IDENTITY_SAFEGUARD,
                },
            )
    return processed


def run(root: Path) -> int:
    jobs = iter_client_jobs(root)
    if not jobs:
        print(f"No clients/*/inputs folders found under {root}")
        return 0

    total = 0
    for job in jobs:
        total += process_client(job)

    print(f"Generated {total} podcast thumbnail(s).")
    return 0


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create one podcast thumbnail per image in clients/*/inputs.")
    parser.add_argument(
        "--root",
        type=Path,
        default=project_root(),
        help="Project root containing clients/*/inputs folders.",
    )
    parser.add_argument("--watch", action="store_true", help="Keep checking client input folders.")
    parser.add_argument("--interval", type=int, default=10, help="Seconds between checks in watch mode.")
    args = parser.parse_args(list(argv) if argv is not None else None)

    root = args.root.resolve()
    if not args.watch:
        return run(root)

    print(f"Watching {root / 'clients'} for client input images every {args.interval} seconds.")
    while True:
        try:
            run(root)
            time.sleep(max(1, args.interval))
        except KeyboardInterrupt:
            print("Stopped.")
            return 0


if __name__ == "__main__":
    sys.exit(main())
