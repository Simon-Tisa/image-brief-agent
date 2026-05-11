from core.optimizer import generate_next_step_advice, optimize_prompt
from core.schema import DimensionScores, EvaluationResult, FieldValue, FinalPrompt, ImageBrief


def test_optimizer_applies_failure_tags() -> None:
    brief = ImageBrief(
        task_type=FieldValue(value="poster", source="user", confidence=0.9),
        subject=FieldValue(value="AI product", source="user", confidence=0.9),
        style=FieldValue(value="premium technology aesthetic", source="user", confidence=0.9),
        use_case=FieldValue(value="产品宣传", source="user", confidence=0.9),
        success_criteria=["promotional"],
        must_have_elements=["AI product"],
    )
    final = FinalPrompt(final_prompt="Create a poster.", negative_prompt="")
    evaluation = EvaluationResult(
        overall_score=2.8,
        dimension_scores=DimensionScores(),
        failure_tags=["subject_deviation", "wrong_style", "low_readability"],
    )
    optimized = optimize_prompt(brief, final, evaluation)
    assert "The main subject must be" in optimized.final_prompt
    assert "avoid conflicting styles" in optimized.final_prompt
    assert "large readable title" in optimized.final_prompt
    assert generate_next_step_advice(evaluation)

