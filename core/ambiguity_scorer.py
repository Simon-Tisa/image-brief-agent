from __future__ import annotations

from core.schema import AmbiguityScore, ImageBrief


MISSING_FIELD_WEIGHTS: dict[str, int] = {
    "use_case": 15,
    "subject": 20,
    "style": 15,
    "layout": 10,
    "text_requirement": 15,
    "aspect_ratio": 10,
    "must_have_elements": 15,
    "avoid_elements": 10,
    "success_criteria": 15,
}

REASON_MAP: dict[str, str] = {
    "use_case": "未明确图像使用场景",
    "subject": "未明确图像主体内容",
    "style": "未明确视觉风格方向",
    "layout": "未明确版式结构",
    "text_requirement": "未明确是否需要文字",
    "aspect_ratio": "未明确图像尺寸比例",
    "must_have_elements": "未明确必须出现的元素",
    "avoid_elements": "未明确禁忌项或不希望出现的内容",
    "success_criteria": "未明确生成成功标准",
}


def _level_and_action(score: int) -> tuple[str, str]:
    if score <= 40:
        return "clear", "direct_generate"
    if score <= 70:
        return "medium", "suggest_confirm"
    return "high", "must_confirm"


def score_ambiguity(brief: ImageBrief) -> AmbiguityScore:
    """Calculate ambiguity score from missing fields and confidence signals."""
    score = 0
    reasons: list[str] = []
    applied_weights: dict[str, int] = {}

    missing_fields = set(brief.missing_fields)
    text_value = str(brief.text_requirement.value or "")
    if "未明确" in text_value:
        missing_fields.add("text_requirement")

    for field_name, weight in MISSING_FIELD_WEIGHTS.items():
        if field_name in missing_fields:
            score += weight
            applied_weights[field_name] = weight
            reasons.append(REASON_MAP[field_name])

    if brief.task_type.value == "other":
        score += 15
        applied_weights["task_type_other"] = 15
        reasons.append("任务类型较泛，存在误解风险")

    if brief.subject.confidence < 0.5:
        score += 10
        applied_weights["low_subject_confidence"] = 10
        if "主体识别置信度较低，可能导致生成对象跑偏" not in reasons:
            reasons.append("主体识别置信度较低，可能导致生成对象跑偏")

    score = min(score, 100)
    level, action = _level_and_action(score)
    if level == "clear":
        reasons.append("需求较清晰，可以直接生成，但仍允许用户查看 Brief")
    elif level == "medium":
        reasons.append("需求存在一定模糊性，建议用户确认 Image Brief")
    else:
        reasons.append("需求高度模糊，必须用户确认或补充需求后再生成")

    return AmbiguityScore(
        score=score,
        level=level,
        action=action,
        reasons=reasons,
        missing_field_weights=applied_weights,
    )

