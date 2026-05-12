from __future__ import annotations

from statistics import mean

from core.llm_client import (
    DEFAULT_EVALUATOR_MODEL,
    DEFAULT_OPENROUTER_EVALUATOR_MODEL,
    get_model,
    get_provider,
    image_file_to_data_url,
    parse_structured_response,
)
from core.schema import DimensionScores, EvaluationResult, FinalPrompt, ImageBrief, ImageResult


COMPOSITION_KEYWORDS = ["clean", "clear", "structured", "hierarchy", "minimal", "modular", "balanced", "whitespace"]
READABILITY_KEYWORDS = ["readable", "legible", "large title", "clear typography", "readable labels", "high contrast"]
USE_CASE_KEYWORDS = {
    "academic_figure": ["publication-ready", "journal-friendly", "white background", "academic"],
    "poster": ["promotional", "visual hierarchy", "hero visual", "brand-like"],
    "social_media_cover": ["mobile-friendly", "readable on small screens", "large readable title", "strong hook"],
    "workflow_diagram": ["step-by-step", "directional arrows", "modular blocks", "logical hierarchy"],
    "icon_or_illustration": ["flat vector icon", "clear silhouette", "centered", "recognizable"],
    "product_mockup": ["product interface", "device screen", "feature highlights", "presentation-ready", "polished UI"],
    "other": ["professional", "clear", "practical"],
}


def _text(value: object) -> str:
    return str(value or "").strip()


def _contains(prompt: str, value: str) -> bool:
    value = value.strip()
    if not value or "未明确" in value:
        return False
    return value.lower() in prompt.lower()


def _keyword_count(prompt: str, keywords: list[str]) -> int:
    text = prompt.lower()
    return sum(1 for keyword in keywords if keyword.lower() in text)


def _score_from_count(count: int, max_count: int, base: float = 2.5) -> float:
    if count <= 0:
        return base
    return min(5.0, base + (count / max_count) * 2.5)


def _has_text_demand(brief: ImageBrief) -> bool:
    value = _text(brief.text_requirement.value)
    if not value or "未明确" in value:
        return False
    no_text_flags = ["不需要文字", "无文字", "不要文字", "no text", "without text"]
    return not any(flag.lower() in value.lower() for flag in no_text_flags)


def _text_requirement_status(brief: ImageBrief) -> str:
    value = _text(brief.text_requirement.value)
    if not value or "未明确" in value:
        return "unspecified"
    no_text_flags = ["不需要文字", "无文字", "不要文字", "no text", "without text"]
    if any(flag.lower() in value.lower() for flag in no_text_flags):
        return "not_applicable"
    return "required"


def _primary_reason(lowest_dimension: str, failure_tags: list[str]) -> str | None:
    if not failure_tags:
        return None
    reason_map = {
        "brief_alignment": "图像与已确认 Image Brief 的整体一致性不足",
        "subject_accuracy": "主体表达不够准确，可能偏离用户核心需求",
        "style_match": "视觉风格与确认后的风格方向不匹配",
        "composition_clarity": "版式或构图清晰度不足",
        "text_readability": "文字或文本策略存在风险，可能影响实际使用",
        "practical_usability": "结果与真实使用场景的适配度不足",
    }
    return reason_map.get(lowest_dimension, "生成结果存在需要优化的问题")


def _build_suggestions(failure_tags: list[str], brief: ImageBrief) -> list[str]:
    suggestions: list[str] = []
    if "brief_mismatch" in failure_tags:
        suggestions.append("强化 use_case、subject 和 success_criteria，减少模型对任务目标的自由发挥。")
    if "subject_deviation" in failure_tags:
        suggestions.append("在 Prompt 开头明确主语，并使用 “The main subject must be...” 约束主体。")
    if "wrong_style" in failure_tags:
        suggestions.append("选择更明确的风格模板，并加入 avoid conflicting styles。")
    if "cluttered_layout" in failure_tags:
        suggestions.append("减少元素数量，强调 clean composition、balanced whitespace 和 clear visual hierarchy。")
    if "low_readability" in failure_tags or "text_error_risk" in failure_tags:
        suggestions.append("如果必须有文字，建议只保留短标题，并强调 large readable title 和 high contrast typography。")
    if "missing_required_elements" in failure_tags:
        suggestions.append("把必须元素拆成短列表，逐项写入 Prompt 的 must-have elements。")
    if "not_publish_ready" in failure_tags:
        suggestions.append("学术图应加强 white background、publication-ready 和 readable labels。")
    if "not_mobile_friendly" in failure_tags:
        suggestions.append("社媒封面应采用 mobile-first layout，并放大标题和核心视觉。")
    if not suggestions:
        suggestions.append("当前结果整体可用，下一轮可微调颜色、标题文案和局部构图。")
    return suggestions[:5]


