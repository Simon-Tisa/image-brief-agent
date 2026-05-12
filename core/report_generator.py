from __future__ import annotations

import json

from core.schema import CaseRecord
from core.optimizer import generate_next_step_advice


def _json_block(value: object) -> str:
    if value is None:
        return "暂无"
    if hasattr(value, "model_dump"):
        payload = value.model_dump(mode="json")
    else:
        payload = value
    return "```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```"


def _brief_insight(case: CaseRecord) -> list[str]:
    brief = case.confirmed_brief or case.image_brief
    ambiguity = case.ambiguity_score
    evaluation = case.evaluation_result
    insights: list[str] = []

    if brief and brief.missing_fields:
        insights.append(f"用户原始需求中缺失字段集中在：{', '.join(brief.missing_fields)}。")
    else:
        insights.append("用户需求字段相对完整，确认面板主要用于降低风格和文字理解偏差。")

    if ambiguity and ambiguity.action == "must_confirm":
        insights.append("该案例需要强制确认面板，否则系统隐式扩写很容易替用户做关键决策。")
    elif ambiguity and ambiguity.action == "suggest_confirm":
        insights.append("该案例适合轻量确认关键字段，在不显著增加操作成本的前提下降低失败率。")
    else:
        insights.append("该案例可以直接生成，但保留 Brief 可视化有助于建立用户信任。")

    if evaluation and evaluation.failure_tags:
        insights.append(f"当前最影响生成质量的失败标签包括：{', '.join(evaluation.failure_tags)}。")
    else:
        insights.append("尚未出现明确失败标签，可继续收集用户评分验证默认策略。")
    return insights


def generate_case_report(case: CaseRecord) -> str:
    ambiguity = case.ambiguity_score
    evaluation = case.evaluation_result
    image_result = case.image_result

    ambiguity_lines = [
        f"- score：{ambiguity.score if ambiguity else '暂无'}",
        f"- level：{ambiguity.level if ambiguity else '暂无'}",
        f"- action：{ambiguity.action if ambiguity else '暂无'}",
        "- reasons：",
    ]
    if ambiguity and ambiguity.reasons:
        ambiguity_lines.extend(f"  - {reason}" for reason in ambiguity.reasons)
    else:
        ambiguity_lines.append("  - 暂无")

    if evaluation:
        dimension_lines = [
            f"- overall_score：{evaluation.overall_score}",
            f"- brief_alignment：{evaluation.dimension_scores.brief_alignment}",
            f"- subject_accuracy：{evaluation.dimension_scores.subject_accuracy}",
            f"- style_match：{evaluation.dimension_scores.style_match}",
            f"- composition_clarity：{evaluation.dimension_scores.composition_clarity}",
            f"- text_readability：{evaluation.dimension_scores.text_readability}",
            f"- practical_usability：{evaluation.dimension_scores.practical_usability}",
            f"- failure_tags：{', '.join(evaluation.failure_tags) if evaluation.failure_tags else '暂无'}",
            f"- primary_failure_reason：{evaluation.primary_failure_reason or '暂无'}",
            f"- diagnosis：{evaluation.diagnosis or '暂无'}",
        ]
        next_steps = evaluation.suggestions or generate_next_step_advice(evaluation)
    else:
        dimension_lines = ["暂无评测结果"]
        next_steps = ["建议先完成图像生成与结果评测，形成闭环数据。"]

    report = [
        "# Image Brief Agent 案例分析报告",
        "",
        f"## 案例 ID",
        case.case_id,
        "",
        "## 原始用户需求",
        case.raw_request or "暂无",
        "",
        "## 工作流模式",
        f"- 需求解析：{case.workflow_modes.parse_mode}",
        f"- Prompt 规划：{case.workflow_modes.prompt_mode}",
        f"- 图像生成：{case.workflow_modes.image_mode}",
        f"- 结果评测：{case.workflow_modes.eval_mode}",
        "",
        "## 需求模糊度评分",
        *ambiguity_lines,
        "",
        "## AI 生成的 Image Brief",
        _json_block(case.image_brief),
        "",
        "## 用户确认后的 Confirmed Brief",
        _json_block(case.confirmed_brief),
        "",
        "## Draft Prompt",
        case.draft_prompt.draft_prompt if case.draft_prompt else "暂无",
        "",
        "## Final Prompt",
        case.final_prompt.final_prompt if case.final_prompt else "暂无",
        "",
        "## 图像生成方式",
        f"- mode：{image_result.mode if image_result else '暂无'}",
        f"- image_path：{image_result.image_path if image_result else '暂无'}",
        "",
        "## 评测结果",
        *dimension_lines,
        "",
        "## 下一轮优化建议",
        *[f"- {item}" for item in next_steps],
        "",
        "## 产品侧启示",
        *[f"- {item}" for item in _brief_insight(case)],
        "- 下一步产品优化方向：根据高频缺失字段配置更短的确认表单，对文字类需求增加风险提示，并对不同 task_type 提供模板化策略。",
        "",
    ]
    return "\n".join(report)
