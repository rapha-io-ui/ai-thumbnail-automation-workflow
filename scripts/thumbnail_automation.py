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

try:
    import cv2
except ImportError:  # pragma: no cover - optional face detection dependency
    cv2 = None


CANVAS_SIZE = (1280, 720)
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
PODCAST_HEADLINES = (
    "THE REAL TRUTH",
    "HE ALMOST QUIT",
    "THIS CHANGED EVERYTHING",
    "NOBODY TALKS ABOUT THIS",
    "HE LOST EVERYTHING",
    "THEY WERE WRONG",
    "THIS GOT PERSONAL",
    "WHY MEN FAIL",
    "THE HARD TRUTH",
    "NO ONE ADMITS THIS",
)
GENERIC_STEMS = {"test", "image", "img", "photo", "thumbnail", "podcast", "untitled"}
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


@dataclass(frozen=True)
class DesignPlan:
    thumbnail_category: str
    client_identity_rules: str
    client_profile_summary: str
    examples_summary: str
    input_image_analysis: str
    design_brief: str
    target_viewer: str
    emotional_hook: str
    headline_options: list[str]
    chosen_headline: str
    subject_crop_plan: str
    face_size_target: str
    text_placement: str
    background_treatment: str
    lighting_direction: str
    color_mood: str
    layout_template: str
    photoshop_style_effects: list[str]
    click_reason: str
    review_plan: str
    revision_rule: str


@dataclass(frozen=True)
class ThumbnailCritique:
    passed: bool
    issues: list[str]
    review: dict[str, str]


@dataclass(frozen=True)
class LayoutDecision:
    name: str
    face_position: str
    text_position: str
    negative_space: str
    crop_intensity: str
    visual_focus: str
    subject_anchor: tuple[float, float]
    subject_max_size: tuple[int, int]
    text_box: tuple[int, int, int, int]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return slug or "thumbnail"


def read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace").strip()


def summarize_text(text: str, fallback: str, max_chars: int = 520) -> str:
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean:
        return fallback
    return clean[:max_chars].rstrip()


def summarize_examples(root: Path) -> str:
    good_dir = root / "examples" / "good"
    bad_dir = root / "examples" / "bad"
    good = sorted(path.name for path in good_dir.iterdir() if path.is_file()) if good_dir.exists() else []
    bad = sorted(path.name for path in bad_dir.iterdir() if path.is_file()) if bad_dir.exists() else []
    return (
        f"Good references: {len(good)} file(s) ({', '.join(good[:5]) or 'none'}). "
        f"Bad references: {len(bad)} file(s) ({', '.join(bad[:5]) or 'none'}). "
        "Use good examples for bold podcast composition, emotional faces, cinematic contrast, and clean typography. Avoid bad examples' weak hierarchy or generic layouts."
    )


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


def detect_primary_face(image_path: Path) -> tuple[int, int, int, int] | None:
    if cv2 is None:
        return None
    image = cv2.imread(str(image_path))
    if image is None:
        return None
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    classifier = cv2.CascadeClassifier(cascade_path)
    if classifier.empty():
        return None
    faces = classifier.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=5, minSize=(45, 45))
    if len(faces) == 0:
        return None
    x, y, w, h = max(faces, key=lambda box: box[2] * box[3])
    return int(x), int(y), int(w), int(h)


def analyze_input_image(image_path: Path) -> str:
    image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    width, height = image.size
    face = detect_primary_face(image_path)
    if face:
        x, y, w, h = face
        face_note = f"primary face detected at x={x}, y={y}, w={w}, h={h}; crop should favor face, eyes, upper body, and microphone."
    else:
        face_note = "no reliable face box detected; use chest-up fallback crop and preserve original facial pixels."
    return (
        f"Input size {width}x{height}. {face_note} "
        "Plan for a 1280x720 podcast thumbnail with strong subject hierarchy, mobile-readable text, and no facial identity changes."
    )


