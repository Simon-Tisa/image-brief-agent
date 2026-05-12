from __future__ import annotations

import base64
import json
import mimetypes
import os
from pathlib import Path
from typing import Any, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)

DEFAULT_BRIEF_MODEL = "gpt-5.4-nano"
DEFAULT_PROMPT_MODEL = "gpt-5.4-mini"
DEFAULT_EVALUATOR_MODEL = "gpt-5.4-mini"
DEFAULT_IMAGE_MODEL = "gpt-image-2"
DEFAULT_OPENROUTER_BRIEF_MODEL = "openai/gpt-4.1-mini"
DEFAULT_OPENROUTER_PROMPT_MODEL = "anthropic/claude-sonnet-4.5"
DEFAULT_OPENROUTER_EVALUATOR_MODEL = "google/gemini-2.5-pro"
DEFAULT_OPENROUTER_IMAGE_MODEL = "google/gemini-2.5-flash-image"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_IMAGE_SIZE = "1024x1024"
DEFAULT_IMAGE_QUALITY = "medium"


class APIConfigurationError(RuntimeError):
    """Raised when a real API mode is requested but credentials are missing."""


def load_runtime_env() -> None:
    load_dotenv()


def get_provider(env_name: str, default: str = "mock") -> str:
    load_runtime_env()
    return os.getenv(env_name, default).strip().lower() or default


def get_model(env_name: str, default: str) -> str:
    load_runtime_env()
    return os.getenv(env_name, default).strip() or default


def get_api_client(provider: str = "openai"):
    """Return an OpenAI-compatible SDK client for OpenAI or OpenRouter."""
    load_runtime_env()
    provider = (provider or "openai").strip().lower()
    if provider == "openrouter":
        api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
        base_url = os.getenv("OPENROUTER_BASE_URL", OPENROUTER_BASE_URL).strip()
    elif provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        base_url = os.getenv("OPENAI_BASE_URL", "").strip()
    else:
        raise APIConfigurationError(f"不支持的 API provider：{provider}")

    if not api_key:
        key_name = "OPENROUTER_API_KEY" if provider == "openrouter" else "OPENAI_API_KEY"
        raise APIConfigurationError(
            f"{key_name} 未配置。请在 .env 中填写对应 API Key，或继续使用 mock 模式。"
        )

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise APIConfigurationError(
            "未安装 openai 依赖。请执行：pip install openai，或重新安装 requirements.txt。"
        ) from exc

    default_headers: dict[str, str] = {}
    if provider == "openrouter":
        referer = os.getenv("OPENROUTER_HTTP_REFERER", "").strip()
        title = os.getenv("OPENROUTER_APP_TITLE", "Image Brief Agent").strip()
        if referer:
            default_headers["HTTP-Referer"] = referer
        if title:
            default_headers["X-OpenRouter-Title"] = title

    if base_url:
        return OpenAI(api_key=api_key, base_url=base_url, default_headers=default_headers or None)
    return OpenAI(api_key=api_key, default_headers=default_headers or None)


def get_openai_client():
    """Backward-compatible helper for direct OpenAI calls."""
    return get_api_client("openai")


def _extract_json(text: str) -> str:
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start >= 0 and end > start:
        return cleaned[start : end + 1]
    return cleaned


def _openrouter_content(user_content: str | list[dict[str, str]]) -> str | list[dict[str, Any]]:
    if isinstance(user_content, str):
        return user_content

    converted: list[dict[str, Any]] = []
    for item in user_content:
        item_type = item.get("type")
        if item_type == "input_text":
            converted.append({"type": "text", "text": item.get("text", "")})
        elif item_type == "input_image":
            converted.append({"type": "image_url", "image_url": {"url": item.get("image_url", "")}})
        else:
            converted.append(item)
    return converted


def _parse_openrouter_structured_response(
    *,
    model: str,
    response_model: type[T],
    system_prompt: str,
    user_content: str | list[dict[str, str]],
) -> T:
    client = get_api_client("openrouter")
    schema = response_model.model_json_schema()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": _openrouter_content(user_content)},
    ]
    try:
        completion = client.chat.completions.create(
            model=model,
            messages=messages,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "strict": True,
                    "schema": schema,
                },
            },
            extra_body={
                "provider": {"require_parameters": True},
                "plugins": [{"id": "response-healing"}],
            },
        )
    except Exception:
        fallback_system_prompt = (
            f"{system_prompt}\n\n"
            "The selected model may not support strict json_schema parameters. "
            "Return JSON only, with no Markdown, no commentary, and no extra fields. "
            f"The JSON must match this schema:\n{json.dumps(schema, ensure_ascii=False)}"
        )
        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": fallback_system_prompt},
                {"role": "user", "content": _openrouter_content(user_content)},
            ],
            extra_body={"plugins": [{"id": "response-healing"}]},
        )
    content = completion.choices[0].message.content or ""
    try:
        return response_model.model_validate_json(content)
    except Exception:
        return response_model.model_validate(json.loads(_extract_json(content)))


def parse_structured_response(
    *,
    model: str,
    response_model: type[T],
    system_prompt: str,
    user_content: str | list[dict[str, str]],
    provider: str = "openai",
) -> T:
    """Call a provider API and parse the result into a Pydantic model."""
    provider = (provider or "openai").strip().lower()
    if provider == "openrouter":
        return _parse_openrouter_structured_response(
            model=model,
            response_model=response_model,
            system_prompt=system_prompt,
            user_content=user_content,
        )

    client = get_api_client("openai")
    response = client.responses.parse(
        model=model,
        input=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        text_format=response_model,
    )
    parsed = getattr(response, "output_parsed", None)
    if parsed is not None:
        return parsed

    output_text = getattr(response, "output_text", "")
    if output_text:
        return response_model.model_validate_json(output_text)
    raise RuntimeError("OpenAI API 未返回可解析的结构化结果。")


def image_file_to_data_url(image_path: str | Path) -> str:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"图片文件不存在：{path}")

    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    image_b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
    return f"data:{mime_type};base64,{image_b64}"


def save_base64_image(image_b64: str, output_path: str | Path) -> None:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(base64.b64decode(image_b64))


def get_image_generation_settings() -> tuple[str, str, str]:
    model = get_model("IMAGE_MODEL", DEFAULT_IMAGE_MODEL)
    size = get_model("IMAGE_SIZE", DEFAULT_IMAGE_SIZE)
    quality = get_model("IMAGE_QUALITY", DEFAULT_IMAGE_QUALITY)
    return model, size, quality
