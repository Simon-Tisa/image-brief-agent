from __future__ import annotations

from core.schema import EvaluationResult, FinalPrompt, ImageBrief


def _value(value: object) -> str:
    return str(value or "").strip()


def optimize_prompt(
    confirmed_brief: ImageBrief,
    final_prompt: FinalPrompt,
    evaluation_result: EvaluationResult,
) -> FinalPrompt:
    """Create a next-round prompt based on evaluation failure tags."""
    tags = set(evaluation_result.failure_tags)
    additions: list[str] = []
    changes: list[str] = []

    if "brief_mismatch" in tags:
        additions.append(
            "Reinforce the confirmed brief: use case is "
            f"{_value(confirmed_brief.use_case.value)}, main subject is {_value(confirmed_brief.subject.value)}, "
            f"success criteria are {', '.join(confirmed_brief.success_criteria)}."
        )
        changes.append("强化 use_case、subject 和 success_criteria。")

    if "subject_deviation" in tags:
        additions.append(f"The main subject must be {_value(confirmed_brief.subject.value)}. Do not replace it with a related but different object.")
        changes.append("在 Prompt 开头明确主体约束。")

    if "wrong_style" in tags:
        additions.append(f"Strictly follow this style: {_value(confirmed_brief.style.value)}; avoid conflicting styles.")
        changes.append("强化 style 字段，并加入 avoid conflicting styles。")

    if "cluttered_layout" in tags:
        additions.append("Use clean composition, fewer elements, clear visual hierarchy, and balanced whitespace.")
        changes.append("降低版式拥挤风险，强调留白与层级。")

    if "low_readability" in tags or "text_error_risk" in tags:
        additions.append("Use a large readable title, high contrast typography, and avoid tiny or distorted text.")
        changes.append("强化文字可读性约束。")

    if "missing_required_elements" in tags:
        additions.append(f"Must include these required elements: {', '.join(confirmed_brief.must_have_elements)}.")
        changes.append("明确列出必须元素。")

    if "not_publish_ready" in tags and confirmed_brief.task_type.value == "academic_figure":
        additions.append("Use a white background, publication-ready design, journal-friendly structure, and vector-style infographic rendering.")
        changes.append("针对学术图补强 publication-ready 要求。")

    if "not_mobile_friendly" in tags and confirmed_brief.task_type.value == "social_media_cover":
        additions.append("Use a mobile-first layout, large title, and make all key content readable on small screens.")
        changes.append("针对社媒封面补强移动端可读性。")

    if not additions:
        additions.append("Keep the confirmed brief unchanged and only refine color balance, spacing, and local visual polish.")
        changes.append("无明显失败标签，仅做局部细化。")

    optimized_prompt = final_prompt.final_prompt.rstrip() + "\n\nNext-round optimization instructions:\n" + "\n".join(
        f"- {item}" for item in additions
    )
    negative_prompt = final_prompt.negative_prompt
    if "wrong_style" in tags and "conflicting styles" not in negative_prompt:
        negative_prompt = f"{negative_prompt}, conflicting styles" if negative_prompt else "conflicting styles"
    if ("low_readability" in tags or "text_error_risk" in tags) and "tiny text" not in negative_prompt:
        negative_prompt = f"{negative_prompt}, tiny text, distorted text" if negative_prompt else "tiny text, distorted text"

    return FinalPrompt(
        final_prompt=optimized_prompt,
        negative_prompt=negative_prompt,
        based_on_confirmed_brief=True,
        changes_from_draft=[*final_prompt.changes_from_draft, *changes],
    )


def generate_next_step_advice(evaluation_result: EvaluationResult) -> list[str]:
    """Generate PM/user-facing next-step advice from failure tags."""
    tags = set(evaluation_result.failure_tags)
    advice: list[str] = []
    if "text_error_risk" in tags or "low_readability" in tags:
        advice.append("建议先确认图中文字内容，复杂文字可改为后期编辑添加。")
    if "missing_required_elements" in tags:
        advice.append("建议减少必须元素数量，或按优先级拆分为主元素和辅助元素。")
    if "wrong_style" in tags:
        advice.append("建议选择更明确的风格模板，避免只写“高级感”等宽泛风格词。")
    if "cluttered_layout" in tags:
        advice.append("建议降低版式复杂度，优先选择结构清晰的布局模板。")
    if "subject_deviation" in tags:
        advice.append("建议用一句话明确主主体，并避免多个主体抢占画面焦点。")
    if "not_mobile_friendly" in tags:
        advice.append("建议对社媒封面增加移动端预览和标题字号风险提示。")
    if "not_publish_ready" in tags:
        advice.append("建议对学术图增加期刊友好模板和标签可读性检查。")
    if not advice:
        advice.append("当前结果可用，建议收集用户评分用于优化默认模板。")
    return advice[:5]

