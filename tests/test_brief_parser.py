import pytest

from core.brief_parser import parse_raw_request_to_brief


@pytest.mark.parametrize(
    ("raw_request", "expected_task_type"),
    [
        ("生成一个医学影像论文概述图，简洁一点", "academic_figure"),
        ("帮我做一个高级感 AI 产品海报", "poster"),
        ("做一个小红书封面，主题是 AI 工具推荐", "social_media_cover"),
        ("画一个大模型 Agent 工作流图", "workflow_diagram"),
        ("帮我做一个数据标注平台的流程示意图", "workflow_diagram"),
        ("做一个 MRI 扫描仪图标，简单扁平风", "icon_or_illustration"),
        ("生成一个应用界面 mockup，展示 AI 写作助手", "product_mockup"),
    ],
)
def test_parse_task_type(raw_request: str, expected_task_type: str) -> None:
    brief = parse_raw_request_to_brief(raw_request)
    assert brief.task_type.value == expected_task_type
    assert isinstance(brief.missing_fields, list)


def test_missing_fields_for_vague_request() -> None:
    brief = parse_raw_request_to_brief("帮我画个高级感图片")
    assert "subject" in brief.missing_fields
    assert "text_requirement" in brief.missing_fields
    assert "aspect_ratio" in brief.missing_fields
