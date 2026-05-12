from __future__ import annotations

from pathlib import Path
from typing import Any

from core.llm_client import (
    DEFAULT_OPENROUTER_PROMPT_MODEL,
    DEFAULT_PROMPT_MODEL,
    get_model,
    get_provider,
    parse_structured_response,
)
from core.schema import DraftPrompt, FinalPrompt, ImageBrief
from utils.json_utils import safe_load_json


PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_PATH = PROJECT_ROOT / "data" / "prompt_templates.json"

UNIFIED_NEGATIVE_KEYWORDS = [
    "low quality",
    "blurry",
    "cluttered",
    "unreadable text",
    "distorted elements",
    "wrong style",
    "excessive decoration",
]

DEFAULT_TEMPLATES: dict[str, dict[str, Any]] = {
    "academic_figure": {
        "style_keywords": ["clean academic infographic", "publication-ready", "white background"],
        "layout_keywords": ["structured layout", "readable labels", "arrows/modules"],
        "quality_keywords": ["journal-friendly", "logical hierarchy", "minimal text"],
        "avoid_keywords": ["decorative clutter", "unrealistic anatomy", "busy background"],
        "default_aspect_ratio": "16:9",
        "prompt_prefix": "Create a clean academic infographic on a white background.",
        "prompt_suffix": "Make it publication-ready, journal-friendly, readable, and free from decorative clutter.",
    },
    "poster": {
        "style_keywords": ["premium technology aesthetic", "polished visual", "brand-like"],
        "layout_keywords": ["strong visual hierarchy", "hero visual", "clear title area"],
        "quality_keywords": ["promotional", "eye-catching", "high-end"],
        "avoid_keywords": ["cheap stock style", "cartoonish", "cluttered"],
        "default_aspect_ratio": "4:5",
        "prompt_prefix": "Create a premium promotional technology poster.",
        "prompt_suffix": "Ensure strong visual hierarchy, a polished hero visual, and a clear title area.",
    },
    "social_media_cover": {
        "style_keywords": ["mobile-friendly", "bright", "clean", "catchy"],
        "layout_keywords": ["large readable title", "central visual focus", "strong hook"],
        "quality_keywords": ["readable on small screens", "clear topic", "shareable"],
        "avoid_keywords": ["tiny text", "messy background", "weak focal point"],
        "default_aspect_ratio": "3:4",
        "prompt_prefix": "Create a mobile-friendly social media cover.",
        "prompt_suffix": "Use a large readable title, clean catchy layout, and a strong visual hook.",
    },
    "workflow_diagram": {
        "style_keywords": ["clean diagram", "minimal", "structured"],
        "layout_keywords": ["modular blocks", "directional arrows", "step-by-step flow"],
        "quality_keywords": ["logical hierarchy", "readable labels", "easy to understand"],
        "avoid_keywords": ["ambiguous arrows", "decorative illustration", "excessive text"],
        "default_aspect_ratio": "16:9",
        "prompt_prefix": "Create a clear workflow diagram with modular blocks.",
        "prompt_suffix": "Use directional arrows, readable labels, and a logical left-to-right hierarchy.",
    },
    "icon_or_illustration": {
        "style_keywords": ["flat vector icon", "simple shape", "editable style"],
        "layout_keywords": ["centered composition", "clear silhouette"],
        "quality_keywords": ["recognizable", "minimal", "balanced"],
        "avoid_keywords": ["complex background", "photorealistic clutter", "too many details"],
        "default_aspect_ratio": "1:1",
        "prompt_prefix": "Create a flat vector icon with a simple recognizable shape.",
        "prompt_suffix": "Keep the silhouette clear, centered, and editable.",
    },
    "product_mockup": {
        "style_keywords": ["clean product mockup", "polished UI", "realistic usage context"],
        "layout_keywords": ["device screen", "feature highlights", "balanced composition"],
        "quality_keywords": ["clear product value", "professional", "presentation-ready"],
        "avoid_keywords": ["unrealistic UI", "busy background", "unreadable interface text"],
        "default_aspect_ratio": "16:9",
        "prompt_prefix": "Create a clean product interface mockup.",
        "prompt_suffix": "Show a polished device screen, feature highlights, and realistic usage context.",
    },
    "other": {
        "style_keywords": ["clean", "professional", "usable"],
        "layout_keywords": ["balanced composition", "clear subject"],
        "quality_keywords": ["high quality", "practical", "clear"],
        "avoid_keywords": ["low quality", "cluttered", "wrong style"],
        "default_aspect_ratio": "1:1",
        "prompt_prefix": "Create a clear professional image based on the confirmed brief.",
        "prompt_suffix": "Keep the subject clear and the composition practical.",
    },
}


