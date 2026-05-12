from __future__ import annotations

import re
from copy import deepcopy
from typing import Any

from core.llm_client import (
    DEFAULT_BRIEF_MODEL,
    DEFAULT_OPENROUTER_BRIEF_MODEL,
    get_model,
    get_provider,
    parse_structured_response,
)
from core.schema import FieldValue, ImageBrief, TASK_TYPES


TASK_KEYWORDS: dict[str, list[str]] = {
    "academic_figure": ["论文", "学术", "科研", "overview", "模型结构", "医学影像", "graphical abstract"],
    "poster": ["海报", "发布会", "宣传", "科技感", "高级感", "poster"],
    "social_media_cover": ["小红书", "封面", "种草", "笔记", "社媒", "social media"],
    "workflow_diagram": ["流程图", "流程示意图", "工作流", "pipeline", "架构图", "步骤", "业务流程"],
    "icon_or_illustration": ["图标", "icon", "示意图", "logo"],
    "product_mockup": ["产品图", "mockup", "应用界面", "app 展示", "APP 展示", "应用展示"],
}


DEFAULTS: dict[str, dict[str, Any]] = {
    "academic_figure": {
        "use_case": "用于论文或科研展示",
        "target_audience": "学术评审或研究人员",
        "style": "clean academic infographic",
        "tone": "rigorous, minimal, professional",
        "layout": "pipeline or multi-panel layout",
        "color_preference": "white background with medical blue/green accents",
        "aspect_ratio": "16:9",
        "must_have_elements": ["research subject", "method modules", "result comparison"],
        "avoid_elements": [
            "overly decorative",
            "cluttered background",
            "unrealistic anatomy",
            "unreadable text",
        ],
        "success_criteria": [
            "structured",
            "readable",
            "publication-friendly",
            "logical hierarchy",
        ],
    },
    "poster": {
        "use_case": "产品宣传或活动传播",
        "target_audience": "潜在用户或行业受众",
        "style": "premium technology aesthetic",
        "tone": "professional, modern",
        "layout": "hero visual with clear title area",
        "color_preference": "dark blue/purple technology style",
        "aspect_ratio": "4:5",
        "must_have_elements": ["hero visual", "clear title area", "brand-like visual focus"],
        "avoid_elements": ["cartoonish", "cluttered", "cheap stock style"],
        "success_criteria": ["eye-catching", "clear hierarchy", "brand-like", "promotional"],
    },
    "social_media_cover": {
        "use_case": "社媒封面",
        "target_audience": "mobile users",
        "style": "bright, clean, catchy",
        "tone": "friendly, readable",
        "layout": "large title plus central visual",
        "color_preference": "bright clean colors",
        "aspect_ratio": "3:4",
        "must_have_elements": ["large title", "central visual", "clear topic hook"],
        "avoid_elements": ["tiny text", "messy background"],
        "success_criteria": ["readable on mobile", "strong hook", "clear topic"],
    },
    "workflow_diagram": {
        "use_case": "解释流程或系统逻辑",
        "target_audience": "product team or general audience",
        "style": "clean diagram",
        "tone": "clear, structured",
        "layout": "left-to-right flow",
        "color_preference": "light background with consistent accent color",
        "aspect_ratio": "16:9",
        "must_have_elements": ["step blocks", "directional arrows", "logical sequence"],
        "avoid_elements": ["decorative illustration", "ambiguous arrows", "excessive text"],
        "success_criteria": ["clear steps", "logical arrows", "easy to understand"],
    },
    "icon_or_illustration": {
        "use_case": "图标或简洁示意",
        "target_audience": "general users",
        "style": "flat vector icon",
        "tone": "simple, recognizable",
        "layout": "centered object",
        "color_preference": "limited clean color palette",
        "aspect_ratio": "1:1",
        "must_have_elements": ["single recognizable symbol"],
        "avoid_elements": ["complex background", "too many details", "photorealistic clutter"],
        "success_criteria": ["simple", "recognizable", "editable style"],
    },
    "product_mockup": {
        "use_case": "产品展示",
        "target_audience": "potential users or stakeholders",
        "style": "clean product mockup",
        "tone": "polished, practical",
        "layout": "device screen plus feature highlights",
        "color_preference": "neutral background with product accent color",
        "aspect_ratio": "16:9",
        "must_have_elements": ["device screen", "product interface", "feature highlights"],
        "avoid_elements": ["busy background", "unrealistic UI", "unreadable interface text"],
        "success_criteria": ["clear product value", "polished interface", "realistic usage context"],
    },
    "other": {
        "use_case": "待用户确认的图像生成任务",
        "target_audience": "待确认目标用户",
        "style": "clean, professional visual style",
        "tone": "clear, practical",
        "layout": "balanced composition",
        "color_preference": "neutral colors with one accent color",
        "aspect_ratio": "1:1",
        "must_have_elements": ["main subject"],
        "avoid_elements": ["low quality", "cluttered", "unreadable text"],
        "success_criteria": ["clear subject", "usable composition", "matches user intent"],
    },
}


