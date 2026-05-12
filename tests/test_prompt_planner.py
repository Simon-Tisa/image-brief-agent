from core.brief_parser import parse_raw_request_to_brief
from core.prompt_planner import generate_draft_prompt, generate_final_prompt


def _final_prompt(raw_request: str) -> str:
    brief = parse_raw_request_to_brief(raw_request)
    draft = generate_draft_prompt(raw_request, brief)
    return generate_final_prompt(brief, draft).final_prompt


def test_academic_prompt_contains_publication_terms() -> None:
    prompt = _final_prompt("生成一个医学影像论文概述图，简洁一点")
    assert "white background" in prompt
    assert "publication-ready" in prompt


def test_poster_prompt_contains_promotion_terms() -> None:
    prompt = _final_prompt("帮我做一个高级感 AI 产品海报")
    assert "promotional" in prompt
    assert "visual hierarchy" in prompt


def test_workflow_prompt_contains_diagram_terms() -> None:
    prompt = _final_prompt("画一个大模型 Agent 工作流图")
    assert "arrows" in prompt
    assert "modular blocks" in prompt


def test_final_prompt_does_not_append_template_tail_lines() -> None:
    prompt = _final_prompt("做一个 MRI 扫描仪图标，简单扁平风，不需要文字")
    assert "Quality requirements:" not in prompt
    assert "Keep the silhouette clear" not in prompt
    assert "Do not add text unless it is explicitly required." in prompt