def _load_templates() -> dict[str, dict[str, Any]]:
    loaded = safe_load_json(TEMPLATE_PATH, {})
    if not isinstance(loaded, dict):
        return DEFAULT_TEMPLATES
    merged = DEFAULT_TEMPLATES.copy()
    for key, value in loaded.items():
        if isinstance(value, dict):
            merged[key] = {**DEFAULT_TEMPLATES.get(key, {}), **value}
    return merged


def _value(value: Any, fallback: str = "未明确") -> str:
    if value is None:
        return fallback
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) if value else fallback
    text = str(value).strip()
    return text if text else fallback


def _list_text(items: list[str], fallback: str = "none") -> str:
    return ", ".join(item for item in items if item) if items else fallback


def _requires_text(brief: ImageBrief) -> bool:
    value = _value(brief.text_requirement.value, "").lower()
    if not value or "未明确" in value:
        return False
    no_text_markers = ["不需要文字", "不要文字", "无文字", "no text", "without text", "do not add text"]
    return not any(marker.lower() in value for marker in no_text_markers)


def _negative_prompt(avoid_elements: list[str], template: dict[str, Any] | None = None) -> str:
    template_avoid = template.get("avoid_keywords", []) if template else []
    parts = [*avoid_elements, *template_avoid, *UNIFIED_NEGATIVE_KEYWORDS]
    deduped: list[str] = []
    for part in parts:
        text = str(part).strip()
        if text and text.lower() not in {item.lower() for item in deduped}:
            deduped.append(text)
    return ", ".join(deduped)


def generate_draft_prompt(raw_request: str, brief: ImageBrief) -> DraftPrompt:
    """Generate a transparent draft prompt from the system's first brief."""
    task_type = _value(brief.task_type.value, "other")
    template = _load_templates().get(task_type, DEFAULT_TEMPLATES["other"])
    draft_lines = [
        "Draft Prompt based on the initial Image Brief:",
        f"task_type: {task_type}",
        f"use_case: {_value(brief.use_case.value)}",
        f"subject: {_value(brief.subject.value)}",
        f"target_audience: {_value(brief.target_audience.value)}",
        f"style: {_value(brief.style.value)}",
        f"tone: {_value(brief.tone.value)}",
        f"layout: {_value(brief.layout.value)}",
        f"color_preference: {_value(brief.color_preference.value)}",
        f"text_requirement: {_value(brief.text_requirement.value)}",
        f"aspect_ratio: {_value(brief.aspect_ratio.value, template.get('default_aspect_ratio', '1:1'))}",
        f"must_have_elements: {_list_text(brief.must_have_elements)}",
        f"avoid_elements: {_list_text(brief.avoid_elements)}",
        f"success_criteria: {_list_text(brief.success_criteria)}",
        f"raw_request: {raw_request}",
    ]

    user_fields = [
        name
        for name in [
            "task_type",
            "use_case",
            "subject",
            "style",
            "layout",
            "color_preference",
            "text_requirement",
            "aspect_ratio",
        ]
        if getattr(brief, name).source == "user"
    ]
    inferred_fields = brief.inferred_fields or []
    assumptions = [f"{field} 由系统根据任务类型补全" for field in inferred_fields]
    if brief.missing_fields:
        assumptions.append(f"仍需确认字段：{', '.join(brief.missing_fields)}")

    risk_text = "存在误解风险，建议确认关键字段。" if brief.missing_fields else "字段较完整，可直接进入最终 Prompt 规划。"
    strategy = (
        "系统先把用户需求拆成结构化 Brief，再按任务类型补全默认策略。"
        f"用户明确字段：{', '.join(user_fields) if user_fields else '较少'}；"
        f"系统推断字段：{', '.join(inferred_fields) if inferred_fields else '无'}。"
        f"{risk_text}"
    )

    return DraftPrompt(
        draft_prompt="\n".join(draft_lines),
        negative_prompt=_negative_prompt(brief.avoid_elements, template),
        strategy_explanation=strategy,
        assumptions=assumptions,
    )


