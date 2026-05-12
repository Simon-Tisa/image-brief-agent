from __future__ import annotations

import streamlit as st

from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import complete_brief_with_defaults, parse_raw_request_to_brief
from core.evaluator import evaluate_result
from core.image_generator import generate_image
from core.optimizer import optimize_prompt
from core.prompt_planner import generate_draft_prompt, generate_final_prompt
from core.schema import FieldValue, ImageBrief, TASK_TYPES
from core.storage import load_cases, update_case
from utils.ui_utils import (
    action_text,
    case_label,
    field_value,
    list_to_text,
    render_flow_caption,
    show_json_expander,
    text_to_list,
)


def _edited(value: str, original_source: str = "edited") -> FieldValue:
    return FieldValue(value=value.strip() if isinstance(value, str) else value, source=original_source, confidence=0.95)


def _build_missing(brief: ImageBrief) -> list[str]:
    missing: list[str] = []
    fields = [
        "use_case",
        "subject",
        "style",
        "layout",
        "text_requirement",
        "aspect_ratio",
    ]
    for field_name in fields:
        value = field_value(getattr(brief, field_name))
        if not value or "未明确" in value:
            missing.append(field_name)
    if not brief.must_have_elements:
        missing.append("must_have_elements")
    if not brief.avoid_elements:
        missing.append("avoid_elements")
    if not brief.success_criteria:
        missing.append("success_criteria")
    return missing


def _select_case(cases):
    labels = [case_label(case) for case in cases]
    selected_label = st.selectbox("选择案例", labels)
    return cases[labels.index(selected_label)]


st.set_page_config(page_title="Confirm Brief", layout="wide")
st.title("Confirm Brief｜用户确认与 Final Prompt 生成")
render_flow_caption()
st.write("在生成前确认 Image Brief，让用户看到并修正系统对需求的理解。")

cases = load_cases()
if not cases:
    st.info("暂无案例。请先到 Create Brief 页面创建案例。")
    st.stop()

case = _select_case(cases)
modes = case.workflow_modes

st.divider()
st.caption(
    "当前案例工作流模式："
    f"需求解析={modes.parse_mode}，Prompt 规划={modes.prompt_mode}，"
    f"图像生成={modes.image_mode}，评测={modes.eval_mode}。"
    "如需更换模式，请在 Create Brief 页面新建案例。"
)

st.divider()
top_left, top_right = st.columns([1, 1], gap="large")
with top_left:
    st.markdown("**原始需求**")
    st.write(case.raw_request)
with top_right:
    if case.ambiguity_score:
        c1, c2, c3 = st.columns(3)
        c1.metric("模糊度评分", case.ambiguity_score.score)
        c2.metric("Level", case.ambiguity_score.level)
        c3.metric("Action", case.ambiguity_score.action)
        st.info(action_text(case.ambiguity_score.action))
    else:
        st.warning("该案例尚未计算模糊度评分。")

brief = case.confirmed_brief or case.image_brief
if not brief:
    st.warning("该案例尚无 Image Brief，可使用下方一键闭环先执行解析。")
else:
    completed_brief = complete_brief_with_defaults(case.raw_request, brief)
    if case.confirmed_brief:
        case.confirmed_brief = completed_brief
    else:
        case.image_brief = completed_brief
    brief = completed_brief
    st.subheader("可编辑 Image Brief")
    with st.form(key=f"confirm_form_{case.case_id}"):
        col1, col2 = st.columns(2, gap="large")
        with col1:
            current_task_type = str(brief.task_type.value or "other")
            task_type = st.selectbox("task_type", TASK_TYPES, index=TASK_TYPES.index(current_task_type) if current_task_type in TASK_TYPES else 6)
            use_case = st.text_input("use_case｜使用场景", field_value(brief.use_case))
            target_audience = st.text_input("target_audience｜目标用户", field_value(brief.target_audience))
            subject = st.text_input("subject｜主体内容", field_value(brief.subject))
            style = st.text_input("style｜风格方向", field_value(brief.style))
            tone = st.text_input("tone｜调性", field_value(brief.tone))
        with col2:
            layout = st.text_input("layout｜版式结构", field_value(brief.layout))
            color_preference = st.text_input("color_preference｜颜色偏好", field_value(brief.color_preference))
            text_requirement = st.text_input("text_requirement｜文字要求", field_value(brief.text_requirement))
            aspect_ratio = st.text_input("aspect_ratio｜尺寸比例", field_value(brief.aspect_ratio))
            must_have_elements = st.text_area("must_have_elements｜必须元素（一行一个）", list_to_text(brief.must_have_elements), height=100)
            avoid_elements = st.text_area("avoid_elements｜禁忌项（一行一个）", list_to_text(brief.avoid_elements), height=100)
            success_criteria = st.text_area("success_criteria｜成功标准（一行一个）", list_to_text(brief.success_criteria), height=100)

        confirmed = st.form_submit_button("确认 Image Brief 并生成 Final Prompt", type="primary", use_container_width=True)

    if confirmed:
        try:
            confirmed_brief = ImageBrief(
                task_type=_edited(task_type, "edited"),
                use_case=_edited(use_case),
                target_audience=_edited(target_audience),
                subject=_edited(subject),
                style=_edited(style),
                tone=_edited(tone),
                layout=_edited(layout),
                color_preference=_edited(color_preference),
                text_requirement=_edited(text_requirement),
                aspect_ratio=_edited(aspect_ratio),
                must_have_elements=text_to_list(must_have_elements),
                avoid_elements=text_to_list(avoid_elements),
                success_criteria=text_to_list(success_criteria),
                missing_fields=[],
                inferred_fields=[],
            )
            confirmed_brief.missing_fields = _build_missing(confirmed_brief)
            draft_prompt = generate_draft_prompt(case.raw_request, confirmed_brief)
            final_prompt = generate_final_prompt(confirmed_brief, draft_prompt, mode=modes.prompt_mode)
            case.confirmed_brief = confirmed_brief
            case.draft_prompt = draft_prompt
            case.final_prompt = final_prompt
            update_case(case)
            st.success("已确认 Image Brief，并生成 Final Prompt。")
        except Exception as exc:
            st.error(f"确认失败：{exc}")

