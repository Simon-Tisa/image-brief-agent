from core.schema import (
    AmbiguityScore,
    CaseRecord,
    FieldValue,
    ImageBrief,
    create_empty_case,
)


def test_create_image_brief() -> None:
    brief = ImageBrief(
        task_type=FieldValue(value="poster", source="user", confidence=0.9),
        subject=FieldValue(value="AI product poster", source="user", confidence=0.8),
    )
    assert brief.task_type.value == "poster"
    assert brief.subject.value == "AI product poster"


def test_create_ambiguity_score() -> None:
    score = AmbiguityScore(score=45, level="medium", action="suggest_confirm")
    assert score.score == 45
    assert score.level == "medium"


def test_create_case_record() -> None:
    case = create_empty_case("帮我做一个高级感 AI 产品海报")
    assert isinstance(case, CaseRecord)
    assert case.case_id.startswith("case_")
    assert case.raw_request