FIELD_KEYWORDS: dict[str, list[str]] = {
    "use_case": ["用于", "用来", "作为", "论文", "科研", "宣传", "发布会", "小红书", "社媒", "展示", "汇报"],
    "style": [
        "高级感",
        "科技感",
        "极简",
        "简洁",
        "扁平",
        "苹果风",
        "赛博",
        "学术",
        "卡通",
        "premium",
        "clean",
        "flat",
        "modern",
        "vector",
    ],
    "layout": [
        "布局",
        "版式",
        "左到右",
        "从左到右",
        "左右",
        "上下",
        "居中",
        "中心",
        "流程",
        "pipeline",
        "多面板",
        "分栏",
        "箭头",
        "架构",
        "hero",
        "标题区",
    ],
    "text_requirement": ["标题", "文字", "文案", "slogan", "标语", "大字", "不要文字", "不需要文字", "无文字"],
    "aspect_ratio": ["16:9", "4:5", "3:4", "1:1", "9:16", "横版", "竖版", "方图", "比例", "尺寸"],
    "must_have_elements": ["包含", "包括", "需要有", "必须有", "要有", "出现", "放上", "加上"],
    "avoid_elements": ["不要", "不需要", "避免", "别"],
    "success_criteria": ["适合", "要求", "希望", "清晰", "可读", "高级", "发表", "醒目", "易懂", "专业"],
}


def _contains_any(text: str, keywords: list[str]) -> bool:
    normalized = text.lower()
    return any(keyword.lower() in normalized for keyword in keywords)


def _detect_task_type(raw_request: str) -> str:
    text = raw_request.lower()
    if any(keyword.lower() in text for keyword in TASK_KEYWORDS["academic_figure"]):
        return "academic_figure"
    if any(keyword.lower() in text for keyword in ["图标", "icon", "logo"]):
        return "icon_or_illustration"
    if "流程" in raw_request and "图标" not in raw_request:
        return "workflow_diagram"
    for task_type, keywords in TASK_KEYWORDS.items():
        if any(keyword.lower() in text for keyword in keywords):
            return task_type
    return "other"


def _field(
    value: str | None,
    source: str,
    confidence: float,
    note: str | None = None,
) -> FieldValue:
    return FieldValue(value=value, source=source, confidence=confidence, note=note)


def _extract_aspect_ratio(raw_request: str) -> str | None:
    match = re.search(r"(\d{1,2})\s*[:：]\s*(\d{1,2})", raw_request)
    if match:
        return f"{match.group(1)}:{match.group(2)}"
    if "横版" in raw_request:
        return "16:9"
    if "竖版" in raw_request:
        return "9:16"
    if "方图" in raw_request or "方形" in raw_request:
        return "1:1"
    return None


def _extract_text_requirement(raw_request: str) -> str | None:
    if not _contains_any(raw_request, FIELD_KEYWORDS["text_requirement"]):
        return None
    no_text_patterns = ["不要文字", "不需要文字", "无文字", "别放文字"]
    if any(pattern in raw_request for pattern in no_text_patterns):
        return "不需要文字"

    title_match = re.search(r"(标题|文案|slogan|标语)(?:为|是|写|：|:)?\s*([^，。；;\n]{1,60})", raw_request, re.I)
    if title_match:
        return f"{title_match.group(1)}：{title_match.group(2).strip()}"
    return "需要文字，但具体内容未完全明确"