def _build_diagnosis(scores: DimensionScores, failure_tags: list[str], overall: float, text_status: str = "required") -> str:
    if overall >= 4.2:
        quality = "整体表现优秀，基本符合确认后的 Image Brief。"
    elif overall >= 3.5:
        quality = "整体可用，但仍存在影响稳定交付的细节风险。"
    else:
        quality = "结果需要优化，当前 Prompt 对关键需求的约束仍不充分。"
    tags = "、".join(failure_tags) if failure_tags else "暂无明显失败标签"
    text_label = "不适用" if text_status == "not_applicable" else f"{scores.text_readability:.1f}"
    return (
        f"{quality}六个维度中，Brief 对齐 {scores.brief_alignment:.1f}、主体准确 {scores.subject_accuracy:.1f}、"
        f"风格匹配 {scores.style_match:.1f}、构图清晰 {scores.composition_clarity:.1f}、"
        f"文本适配 {text_label}、实用性 {scores.practical_usability:.1f}。"
        f"当前失败标签：{tags}。"
    )


def evaluate_with_multimodal_llm(
    confirmed_brief: ImageBrief,
    final_prompt: FinalPrompt,
    image_result: ImageResult,
) -> EvaluationResult:
    """Evaluate an image with a multimodal LLM and structured output."""
    provider = get_provider("EVALUATOR_PROVIDER", "openai")
    default_model = DEFAULT_OPENROUTER_EVALUATOR_MODEL if provider == "openrouter" else DEFAULT_EVALUATOR_MODEL
    model = get_model("EVALUATOR_MODEL", default_model)
    if image_result.image_path:
        image_url = image_file_to_data_url(image_result.image_path)
    elif image_result.image_url:
        image_url = image_result.image_url
    else:
        raise ValueError("评测需要 image_path 或 image_url。")

    system_prompt = """
You are a multimodal evaluation agent for an AI image generation product.
Evaluate whether the generated image satisfies the user's confirmed Image Brief.

Return a strict EvaluationResult object:
- Score every dimension from 1 to 5.
- overall_score must be the average of the six dimension scores, rounded to 2 decimals.
- If the confirmed brief explicitly says no text is needed, text_readability should mean
  "text applicability / no unnecessary text risk"; assign a high score when no text is needed
  and do not penalize the image for lacking text.
- Use only supported failure_tags:
  brief_mismatch, subject_deviation, wrong_style, cluttered_layout,
  low_readability, text_error_risk, missing_required_elements,
  not_publish_ready, not_mobile_friendly, not_practical_enough.
- diagnosis must be in Chinese and explain product-facing failure causes.
- suggestions must contain 3 to 5 actionable Chinese suggestions.
- revised_prompt should be an improved English prompt draft when useful.
- evaluator_mode must be "llm".
""".strip()
    user_text = (
        "Confirmed Image Brief JSON:\n"
        f"{confirmed_brief.model_dump_json(indent=2)}\n\n"
        "Final Prompt JSON:\n"
        f"{final_prompt.model_dump_json(indent=2)}\n\n"
        "Image Result JSON:\n"
        f"{image_result.model_dump_json(indent=2)}"
    )
    result = parse_structured_response(
        model=model,
        response_model=EvaluationResult,
        system_prompt=system_prompt,
        user_content=[
            {"type": "input_text", "text": user_text},
            {"type": "input_image", "image_url": image_url},
        ],
        provider=provider,
    )
    result.evaluator_mode = "llm"
    return result