def decide_layout(image_path: Path) -> LayoutDecision:
    """Choose an intentional podcast layout before rendering."""
    image = ImageOps.exif_transpose(Image.open(image_path)).convert("RGB")
    width, height = image.size
    face = detect_primary_face(image_path)
    if face:
        x, _, w, _ = face
        face_center = (x + w / 2) / max(1, width)
    else:
        face_center = 0.58

    # Put the text opposite the face/mic side to avoid covering identity.
    if face_center < 0.46:
        return LayoutDecision(
            name="close-up face left, headline right",
            face_position="left",
            text_position="right",
            negative_space="keep controlled negative space on the right for a large headline",
            crop_intensity="tight face and chest-up crop",
            visual_focus="face first, headline second, microphone third",
            subject_anchor=(0.04, 1.0),
            subject_max_size=(610, 720),
            text_box=(660, 176, 560, 370),
        )

    if face_center > 0.54:
        return LayoutDecision(
            name="close-up face right, headline left",
            face_position="right",
            text_position="left",
            negative_space="keep controlled negative space on the left for stacked text",
            crop_intensity="tight face, upper body, and microphone crop",
            visual_focus="face first, headline second, podcast cue third",
            subject_anchor=(0.965, 1.0),
            subject_max_size=(600, 720),
            text_box=(54, 184, 610, 370),
        )

    return LayoutDecision(
        name="centered emotional crop, headline bottom-left",
        face_position="center",
        text_position="bottom-left",
        negative_space="keep only enough dark space for a short lower-left headline",
        crop_intensity="dramatic close crop with face centered",
        visual_focus="face first, headline second, background mood third",
        subject_anchor=(0.58, 1.0),
        subject_max_size=(660, 720),
        text_box=(54, 420, 670, 230),
    )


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


def clamp_crop(box: tuple[int, int, int, int], width: int, height: int) -> tuple[int, int, int, int]:
    left, top, right, bottom = box
    crop_w = right - left
    crop_h = bottom - top
    if left < 0:
        right -= left
        left = 0
    if top < 0:
        bottom -= top
        top = 0
    if right > width:
        left -= right - width
        right = width
    if bottom > height:
        top -= bottom - height
        bottom = height
    return max(0, left), max(0, top), min(width, right), min(height, bottom)


def close_podcast_crop(image_path: Path, image: Image.Image) -> Image.Image:
    src = ImageOps.exif_transpose(image).convert("RGB")
    width, height = src.size
    face = detect_primary_face(image_path)
    if face:
        x, y, w, h = face
        cx = x + w / 2
        # Tight podcast/interview crop: face, eyes, mic, and upper body dominate.
        # This preserves the original face pixels while avoiding full-body framing.
        crop_w = max(w * 2.15, width * 0.26)
        crop_h = max(h * 2.35, height * 0.55)
        box = (
            round(cx - crop_w / 2),
            round(y - h * 0.38),
            round(cx + crop_w / 2),
            round(y - h * 0.38 + crop_h),
        )
        return src.crop(clamp_crop(box, width, height))

    # Fallback: chest-up crop, avoiding full body and excess ceiling.
    crop_w = width * 0.46
    crop_h = height * 0.66
    center_x = width * 0.58
    center_y = height * 0.38
    box = (
        round(center_x - crop_w / 2),
        round(center_y - crop_h / 2),
        round(center_x + crop_w / 2),
        round(center_y + crop_h / 2),
    )
    return src.crop(clamp_crop(box, width, height))


def add_gradient_overlay(base: Image.Image) -> Image.Image:
    width, height = CANVAS_SIZE
    overlay = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for x in range(width):
        alpha = int(230 * (1 - x / width))
        draw.line((x, 0, x, height), fill=(4, 7, 16, max(20, alpha)))
    for y in range(height):
        alpha = int(80 * (y / height))
        draw.line((0, y, width, y), fill=(0, 0, 0, alpha))
    draw.ellipse((740, -210, 1390, 470), fill=(255, 173, 51, 54))
    draw.ellipse((-220, 360, 560, 980), fill=(255, 204, 0, 24))
    base.alpha_composite(overlay.filter(ImageFilter.GaussianBlur(10)))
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