def _extract_after_keywords(raw_request: str, keywords: list[str], max_items: int = 6) -> list[str]:
    results: list[str] = []
    for keyword in keywords:
        if keyword not in raw_request:
            continue
        after = raw_request.split(keyword, 1)[1]
        after = re.split(r"[。；;\n]|但是|但|同时|并且", after)[0]
        parts = re.split(r"[、,，/和与及]+", after)
        for part in parts:
            cleaned = part.strip(" ：:。. ，,；;的 ")
            if cleaned and len(cleaned) <= 30 and cleaned not in results:
                results.append(cleaned)
            if len(results) >= max_items:
                return results
    return results


def _extract_style(raw_request: str, default_style: str) -> str | None:
    style_hits = [keyword for keyword in FIELD_KEYWORDS["style"] if keyword.lower() in raw_request.lower()]
    if style_hits:
        return ", ".join(style_hits)
    if "白底" in raw_request:
        return "white background, clean"
    if default_style and default_style.lower() in raw_request.lower():
        return default_style
    return None


def _extract_color(raw_request: str) -> str | None:
    color_words = [
        "白底",
        "黑底",
        "蓝色",
        "绿色",
        "紫色",
        "红色",
        "橙色",
        "渐变",
        "低饱和",
        "高对比",
        "blue",
        "green",
        "purple",
        "white",
        "black",
    ]
    hits = [word for word in color_words if word.lower() in raw_request.lower()]
    return ", ".join(hits) if hits else None


def _extract_layout(raw_request: str) -> str | None:
    hits = [keyword for keyword in FIELD_KEYWORDS["layout"] if keyword.lower() in raw_request.lower()]
    if hits:
        return ", ".join(hits)
    return None


def _extract_use_case(raw_request: str, task_type: str) -> str | None:
    if "论文" in raw_request or "科研" in raw_request or "graphical abstract" in raw_request.lower():
        return "用于论文或科研展示"
    if "小红书" in raw_request or "社媒" in raw_request or "social media" in raw_request.lower():
        return "用于社媒内容传播"
    if "宣传" in raw_request or "发布会" in raw_request or "活动" in raw_request:
        return "用于产品宣传或活动传播"
    if "汇报" in raw_request or "展示" in raw_request:
        return "用于展示或汇报"
    if "用于" in raw_request or "用来" in raw_request or "作为" in raw_request:
        return re.split(r"[，。；;\n]", raw_request)[0].strip()
    return None


