from core.evaluator import evaluate_result
from core.schema import FieldValue, FinalPrompt, ImageBrief, ImageResult


def _brief_with_text() -> ImageBrief:
    return ImageBrief(
        task_type=FieldValue(value="poster", source="user", confidence=0.9),
        use_case=FieldValue(value="产品宣传", source="user", confidence=0.9),
        subject=FieldValue(value="AI writing tool", source="user", confidence=0.9),
        style=FieldValue(value="premium technology aesthetic", source="user", confidence=0.9),
        layout=FieldValue(value="hero visual with title area", source="user", confidence=0.9),
        text_requirement=FieldValue(value="标题：AI Writing Tool", source="user", confidence=0.9),
        aspect_ratio=FieldValue(value="4:5", source="user", confidence=0.9),
        must_have_elements=["AI writing tool"],
        avoid_elements=["cluttered"],
        success_criteria=["promotional"],
    )


def test_evaluate_result_returns_object() -> None:
    brief = _brief_with_text()
    final_prompt = FinalPrompt(
        final_prompt=(
            "Create a promotional poster. Main subject: AI writing tool. "
            "premium technology aesthetic. hero visual with title area. "
            "Use readable labels and clear typography."
        ),
        negative_prompt="cluttered",
    )
    image = ImageResult(prompt_used=final_prompt.final_prompt, mode="mock")
    result = evaluate_result(brief, final_prompt, image)
    assert 1 <= result.overall_score <= 5
    assert result.evaluator_mode == "mock"


def test_text_requirement_without_readable_triggers_tag() -> None:
    brief = _brief_with_text()
    final_prompt = FinalPrompt(
        final_prompt="Create a poster. Main subject: AI writing tool. premium technology aesthetic.",
        negative_prompt="",
    )
    image = ImageResult(prompt_used=final_prompt.final_prompt, mode="mock")
    result = evaluate_result(brief, final_prompt, image)
    assert "low_readability" in result.failure_tags or "text_error_risk" in result.failure_tags


def test_no_text_requirement_does_not_penalize_text_readability() -> None:
    brief = _brief_with_text()
    brief.text_requirement = FieldValue(value="不需要文字", source="user", confidence=0.9)
    final_prompt = FinalPrompt(
        final_prompt=(
            "Create a flat vector icon. Main subject: AI writing tool. "
            "premium technology aesthetic. Do not add text unless it is explicitly required."
        ),
        negative_prompt="text, cluttered",
    )
    image = ImageResult(prompt_used=final_prompt.final_prompt, mode="mock")
    result = evaluate_result(brief, final_prompt, image)
    assert result.dimension_scores.text_readability == 5.0
    assert "low_readability" not in result.failure_tags
    assert "text_error_risk" not in result.failure_tags