def evaluate_result(
    confirmed_brief: ImageBrief,
    final_prompt: FinalPrompt,
    image_result: ImageResult,
    mode: str = "mock",
) -> EvaluationResult:
    """Evaluate generated image quality against the confirmed Image Brief."""
    if mode == "llm":
        try:
            return evaluate_with_multimodal_llm(confirmed_brief, final_prompt, image_result)
        except Exception as exc:
            fallback = evaluate_result(confirmed_brief, final_prompt, image_result, mode="mock")
            fallback.evaluator_mode = "mock"
            fallback.diagnosis = (
                "多模态 LLM 评测调用失败，系统已自动降级为本地规则评测。"
                f"原始错误：{exc}\n\n{fallback.diagnosis}"
            )
            fallback.suggestions.insert(0, "建议更换支持视觉输入和结构化输出的 OpenRouter 模型后重试 LLM 评测。")
            return fallback
    if mode != "mock":
        raise ValueError(f"不支持的评测模式：{mode}")

    prompt = final_prompt.final_prompt or ""
    task_type = _text(confirmed_brief.task_type.value) or "other"
    subject = _text(confirmed_brief.subject.value)
    style = _text(confirmed_brief.style.value)
    layout = _text(confirmed_brief.layout.value)

    alignment_hits = 0
    for value in [subject, style, layout, _text(confirmed_brief.use_case.value)]:
        alignment_hits += 1 if _contains(prompt, value) else 0
    if confirmed_brief.success_criteria and any(item.lower() in prompt.lower() for item in confirmed_brief.success_criteria):
        alignment_hits += 1
    brief_alignment = _score_from_count(alignment_hits, 5, base=2.4)

    subject_accuracy = 4.6 if _contains(prompt, subject) else 2.6
    if not subject or "未明确" in subject:
        subject_accuracy = 2.4

    style_match = 4.6 if _contains(prompt, style) else _score_from_count(_keyword_count(prompt, style.split(", ")), 3, base=2.4)
    composition_clarity = _score_from_count(_keyword_count(prompt, COMPOSITION_KEYWORDS), 4, base=2.3)

    text_status = _text_requirement_status(confirmed_brief)
    if text_status == "required":
        text_readability = 4.5 if _keyword_count(prompt, READABILITY_KEYWORDS) >= 2 else 2.3
    elif text_status == "not_applicable":
        text_readability = 5.0
    else:
        text_readability = 4.2 if "do not add text" in prompt.lower() or "minimal text" in prompt.lower() or "no text" in prompt.lower() else 4.0

    practical_keywords = USE_CASE_KEYWORDS.get(task_type, USE_CASE_KEYWORDS["other"])
    practical_usability = _score_from_count(_keyword_count(prompt, practical_keywords), 3, base=2.6)

    missing_required = [
        item
        for item in confirmed_brief.must_have_elements
        if item and item.lower() not in prompt.lower()
    ]
    if missing_required:
        brief_alignment = min(brief_alignment, 3.2)

    scores = DimensionScores(
        brief_alignment=round(brief_alignment, 2),
        subject_accuracy=round(subject_accuracy, 2),
        style_match=round(style_match, 2),
        composition_clarity=round(composition_clarity, 2),
        text_readability=round(text_readability, 2),
        practical_usability=round(practical_usability, 2),
    )
    score_dict = scores.model_dump()
    overall = round(mean(score_dict.values()), 2)

    failure_tags: list[str] = []
    if scores.brief_alignment < 3.5:
        failure_tags.append("brief_mismatch")
    if scores.subject_accuracy < 3.5:
        failure_tags.append("subject_deviation")
    if scores.style_match < 3.5:
        failure_tags.append("wrong_style")
    if scores.composition_clarity < 3.5:
        failure_tags.append("cluttered_layout")
    if text_status == "required" and scores.text_readability < 3.5:
        failure_tags.append("low_readability")
        failure_tags.append("text_error_risk")
    if missing_required:
        failure_tags.append("missing_required_elements")
    if task_type == "academic_figure" and scores.practical_usability < 4.0:
        failure_tags.append("not_publish_ready")
    if task_type == "social_media_cover" and scores.practical_usability < 4.0:
        failure_tags.append("not_mobile_friendly")
    if scores.practical_usability < 3.5:
        failure_tags.append("not_practical_enough")

    deduped_tags = list(dict.fromkeys(failure_tags))
    lowest_dimension = min(score_dict, key=score_dict.get)
    suggestions = _build_suggestions(deduped_tags, confirmed_brief)
    revised_prompt = (
        f"{prompt}\n\nRevision focus: "
        + " ".join(suggestion.rstrip("。") for suggestion in suggestions[:3])
    )

    return EvaluationResult(
        overall_score=overall,
        dimension_scores=scores,
        failure_tags=deduped_tags,
        primary_failure_reason=_primary_reason(lowest_dimension, deduped_tags),
        diagnosis=_build_diagnosis(scores, deduped_tags, overall, text_status),
        suggestions=suggestions,
        revised_prompt=revised_prompt,
        evaluator_mode="mock",
    )
