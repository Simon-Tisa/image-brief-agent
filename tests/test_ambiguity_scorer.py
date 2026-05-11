from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import parse_raw_request_to_brief


def test_clear_request_has_low_score() -> None:
    brief = parse_raw_request_to_brief(
        "生成一个16:9医学影像论文概述图，白底蓝绿色，主体包含MRI、分割模型和结果对比，不要花哨背景，标题为AI辅助诊断，要求适合论文发表"
    )
    score = score_ambiguity(brief)
    assert score.score <= 40
    assert score.action == "direct_generate"


def test_vague_request_has_high_score() -> None:
    brief = parse_raw_request_to_brief("帮我画个高级感图片")
    score = score_ambiguity(brief)
    assert score.score >= 70


def test_high_score_requires_confirmation() -> None:
    brief = parse_raw_request_to_brief("帮我画个高级感图片")
    score = score_ambiguity(brief)
    assert score.action == "must_confirm"