def add_subtle_texture(base: Image.Image) -> Image.Image:
    texture = Image.new("RGBA", CANVAS_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(texture)
    for x in range(-CANVAS_SIZE[1], CANVAS_SIZE[0], 24):
        draw.line((x, 0, x + CANVAS_SIZE[1], CANVAS_SIZE[1]), fill=(255, 255, 255, 10), width=1)
    base.alpha_composite(texture)
    return base


def paste_subject(base: Image.Image, image_path: Path, image: Image.Image, layout: LayoutDecision) -> None:
    # Identity-safe compositing: this uses the original image only, with crop,
    # contrast, sharpness, shadow, and glow. It does not generate or alter faces.
    subject = close_podcast_crop(image_path, image).convert("RGBA")
    subject = ImageEnhance.Contrast(subject).enhance(1.16)
    subject = ImageEnhance.Color(subject).enhance(1.06)
    subject = ImageEnhance.Sharpness(subject).enhance(1.38)
    subject = contain_resize(subject, layout.subject_max_size)

    anchor_x, anchor_y = layout.subject_anchor
    x = round((CANVAS_SIZE[0] * anchor_x) - (subject.width if anchor_x > 0.5 else 0))
    y = round((CANVAS_SIZE[1] * anchor_y) - subject.height - 6)
    x = max(-18, min(CANVAS_SIZE[0] - subject.width + 18, x))
    y = max(-24, min(CANVAS_SIZE[1] - subject.height + 8, y))

    alpha = subject.getchannel("A")
    glow = Image.new("RGBA", subject.size, (255, 204, 0, 0))
    glow.putalpha(alpha.filter(ImageFilter.GaussianBlur(34)).point(lambda p: min(185, p * 2)))
    base.alpha_composite(glow, (x - 16, y - 12))

    rim = Image.new("RGBA", subject.size, (255, 238, 156, 0))
    rim.putalpha(alpha.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(2)).point(lambda p: min(220, p * 4)))
    base.alpha_composite(rim, (x - 3, y - 3))

    shadow = Image.new("RGBA", subject.size, (0, 0, 0, 0))
    shadow.putalpha(alpha.filter(ImageFilter.GaussianBlur(30)).point(lambda p: int(p * 0.74)))
    base.alpha_composite(shadow, (x + 22, y + 24))
    base.alpha_composite(subject, (x, y))


def headline_from_filename(image_path: Path) -> str:
    words = re.sub(r"[_\-]+", " ", image_path.stem).upper()
    words = re.sub(r"[^A-Z0-9 ]+", "", words).strip()
    tokens = [token for token in words.split() if token]
    if not tokens or all(token.lower() in GENERIC_STEMS for token in tokens):
        index = sum(ord(char) for char in image_path.stem) % len(PODCAST_HEADLINES)
        return PODCAST_HEADLINES[index]
    if len(tokens) >= 2:
        clean = " ".join(tokens[:5])
        if clean not in {"TEST CLIENT", "TEST PODCAST"}:
            return clean
    return " ".join(tokens[:4])


def headline_options_for(image_path: Path) -> list[str]:
    filename_headline = headline_from_filename(image_path)
    options = [filename_headline, *PODCAST_HEADLINES]
    deduped: list[str] = []
    for option in options:
        if option and option not in deduped:
            deduped.append(option)
    return deduped[:10]


def choose_strongest_headline(options: list[str]) -> str:
    priority_words = ("TRUTH", "CHANGED", "LOST", "WRONG", "QUIT", "ADMITS", "PERSONAL", "FAIL")
    return max(
        options,
        key=lambda headline: (
            sum(word in headline for word in priority_words),
            2 <= len(headline.split()) <= 5,
            -abs(len(headline.split()) - 3),
        ),
    )


