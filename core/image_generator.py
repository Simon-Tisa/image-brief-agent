from __future__ import annotations

import textwrap
import re
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

from core.llm_client import (
    DEFAULT_OPENROUTER_IMAGE_MODEL,
    get_api_client,
    get_image_generation_settings,
    get_model,
    get_provider,
    save_base64_image,
)
from core.schema import ImageResult, new_id


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GENERATED_DIR = PROJECT_ROOT / "assets" / "generated"
UPLOADS_DIR = PROJECT_ROOT / "assets" / "uploads"
SUPPORTED_UPLOAD_SUFFIXES = {".png", ".jpg", ".jpeg"}


def _ensure_dirs() -> None:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def _load_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_text_safe(
    draw: ImageDraw.ImageDraw,
    position: tuple[int, int],
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int],
) -> None:
    try:
        draw.text(position, text, font=font, fill=fill)
    except UnicodeEncodeError:
        safe_text = text.encode("ascii", "replace").decode("ascii")
        draw.text(position, safe_text, font=font, fill=fill)


def _draw_arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int], fill: tuple[int, int, int]) -> None:
    draw.line([start, end], fill=fill, width=4)
    x, y = end
    draw.polygon([(x, y), (x - 12, y - 7), (x - 12, y + 7)], fill=fill)


def generate_mock_image(prompt: str) -> ImageResult:
    """Generate a local placeholder image for the MVP demo."""
    if not prompt or not prompt.strip():
        raise ValueError("prompt 不能为空")

    _ensure_dirs()
    image_id = new_id("img")
    output_path = GENERATED_DIR / f"{image_id}.png"

    img = Image.new("RGB", (1024, 768), color=(245, 247, 250))
    draw = ImageDraw.Draw(img)
    title_font = _load_font(42)
    body_font = _load_font(22)
    small_font = _load_font(18)

    draw.rectangle([(0, 0), (1024, 96)], fill=(31, 46, 70))
    _draw_text_safe(draw, (40, 28), "Mock Generated Image", title_font, (255, 255, 255))

    draw.rounded_rectangle([(72, 150), (952, 580)], radius=18, fill=(255, 255, 255), outline=(210, 218, 230), width=2)
    draw.rounded_rectangle([(120, 210), (360, 360)], radius=12, fill=(226, 238, 255), outline=(96, 132, 190), width=2)
    draw.rounded_rectangle([(408, 210), (648, 360)], radius=12, fill=(229, 246, 239), outline=(88, 150, 122), width=2)
    draw.rounded_rectangle([(696, 210), (896, 360)], radius=12, fill=(255, 239, 219), outline=(191, 139, 73), width=2)
    _draw_arrow(draw, (368, 285), (398, 285), (80, 98, 120))
    _draw_arrow(draw, (656, 285), (686, 285), (80, 98, 120))

    labels = ["Brief", "Prompt", "Image"]
    label_positions = [(198, 270), (480, 270), (760, 270)]
    for label, position in zip(labels, label_positions):
        _draw_text_safe(draw, position, label, body_font, (31, 46, 70))

    draw.rounded_rectangle([(180, 420), (844, 505)], radius=12, fill=(246, 248, 252), outline=(216, 224, 236), width=1)
    _draw_text_safe(draw, (220, 448), "Human-in-the-loop Image Brief Workflow", body_font, (45, 59, 84))

    prompt_preview = " ".join(prompt.strip().split())[:160]
    wrapped = textwrap.wrap(f"Prompt preview: {prompt_preview}", width=92)
    y = 628
    for line in wrapped[:4]:
        _draw_text_safe(draw, (42, y), line, small_font, (66, 78, 96))
        y += 26

    img.save(output_path)
    return ImageResult(
        image_id=image_id,
        image_path=str(output_path),
        image_url=None,
        prompt_used=prompt,
        mode="mock",
    )


def save_uploaded_image(uploaded_file: BinaryIO, prompt_used: str = "") -> ImageResult:
    """Validate and save a user-uploaded image for evaluation."""
    if uploaded_file is None:
        raise ValueError("未收到上传文件")
    _ensure_dirs()

    filename = getattr(uploaded_file, "name", "")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_UPLOAD_SUFFIXES:
        raise ValueError("仅支持 png、jpg、jpeg 图片文件")

    image_id = new_id("upload")
    output_path = UPLOADS_DIR / f"{image_id}{suffix}"

    try:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img.verify()
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(0)
        with Image.open(uploaded_file) as img:
            img.convert("RGB").save(output_path)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("上传文件不是有效图片，或图片已损坏") from exc

    return ImageResult(
        image_id=image_id,
        image_path=str(output_path),
        image_url=None,
        prompt_used=prompt_used,
        mode="uploaded",
    )