def generate_final_prompt(
    confirmed_brief: ImageBrief,
    draft_prompt: DraftPrompt | None = None,
    mode: str = "mock",
) -> FinalPrompt:
    """Generate a model-ready English final prompt from the confirmed brief."""
    if mode == "llm":
        try:
            return generate_final_prompt_llm(confirmed_brief, draft_prompt)
        except Exception as exc:
            fallback = generate_final_prompt(confirmed_brief, draft_prompt, mode="mock")
            fallback.changes_from_draft.append(
                f"LLM Prompt Planner failed and fell back to the local rule template: {exc}"
            )
            return fallback
    if mode not in {"mock", "rule"}:
        raise ValueError(f"不支持的 Prompt 规划模式：{mode}")

    templates = _load_templates()
    task_type = _value(confirmed_brief.task_type.value, "other")
    template = templates.get(task_type, templates["other"])
    aspect_ratio = _value(confirmed_brief.aspect_ratio.value, template.get("default_aspect_ratio", "1:1"))

    prompt_sections = [
        template["prompt_prefix"],
        f"Task type: {task_type.replace('_', ' ')}.",
        f"Use case: {_value(confirmed_brief.use_case.value)}.",
        f"Target audience: {_value(confirmed_brief.target_audience.value)}.",
        f"Main subject: {_value(confirmed_brief.subject.value)}.",
        f"Visual style: {_value(confirmed_brief.style.value)}; include {', '.join(template.get('style_keywords', []))}.",
        f"Tone: {_value(confirmed_brief.tone.value)}.",
        f"Layout and composition: {_value(confirmed_brief.layout.value)}; use {', '.join(template.get('layout_keywords', []))}.",
        f"Color preference: {_value(confirmed_brief.color_preference.value)}.",
        (
            f"Text requirements: {_value(confirmed_brief.text_requirement.value)}. "
            + (
                "Use readable labels, legible text, clear typography, and avoid tiny or distorted text."
                if _requires_text(confirmed_brief)
                else "Do not add text unless it is explicitly required."
            )
        ),
        f"Aspect ratio: {aspect_ratio}.",
        f"Must-have elements: {_list_text(confirmed_brief.must_have_elements)}.",
        f"Success criteria: {_list_text(confirmed_brief.success_criteria)}.",
    ]

    changes: list[str]
    if draft_prompt:
        changes = [
            "Converted the draft into a generation-ready English prompt.",
            f"Applied task-specific template: {task_type}.",
            "Expanded negative prompt with unified quality-control constraints.",
        ]
        edited_fields = [
            name
            for name in [
                "task_type",
                "use_case",
                "target_audience",
                "subject",
                "style",
                "tone",
                "layout",
                "color_preference",
                "text_requirement",
                "aspect_ratio",
            ]
            if getattr(confirmed_brief, name).source in {"edited", "user"}
        ]
        if edited_fields:
            changes.append(f"Incorporated confirmed or edited fields: {', '.join(edited_fields)}.")
    else:
        changes = ["Generated from confirmed Image Brief."]

    return FinalPrompt(
        final_prompt="\n".join(section for section in prompt_sections if section),
        negative_prompt=_negative_prompt(confirmed_brief.avoid_elements, template),
        based_on_confirmed_brief=True,
        changes_from_draft=changes,
    )


def generate_final_prompt_llm(
    confirmed_brief: ImageBrief,
    draft_prompt: DraftPrompt | None = None,
) -> FinalPrompt:
    """Generate the final image prompt with an LLM, constrained by the confirmed brief."""
    provider = get_provider("LLM_PROVIDER", "openai")
    default_model = DEFAULT_OPENROUTER_PROMPT_MODEL if provider == "openrouter" else DEFAULT_PROMPT_MODEL
    model = get_model("LLM_PROMPT_MODEL", default_model)
    task_type = _value(confirmed_brief.task_type.value, "other")
    template = _load_templates().get(task_type, DEFAULT_TEMPLATES["other"])
    system_prompt = """
You are the Prompt Strategy Planner for an AI image generation product.
You must convert a confirmed Image Brief into a generation-ready English prompt.

Critical constraints:
- Only use information present in the confirmed Image Brief and the task template.
- Do not invent new subjects, scenes, brands, claims, text, target audience, or style directions.
- Preserve the human-in-the-loop contract: the user's confirmed brief is the source of truth.
- The final_prompt must be in English and structured for image generation.
- The negative_prompt must include user avoid_elements plus quality-control constraints.
- changes_from_draft must explain concrete changes in English or Chinese.
- based_on_confirmed_brief must be true.
""".strip()
    user_content = (
        "Confirmed Image Brief JSON:\n"
        f"{confirmed_brief.model_dump_json(indent=2)}\n\n"
        "Task-specific template JSON:\n"
        f"{template}\n\n"
        "Draft Prompt:\n"
        f"{draft_prompt.draft_prompt if draft_prompt else 'No draft prompt provided.'}"
    )
    final_prompt = parse_structured_response(
        model=model,
        response_model=FinalPrompt,
        system_prompt=system_prompt,
        user_content=user_content,
        provider=provider,
    )
    final_prompt.based_on_confirmed_brief = True
    if not final_prompt.changes_from_draft:
        final_prompt.changes_from_draft = ["Generated by LLM from confirmed Image Brief."]
    return final_prompt