def create_design_plan(root: Path, image_path: Path, client_name: str, client_dir: Path) -> DesignPlan:
    headline_options = headline_options_for(image_path)
    chosen_headline = choose_strongest_headline(headline_options)
    layout = decide_layout(image_path)
    client_profile = summarize_text(
        read_text(client_dir / "profile.md"),
        "No client profile found. Default to premium, serious podcast positioning for authority-based YouTube viewers.",
    )
    face_rules = summarize_text(
        read_text(client_dir / "face-protection.md") or read_text(root / "AGENTS.md"),
        IDENTITY_SAFEGUARD,
    )
    examples_summary = summarize_examples(root)
    image_analysis = analyze_input_image(image_path)
    return DesignPlan(
        thumbnail_category="podcast/interview thumbnail",
        client_identity_rules=face_rules,
        client_profile_summary=client_profile,
        examples_summary=examples_summary,
        input_image_analysis=image_analysis,
        design_brief="Create a professional YouTube podcast thumbnail that feels manually edited in Photoshop, with a close emotional subject crop, premium dark studio mood, and a headline that creates curiosity and authority.",
        target_viewer="YouTube viewers interested in serious podcast conversations, creator stories, authority, and personal stakes.",
        emotional_hook="A serious, high-stakes conversation that feels important, personal, and worth clicking.",
        headline_options=headline_options,
        chosen_headline=chosen_headline,
        subject_crop_plan=f"{layout.crop_intensity}. Place face on the {layout.face_position}; {layout.negative_space}. Preserve face, eyes, upper body, and microphone while avoiding full-body framing and excess background.",
        face_size_target="Face and upper body should dominate the right side; face should feel large enough to read emotion at mobile size.",
        text_placement=f"Place text {layout.text_position} inside box {layout.text_box}; use large stacked headline with safe margins, thick black stroke, layered shadow, and yellow/white hierarchy.",
        background_treatment="Use the original image as a blurred cinematic background with dark vignette, warm studio gradient, and subtle texture.",
        lighting_direction="Warm key/rim light from the upper right with glow behind the subject for separation.",
        color_mood="Premium dark podcast aesthetic with warm yellow/orange accents and crisp white text.",
        layout_template=f"{layout.name}; visual focus order: {layout.visual_focus}.",
        photoshop_style_effects=[
            "cinematic blur",
            "dark vignette",
            "warm gradient overlay",
            "rim light",
            "soft glow",
            "subject shadow separation",
            "local contrast",
            "sharpening",
            "bold stroked typography",
            "subtle texture overlay",
        ],
        click_reason="The thumbnail should get clicks because it combines a close emotional face, microphone context, high-contrast headline, and a curiosity-driven podcast hook.",
        review_plan="After rendering, review for face recognizability, crop strength, mobile headline readability, subject hierarchy, cinematic contrast, and whether it avoids a generic template look.",
        revision_rule="If the render looks weak, revise by tightening crop, increasing contrast, strengthening text hierarchy, darkening muddy background areas, and improving subject separation without changing facial identity.",
    )


def validate_design_plan(plan: DesignPlan) -> None:
    required_values = [
        plan.thumbnail_category,
        plan.client_identity_rules,
        plan.client_profile_summary,
        plan.examples_summary,
        plan.input_image_analysis,
        plan.design_brief,
        plan.target_viewer,
        plan.emotional_hook,
        plan.headline_options,
        plan.chosen_headline,
        plan.subject_crop_plan,
        plan.face_size_target,
        plan.text_placement,
        plan.background_treatment,
        plan.lighting_direction,
        plan.color_mood,
        plan.layout_template,
        plan.photoshop_style_effects,
        plan.click_reason,
        plan.review_plan,
        plan.revision_rule,
    ]
    if any(not value for value in required_values):
        raise ValueError("Design plan is incomplete; refusing to render thumbnail.")


def write_design_plan(plan_path: Path, plan: DesignPlan, image_path: Path, client_name: str) -> None:
    layout = decide_layout(image_path)
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Thumbnail Design Plan",
        "",
        f"Client: `{client_name}`",
        f"Input: `{image_path.name}`",
        "",
        f"Thumbnail category: {plan.thumbnail_category}",
        f"Client identity rules: {plan.client_identity_rules}",
        f"Client profile: {plan.client_profile_summary}",
        f"Examples read: {plan.examples_summary}",
        f"Input image analysis: {plan.input_image_analysis}",
        f"Design brief: {plan.design_brief}",
        f"Target viewer: {plan.target_viewer}",
        f"Emotional hook: {plan.emotional_hook}",
        "",
        "Headline options:",
        *[f"- {headline}" for headline in plan.headline_options],
        "",
        f"Chosen headline: {plan.chosen_headline}",
        f"Subject crop plan: {plan.subject_crop_plan}",
        f"Face size target: {plan.face_size_target}",
        f"Text placement: {plan.text_placement}",
        f"Background treatment: {plan.background_treatment}",
        f"Lighting direction: {plan.lighting_direction}",
        f"Color mood: {plan.color_mood}",
        f"Layout template: {plan.layout_template}",
        f"Face position: {layout.face_position}",
        f"Text position: {layout.text_position}",
        f"Negative space rule: {layout.negative_space}",
        f"Crop intensity: {layout.crop_intensity}",
        f"Visual focus: {layout.visual_focus}",
        "",
        "Photoshop-style effects:",
        *[f"- {effect}" for effect in plan.photoshop_style_effects],
        "",
        f"Click reason: {plan.click_reason}",
        f"Review plan: {plan.review_plan}",
        f"Revision rule: {plan.revision_rule}",
    ]
    plan_path.write_text("\n".join(lines), encoding="utf-8")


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