def generate_image_api(prompt: str) -> ImageResult:
    """Generate a real image through the configured image provider."""
    if not prompt or not prompt.strip():
        raise ValueError("prompt 不能为空")
    provider = get_provider("IMAGE_PROVIDER", "openai")
    if provider == "openrouter":
        return generate_image_openrouter(prompt)
    if provider != "openai":
        raise ValueError(f"不支持的图像生成 provider：{provider}")

    _ensure_dirs()

    model, size, quality = get_image_generation_settings()
    client = get_api_client("openai")
    image_id = new_id("img_api")
    output_path = GENERATED_DIR / f"{image_id}.png"

    response = client.images.generate(
        model=model,
        prompt=prompt,
        size=size,
        quality=quality,
    )
    first_image = response.data[0]
    image_b64 = getattr(first_image, "b64_json", None)
    image_url = getattr(first_image, "url", None)
    if image_b64:
        save_base64_image(image_b64, output_path)
        image_path = str(output_path)
    else:
        image_path = None
    if not image_path and not image_url:
        raise RuntimeError("图像生成 API 未返回图片内容。")

    return ImageResult(
        image_id=image_id,
        image_path=image_path,
        image_url=image_url,
        prompt_used=prompt,
        mode="api",
    )


def _get_nested_value(obj: object, *keys: str) -> object | None:
    current = obj
    for key in keys:
        if current is None:
            return None
        if isinstance(current, dict):
            current = current.get(key)
        else:
            current = getattr(current, key, None)
    return current


def _extract_image_url_from_openrouter_message(message: object) -> str | None:
    images = getattr(message, "images", None)
    if not images and isinstance(message, dict):
        images = message.get("images")
    if images:
        first = images[0]
        value = _get_nested_value(first, "image_url", "url")
        if isinstance(value, str) and value:
            return value

    content = getattr(message, "content", None)
    if isinstance(content, str):
        match = re.search(r"(data:image/[^;\s]+;base64,[A-Za-z0-9+/=]+)", content)
        if match:
            return match.group(1)
        match = re.search(r"https?://\S+", content)
        if match:
            return match.group(0).rstrip(")")
    return None


def _openrouter_image_modalities(model: str) -> list[str]:
    image_only_markers = ["seedream", "flux", "image", "wan"]
    normalized = model.lower()
    if any(marker in normalized for marker in image_only_markers):
        return ["image"]
    return ["image", "text"]


def generate_image_openrouter(prompt: str) -> ImageResult:
    """Generate an image through OpenRouter image-capable chat models."""
    _ensure_dirs()
    client = get_api_client("openrouter")
    model = get_model("IMAGE_MODEL", DEFAULT_OPENROUTER_IMAGE_MODEL)
    image_id = new_id("img_or")
    output_path = GENERATED_DIR / f"{image_id}.png"

    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": (
                    "Generate one image for this image-generation prompt. "
                    "Return the image output, not just a text description.\n\n"
                    f"{prompt}"
                ),
            }
        ],
        extra_body={"modalities": _openrouter_image_modalities(model)},
    )
    message = response.choices[0].message
    image_url = _extract_image_url_from_openrouter_message(message)
    image_path = None
    if image_url and image_url.startswith("data:image/"):
        image_b64 = image_url.split(",", 1)[1]
        save_base64_image(image_b64, output_path)
        image_path = str(output_path)
        image_url = None
    if not image_path and not image_url:
        raise RuntimeError(
            "OpenRouter 图像模型未返回图片。请确认 IMAGE_MODEL 支持 image output，例如 google/gemini-2.5-flash-image。"
        )

    return ImageResult(
        image_id=image_id,
        image_path=image_path,
        image_url=image_url,
        prompt_used=prompt,
        mode="api",
    )


def generate_image(prompt: str, mode: str = "mock") -> ImageResult:
    if not prompt or not prompt.strip():
        raise ValueError("prompt 不能为空")
    if mode == "mock":
        return generate_mock_image(prompt)
    if mode == "api":
        return generate_image_api(prompt)
    raise ValueError(f"不支持的图像生成模式：{mode}")