def _extract_subject(raw_request: str, task_type: str) -> tuple[str | None, float]:
    text = raw_request
    text = re.sub(r"(标题|文案|slogan|标语)(?:为|是|写|：|:)?\s*[^，。；;\n]{1,60}", "", text, flags=re.I)
    for word in [
        "帮我",
        "请",
        "生成",
        "做一个",
        "做一张",
        "做",
        "画一个",
        "画一张",
        "画",
        "设计",
        "一个",
        "一张",
        "图片",
        "图",
        "海报",
        "封面",
        "概述图",
        "流程图",
        "工作流图",
        "架构图",
        "图标",
        "示意图",
        "logo",
        "高级感",
        "科技感",
        "简洁",
        "简单",
        "极简",
        "扁平风",
        "扁平",
        "风格",
        "一点",
        "需要",
        "想要",
        "适合",
    ]:
        text = text.replace(word, " ")
    text = re.sub(r"[，。；;:：、\n]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = text.strip("的 ")

    generic_only = text.lower() in {"ai", "产品", "高级", "科技", ""}
    if not text or generic_only or len(text.replace(" ", "")) < 2:
        return None, 0.25
    return text[:80], 0.75 if task_type != "other" else 0.6


def _has_explicit_field(raw_request: str, field_name: str) -> bool:
    if field_name == "aspect_ratio":
        return _extract_aspect_ratio(raw_request) is not None or _contains_any(raw_request, FIELD_KEYWORDS[field_name])
    return _contains_any(raw_request, FIELD_KEYWORDS.get(field_name, []))


def _missing_fields(raw_request: str, subject: str | None) -> list[str]:
    missing = []
    checks = {
        "use_case": _extract_use_case(raw_request, "other") is not None,
        "subject": subject is not None,
        "style": _extract_style(raw_request, "") is not None,
        "layout": _extract_layout(raw_request) is not None,
        "text_requirement": _extract_text_requirement(raw_request) is not None,
        "aspect_ratio": _extract_aspect_ratio(raw_request) is not None,
        "must_have_elements": _has_explicit_field(raw_request, "must_have_elements"),
        "avoid_elements": _has_explicit_field(raw_request, "avoid_elements"),
        "success_criteria": _has_explicit_field(raw_request, "success_criteria"),
    }
    for field_name, is_present in checks.items():
        if not is_present:
            missing.append(field_name)
    return missing


def parse_raw_request_to_brief(raw_request: str, mode: str = "mock") -> ImageBrief:
    """Parse a raw image request into an editable ImageBrief.

    The first version is deterministic and rule-based. The `mode` argument is
    reserved for a future LLM-backed parser.
    """
    if not raw_request or not raw_request.strip():
        raise ValueError("raw_request 不能为空")
    if mode == "llm":
        return parse_raw_request_to_brief_llm(raw_request)
    if mode != "mock":
        raise ValueError(f"不支持的需求解析模式：{mode}")

    raw_request = raw_request.strip()
    task_type = _detect_task_type(raw_request)
    defaults = deepcopy(DEFAULTS[task_type])

    subject, subject_confidence = _extract_subject(raw_request, task_type)
    explicit_use_case = _extract_use_case(raw_request, task_type)
    explicit_style = _extract_style(raw_request, defaults["style"])
    explicit_layout = _extract_layout(raw_request)
    explicit_color = _extract_color(raw_request)
    explicit_text = _extract_text_requirement(raw_request)
    explicit_ratio = _extract_aspect_ratio(raw_request)
    explicit_must = _extract_after_keywords(raw_request, FIELD_KEYWORDS["must_have_elements"])
    explicit_avoid = _extract_after_keywords(raw_request, FIELD_KEYWORDS["avoid_elements"])

    inferred_fields: list[str] = []

    def defaulted_field(name: str, explicit_value: str | None, confidence: float = 0.9) -> FieldValue:
        if explicit_value:
            return _field(explicit_value, "user", confidence)
        inferred_fields.append(name)
        return _field(defaults.get(name), "inferred", 0.55, "根据任务类型自动补全")

    brief = ImageBrief(
        task_type=_field(task_type, "user" if task_type != "other" else "default", 0.85 if task_type != "other" else 0.35),
        use_case=defaulted_field("use_case", explicit_use_case),
        target_audience=_field(defaults["target_audience"], "inferred", 0.55, "根据任务类型自动补全"),
        subject=_field(
            subject if subject else "未明确主体，需用户确认",
            "user" if subject else "inferred",
            subject_confidence,
            None if subject else "用户输入中没有稳定可识别的主体",
        ),
        style=defaulted_field("style", explicit_style),
        tone=_field(defaults["tone"], "inferred", 0.55, "根据任务类型自动补全"),
        layout=defaulted_field("layout", explicit_layout),
        color_preference=defaulted_field("color_preference", explicit_color),
        text_requirement=_field(
            explicit_text if explicit_text else "未明确是否需要文字",
            "user" if explicit_text else "default",
            0.85 if explicit_text else 0.2,
        ),
        aspect_ratio=defaulted_field("aspect_ratio", explicit_ratio),
        must_have_elements=explicit_must if explicit_must else list(defaults["must_have_elements"]),
        avoid_elements=explicit_avoid if explicit_avoid else list(defaults["avoid_elements"]),
        success_criteria=list(defaults["success_criteria"]),
        missing_fields=_missing_fields(raw_request, subject),
        inferred_fields=[],
    )

    if not explicit_must:
        inferred_fields.append("must_have_elements")
    if not explicit_avoid:
        inferred_fields.append("avoid_elements")
    if not _has_explicit_field(raw_request, "success_criteria"):
        inferred_fields.append("success_criteria")
    brief.inferred_fields = sorted(set(inferred_fields))
    return brief


def parse_raw_request_to_brief_llm(raw_request: str) -> ImageBrief:
    """Parse an Image Brief with a real LLM and Pydantic structured output."""
    provider = get_provider("LLM_PROVIDER", "openai")
    default_model = DEFAULT_OPENROUTER_BRIEF_MODEL if provider == "openrouter" else DEFAULT_BRIEF_MODEL
    model = get_model("LLM_BRIEF_MODEL", default_model)
    system_prompt = f"""
You are the Image Brief Parser for a human-in-the-loop AI image generation product.
Your job is to make the model's implicit prompt rewrite visible before image generation.

Return a strict ImageBrief object. Requirements:
- task_type must be one of: {", ".join(TASK_TYPES)}.
- Use source="user" only when the raw request explicitly states that field.
- Use source="inferred" or source="default" for system-completed fields.
- Keep missing_fields limited to fields not explicitly specified by the user:
  use_case, subject, style, layout, text_requirement, aspect_ratio,
  must_have_elements, avoid_elements, success_criteria.
- If text is not mentioned, text_requirement.value must be "未明确是否需要文字".
- inferred_fields must list fields you completed from task defaults or reasoning.
- Keep Chinese user-facing values when the original request is Chinese.
- Do not add unsupported task types or extra fields.
""".strip()
    user_content = f"Raw image generation request:\n{raw_request.strip()}"
    brief = parse_structured_response(
        model=model,
        response_model=ImageBrief,
        system_prompt=system_prompt,
        user_content=user_content,
        provider=provider,
    )
    return complete_brief_with_defaults(raw_request, brief)


def _is_blank_value(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, list):
        return len(value) == 0
    return False


def complete_brief_with_defaults(raw_request: str, brief: ImageBrief) -> ImageBrief:
    """Fill empty LLM-produced fields with the deterministic default brief.

    LLMs sometimes correctly identify the user's explicit intent but leave
    inferred fields blank. The confirmation UI should still show a complete
    editable brief, while missing_fields records what the user did not specify.
    """
    fallback = parse_raw_request_to_brief(raw_request, mode="mock")
    completed = brief.model_copy(deep=True)
    inferred_fields = set(completed.inferred_fields)

    for field_name in [
        "use_case",
        "target_audience",
        "subject",
        "style",
        "tone",
        "layout",
        "color_preference",
        "text_requirement",
        "aspect_ratio",
    ]:
        current = getattr(completed, field_name)
        fallback_value = getattr(fallback, field_name)
        if _is_blank_value(current.value):
            setattr(
                completed,
                field_name,
                FieldValue(
                    value=fallback_value.value,
                    source="inferred",
                    confidence=max(0.45, fallback_value.confidence),
                    note="LLM 未返回该字段，系统按任务类型自动补全",
                ),
            )
            inferred_fields.add(field_name)

    if completed.task_type.value == "other" and fallback.task_type.value != "other":
        completed.task_type = FieldValue(
            value=fallback.task_type.value,
            source="inferred",
            confidence=fallback.task_type.confidence,
            note="LLM 未识别明确任务类型，系统规则补全",
        )
        inferred_fields.add("task_type")

    for list_field in ["must_have_elements", "avoid_elements", "success_criteria"]:
        current_list = getattr(completed, list_field)
        fallback_list = getattr(fallback, list_field)
        if not current_list:
            setattr(completed, list_field, list(fallback_list))
            inferred_fields.add(list_field)

    completed.missing_fields = sorted(set(completed.missing_fields) | set(fallback.missing_fields))
    completed.inferred_fields = sorted(inferred_fields | set(fallback.inferred_fields))
    return completed


def build_llm_brief_parser_prompt(raw_request: str) -> str:
    """Build the future LLM parser prompt that asks for strict JSON output."""
    task_type_options = ", ".join(TASK_TYPES)
    return f"""
You are the Image Brief Parser for an AI image generation workflow.
Parse the user's raw request into a strict JSON object compatible with the ImageBrief schema.

Rules:
- Do not invent user intent as fact. Use source="inferred" or source="default" for system-completed values.
- task_type must be one of: {task_type_options}.
- FieldValue format: {{"value": string | number | list | null, "source": "user|inferred|default|edited|system", "confidence": 0-1, "note": string|null}}.
- missing_fields must list fields not explicitly specified by the user.
- inferred_fields must list fields completed by the system.
- Keep all list fields as JSON arrays of strings.
- Return JSON only. No Markdown, no comments.

Required JSON shape:
{{
  "task_type": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "use_case": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "target_audience": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "subject": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "style": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "tone": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "layout": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "color_preference": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "text_requirement": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "aspect_ratio": {{"value": "...", "source": "...", "confidence": 0.0, "note": null}},
  "must_have_elements": [],
  "avoid_elements": [],
  "success_criteria": [],
  "missing_fields": [],
  "inferred_fields": []
}}

User raw request:
{raw_request}
""".strip()