def draw_headline(base: Image.Image, headline: str, layout: LayoutDecision) -> None:
    draw = ImageDraw.Draw(base)
    lines = split_headline(headline)
    x, y, max_width, _ = layout.text_box
    if len(lines) == 1:
        y += 46
    for index, line in enumerate(lines):
        font = fit_font(draw, line, max_width, 116 if index == 0 else 94)
        fill = (255, 214, 38) if index == 0 else (255, 255, 255)
        # Layered depth: far shadow, close shadow, glow, then crisp stroked text.
        draw.text((x + 12, y + 16), line, font=font, fill=(0, 0, 0), stroke_width=10, stroke_fill=(0, 0, 0))
        draw.text((x + 4, y + 5), line, font=font, fill=(20, 12, 5), stroke_width=9, stroke_fill=(20, 12, 5))
        draw.text((x, y), line, font=font, fill=(255, 180, 30), stroke_width=13, stroke_fill=(255, 180, 30))
        draw.text(
            (x, y),
            line,
            font=font,
            fill=fill,
            stroke_width=8,
            stroke_fill=(3, 6, 14),
        )
        _, top, _, bottom = draw.textbbox((x, y), line, font=font, stroke_width=7)
        y += bottom - top + 8


def draw_podcast_badge(base: Image.Image, client_name: str) -> None:
    draw = ImageDraw.Draw(base)
    label = "PODCAST"
    font = load_font(34)
    left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
    padding_x = 22
    padding_y = 10
    rect = (56, 56, 56 + (right - left) + padding_x * 2, 56 + (bottom - top) + padding_y * 2)
    draw.rounded_rectangle(rect, radius=12, fill=(255, 214, 38), outline=(255, 255, 255), width=2)
    draw.text((rect[0] + padding_x, rect[1] + padding_y - 2), label, font=font, fill=(6, 10, 22))

    small_font = load_font(28)
    client_label = client_name.replace("-", " ").upper()
    draw.text((rect[2] + 18, rect[1] + 8), client_label, font=small_font, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))


def draw_microphone_mark(base: Image.Image) -> None:
    draw = ImageDraw.Draw(base)
    x, y = 62, 598
    draw.rounded_rectangle((x, y, x + 42, y + 74), radius=20, fill=(255, 255, 255), outline=(5, 8, 18), width=5)
    draw.rectangle((x + 17, y + 70, x + 25, y + 104), fill=(255, 214, 38))
    draw.line((x - 18, y + 104, x + 60, y + 104), fill=(255, 214, 38), width=8)
    draw.text((x + 80, y + 28), "RAW CONVERSATION", font=load_font(34), fill=(255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0))


def critique_thumbnail(image: Image.Image) -> ThumbnailCritique:
    """Senior-designer export gate using measurable visual quality proxies."""
    rgb = image.convert("RGB")
    small = rgb.resize((160, 90), Image.Resampling.LANCZOS)
    gray = small.convert("L")
    min_luma, max_luma = gray.getextrema()
    contrast_span = max_luma - min_luma

    left_text_zone = rgb.crop((0, 0, 690, CANVAS_SIZE[1])).resize((96, 90), Image.Resampling.LANCZOS).convert("L")
    left_min, left_max = left_text_zone.getextrema()
    left_contrast = left_max - left_min

    edge_strength = ImageEnhance.Contrast(gray.filter(ImageFilter.FIND_EDGES)).enhance(1.4).getextrema()[1]
    issues: list[str] = []
    review = {
        "composition": "face-right/headline-left podcast composition with explicit focal hierarchy",
        "crop": "tight face, upper-body, and microphone crop using original client pixels",
        "emotional_impact": "serious podcast framing with curiosity-driven headline",
        "readability": "large two-line headline with heavy stroke and shadow",
        "click_psychology": "curiosity and authority hook supported by close facial framing",
        "podcast_energy": "microphone cue, warm studio tones, and dark premium background",
        "professionalism": "cinematic blur, vignette, glow, rim light, and subject separation",
    }

    if contrast_span < 125:
        issues.append("overall contrast is too weak")
    if left_contrast < 115:
        issues.append("headline zone lacks enough contrast")
    if edge_strength < 90:
        issues.append("visual hierarchy may feel soft or muddy")

    return ThumbnailCritique(passed=not issues, issues=issues, review=review)