st.subheader("Prompt 与图像生成")
if case.draft_prompt:
    with st.expander("Draft Prompt", expanded=False):
        st.code(case.draft_prompt.draft_prompt)
    st.markdown("**策略说明**")
    st.write(case.draft_prompt.strategy_explanation)
if case.final_prompt:
    with st.expander("Final Prompt", expanded=True):
        st.code(case.final_prompt.final_prompt)
    with st.expander("Negative Prompt", expanded=False):
        st.code(case.final_prompt.negative_prompt)
    st.markdown("**相对 Draft 的变化**")
    for change in case.final_prompt.changes_from_draft:
        st.markdown(f"- {change}")

    if st.button("生成图像", use_container_width=True):
        try:
            image_result = generate_image(case.final_prompt.final_prompt, mode=modes.image_mode)
            case.image_result = image_result
            update_case(case)
            st.success(f"{modes.image_mode} 图像已生成并保存。")
        except Exception as exc:
            st.error(f"图像生成失败：{exc}")

if case.image_result and (case.image_result.image_path or case.image_result.image_url):
    st.image(
        case.image_result.image_path or case.image_result.image_url,
        caption=f"当前图像：{case.image_result.image_id}",
        use_container_width=True,
    )

st.divider()
st.subheader("一键运行 MVP 闭环")
st.caption("用于 Demo 展示轻量 Agentic Workflow：Understand → Score Risk → Confirm Brief → Plan Prompt → Generate → Evaluate → Diagnose → Improve")
if st.button("一键运行 MVP 闭环", use_container_width=True):
    status_lines: list[str] = []
    try:
        if not case.image_brief:
            case.image_brief = parse_raw_request_to_brief(case.raw_request, mode=modes.parse_mode)
            status_lines.append("需求解析完成")
        else:
            status_lines.append("需求解析完成：使用已有 Image Brief")

        case.ambiguity_score = score_ambiguity(case.image_brief)
        status_lines.append("模糊度评分完成")

        needs_manual_confirmation = case.ambiguity_score.action == "must_confirm" and not case.confirmed_brief
        if needs_manual_confirmation:
            update_case(case)
            st.warning("该案例为 must_confirm，不能自动跳过用户确认。请先在上方确认 Image Brief。")
            status_lines.append("流程暂停：必须用户确认")
        else:
            if case.confirmed_brief:
                status_lines.append("Brief 确认完成：使用已确认 Image Brief")
            else:
                case.confirmed_brief = case.image_brief
                status_lines.append("Brief 确认完成：使用当前 Brief")

            case.draft_prompt = generate_draft_prompt(case.raw_request, case.confirmed_brief)
            case.final_prompt = generate_final_prompt(case.confirmed_brief, case.draft_prompt, mode=modes.prompt_mode)
            status_lines.append("Final Prompt 生成完成")

            if case.image_result:
                status_lines.append("图像生成完成：复用已有图像，未重复调用生成 API")
            else:
                case.image_result = generate_image(case.final_prompt.final_prompt, mode=modes.image_mode)
                status_lines.append("图像生成完成")

            case.evaluation_result = evaluate_result(case.confirmed_brief, case.final_prompt, case.image_result, mode=modes.eval_mode)
            status_lines.append("评测完成")

            optimized = optimize_prompt(case.confirmed_brief, case.final_prompt, case.evaluation_result)
            case.evaluation_result.revised_prompt = optimized.final_prompt
            status_lines.append("优化建议生成完成")
            update_case(case)
            st.success("MVP 闭环已运行完成。")

        for line in status_lines:
            st.write(f"- {line}")
    except Exception as exc:
        st.error(f"一键闭环运行失败：{exc}")

show_json_expander("当前 Case JSON", case)
st.info("下一步：进入 Evaluate Result 页面查看评测与失败归因。")
