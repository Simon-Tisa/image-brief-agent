from __future__ import annotations

import json
from typing import Any

import streamlit as st

from core.schema import CaseRecord, FieldValue, ImageBrief


FLOW_TEXT = "需求解析 → 模糊度评分 → Brief 确认 → Final Prompt → 图像生成 → 效果评测 → 失败归因"


def render_flow_caption() -> None:
    st.caption(FLOW_TEXT)


def score_badge(score: float | None) -> str:
    if score is None:
        return "暂无"
    if score >= 4.2:
        return "优秀"
    if score >= 3.5:
        return "可用"
    return "需优化"


def ambiguity_text(level: str | None) -> str:
    mapping = {
        "clear": "0-40：需求较清晰，可直接生成",
        "medium": "41-70：中等模糊，建议确认",
        "high": "71-100：高度模糊，必须确认",
    }
    return mapping.get(level or "", "暂无评分")


def action_text(action: str | None) -> str:
    mapping = {
        "direct_generate": "需求较清晰，可以直接生成；仍建议用户快速检查 Image Brief。",
        "suggest_confirm": "建议确认关键字段后再生成。",
        "must_confirm": "需求高度模糊，必须确认或补充信息后再生成。",
    }
    return mapping.get(action or "", "暂无动作建议")


def show_json_expander(title: str, value: Any, expanded: bool = False) -> None:
    with st.expander(title, expanded=expanded):
        if hasattr(value, "model_dump"):
            payload = value.model_dump(mode="json")
        else:
            payload = value
        st.code(json.dumps(payload, ensure_ascii=False, indent=2), language="json")


def field_value(value: FieldValue | None) -> str:
    if value is None or value.value is None:
        return ""
    if isinstance(value.value, list):
        return "\n".join(str(item) for item in value.value)
    return str(value.value)


def list_to_text(items: list[str]) -> str:
    return "\n".join(items or [])


def text_to_list(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def case_label(case: CaseRecord) -> str:
    raw = (case.raw_request or "").replace("\n", " ")
    if len(raw) > 46:
        raw = raw[:46] + "..."
    return f"{case.case_id}｜{raw}"


def render_brief_summary(brief: ImageBrief) -> None:
    rows = [
        ("任务类型", field_value(brief.task_type)),
        ("使用场景", field_value(brief.use_case)),
        ("目标用户", field_value(brief.target_audience)),
        ("主体内容", field_value(brief.subject)),
        ("风格方向", field_value(brief.style)),
        ("调性", field_value(brief.tone)),
        ("版式结构", field_value(brief.layout)),
        ("颜色偏好", field_value(brief.color_preference)),
        ("文字要求", field_value(brief.text_requirement)),
        ("尺寸比例", field_value(brief.aspect_ratio)),
        ("必须元素", "、".join(brief.must_have_elements) if brief.must_have_elements else "暂无"),
        ("禁忌项", "、".join(brief.avoid_elements) if brief.avoid_elements else "暂无"),
        ("成功标准", "、".join(brief.success_criteria) if brief.success_criteria else "暂无"),
    ]
    for label, value in rows:
        st.markdown(f"**{label}**：{value or '暂无'}")