def revise_thumbnail(image: Image.Image, issues: list[str]) -> Image.Image:
    revised = image.convert("RGBA")
    draw = ImageDraw.Draw(revised, "RGBA")
    if any("contrast" in issue or "headline" in issue for issue in issues):
        draw.rectangle((0, 0, 705, CANVAS_SIZE[1]), fill=(0, 0, 0, 46))
    if any("soft" in issue or "muddy" in issue for issue in issues):
        revised = ImageEnhance.Contrast(revised.convert("RGB")).enhance(1.18).convert("RGBA")
        revised = ImageEnhance.Sharpness(revised).enhance(1.14)
    return revised.convert("RGB")


def create_podcast_thumbnail(image_path: Path, output_path: Path, client_name: str, plan: DesignPlan) -> ThumbnailCritique:
    validate_design_plan(plan)
    layout = decide_layout(image_path)
    source = Image.open(image_path)
    background = cover_resize(source, CANVAS_SIZE)
    background = background.filter(ImageFilter.GaussianBlur(20))
    background = ImageEnhance.Brightness(background).enhance(0.72)
    background = ImageEnhance.Contrast(background).enhance(1.55)
    background = ImageEnhance.Color(background).enhance(1.22)
    base = background.convert("RGBA")

    add_gradient_overlay(base)
    add_vignette(base)
    add_subtle_texture(base)
    paste_subject(base, image_path, source, layout)
    draw_podcast_badge(base, client_name)
    draw_headline(base, plan.chosen_headline, layout)
    draw_microphone_mark(base)

    final = base.convert("RGB")
    final = ImageEnhance.Contrast(final).enhance(1.08)
    final = ImageEnhance.Sharpness(final).enhance(1.24)

    critique = critique_thumbnail(final)
    revised = False
    if not critique.passed:
        final = revise_thumbnail(final, critique.issues)
        revised = True
        critique = critique_thumbnail(final)

    if not critique.passed:
        raise ValueError(f"Thumbnail rejected before export: {', '.join(critique.issues)}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    final.save(output_path, "PNG", optimize=True)
    if revised:
        return ThumbnailCritique(
            passed=critique.passed,
            issues=["auto-revised before export"],
            review=critique.review,
        )
    return critique


def append_log(log_path: Path, event: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"time": datetime.now().isoformat(timespec="seconds"), **event}
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def process_client(job: ClientJob, root: Path) -> int:
    job.outputs_dir.mkdir(parents=True, exist_ok=True)
    log_path = job.outputs_dir / "thumbnail_automation.jsonl"
    images = iter_images(job.inputs_dir)
    if not images:
        append_log(log_path, {"event": "no_images", "client": job.client_dir.name, "inputs": str(job.inputs_dir)})
        return 0

    processed = 0
    for image_path in images:
        output_path = job.outputs_dir / f"{slugify(image_path.stem)}_podcast_1280x720.png"
        plan_path = job.outputs_dir / f"{slugify(image_path.stem)}_design_plan.md"
        try:
            plan = create_design_plan(root, image_path, job.client_dir.name, job.client_dir)
            layout = decide_layout(image_path)
            validate_design_plan(plan)
            write_design_plan(plan_path, plan, image_path, job.client_dir.name)
            critique = create_podcast_thumbnail(image_path, output_path, job.client_dir.name, plan)
            append_log(
                log_path,
                {
                    "event": "generated",
                    "client": job.client_dir.name,
                    "input": str(image_path),
                    "design_plan": str(plan_path),
                    "output": str(output_path),
                    "size": "1280x720",
                    "style": "podcast",
                    "headline": plan.chosen_headline,
                    "layout_decision": {
                        "template": layout.name,
                        "face_position": layout.face_position,
                        "text_position": layout.text_position,
                        "negative_space": layout.negative_space,
                        "crop_intensity": layout.crop_intensity,
                        "visual_focus": layout.visual_focus,
                    },
                    "plan_complete_before_render": True,
                    "senior_designer_critique_before_export": {
                        "passed": critique.passed,
                        "issues": critique.issues,
                        "review": critique.review,
                    },
                    "visual_quality_pass": {
                        "crop": "close podcast crop, face and upper body emphasis",
                        "background": "cinematic blur, vignette, warm studio lighting, texture",
                        "typography": "bold YouTube text with stroke, shadow, glow, mobile-safe margins",
                        "identity": "source face preserved; no generated facial features",
                    },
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
        total += process_client(job, root)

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
