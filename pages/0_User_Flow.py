from __future__ import annotations

import os

import streamlit as st
from dotenv import load_dotenv

from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import complete_brief_with_defaults, parse_raw_request_to_brief
from core.evaluator import evaluate_result
from core.image_generator import generate_image
from core.optimizer import optimize_prompt
from core.prompt_planner import generate_draft_prompt, generate_final_prompt
from core.schema import FieldValue, ImageBrief, TASK_TYPES, WorkflowModes, create_empty_case
from core.storage import add_case, update_case
from utils.ui_utils import field_value, list_to_text, score_badge, text_to_list


CASE_KEY = "user_flow_case"
OPTIMIZED_PROMPT_KEY = "user_flow_optimized_prompt"
SECOND_IMAGE_KEY = "user_flow_second_image"


def _provider_default(provider_env: str, enabled_value: str, fallback: str) -> str:
    load_dotenv()
    provider = os.getenv(provider_env, "mock").strip().lower()
    return enabled_value if provider in {"openai", "openrouter"} else fallback


def _workflow_mode_selector() -> WorkflowModes:
    default_modes = WorkflowModes(
        parse_mode=_provider_default("LLM_PROVIDER", "llm", "mock"),
        prompt_mode=_provider_default("LLM_PROVIDER", "llm", "mock"),
        image_mode=_provider_default("IMAGE_PROVIDER", "api", "mock"),
        eval_mode=_provider_default("EVALUATOR_PROVIDER", "llm", "mock"),
    )
    with st.sidebar.expander("高级设置", expanded=False):
        st.caption("普通用户通常不用改。若 API 不稳定，可切回 mock。")
        parse_mode = st.selectbox("需求解析", ["mock", "llm"], index=["mock", "llm"].index(default_modes.parse_mode))
        prompt_mode = st.selectbox("Prompt 规划", ["mock", "llm"], index=["mock", "llm"].index(default_modes.prompt_mode))
        image_mode = st.selectbox("图像生成", ["mock", "api"], index=["mock", "api"].index(default_modes.image_mode))
        eval_mode = st.selectbox("结果评测", ["mock", "llm"], index=["mock", "llm"].index(default_modes.eval_mode))
    return WorkflowModes(parse_mode=parse_mode, prompt_mode=prompt_mode, image_mode=image_mode, eval_mode=eval_mode)


def _edited(value: str, source: str = "edited") -> FieldValue:
    return FieldValue(value=value.strip(), source=source, confidence=0.95)


def _build_confirmed_brief(brief: ImageBrief, task_type: str) -> ImageBrief:
    return ImageBrief(
        task_type=_edited(task_type),
        use_case=_edited(st.session_state["uf_use_case"]),
        target_audience=_edited(st.session_state["uf_target_audience"]),
        subject=_edited(st.session_state["uf_subject"]),
        style=_edited(st.session_state["uf_style"]),
        tone=_edited(st.session_state["uf_tone"]),
        layout=_edited(st.session_state["uf_layout"]),
        color_preference=_edited(st.session_state["uf_color_preference"]),
        text_requirement=_edited(st.session_state["uf_text_requirement"]),
        aspect_ratio=_edited(st.session_state["uf_aspect_ratio"]),
        must_have_elements=text_to_list(st.session_state["uf_must_have_elements"]),
        avoid_elements=text_to_list(st.session_state["uf_avoid_elements"]),
        success_criteria=text_to_list(st.session_state["uf_success_criteria"]),
        missing_fields=[],
        inferred_fields=brief.inferred_fields,
    )


def _prime_brief_widget_state(brief: ImageBrief, force: bool = False) -> None:
    values = {
        "uf_use_case": field_value(brief.use_case),
        "uf_target_audience": field_value(brief.target_audience),
        "uf_subject": field_value(brief.subject),
        "uf_style": field_value(brief.style),
        "uf_tone": field_value(brief.tone),
        "uf_layout": field_value(brief.layout),
        "uf_color_preference": field_value(brief.color_preference),
        "uf_text_requirement": field_value(brief.text_requirement),
        "uf_aspect_ratio": field_value(brief.aspect_ratio),
        "uf_must_have_elements": list_to_text(brief.must_have_elements),
        "uf_avoid_elements": list_to_text(brief.avoid_elements),
        "uf_success_criteria": list_to_text(brief.success_criteria),
    }
    for key, value in values.items():
        if force or key not in st.session_state:
            st.session_state[key] = value


def _reset_downstream() -> None:
    st.session_state.pop(OPTIMIZED_PROMPT_KEY, None)
    st.session_state.pop(SECOND_IMAGE_KEY, None)


def _image_source(image_result) -> str | None:
    if not image_result:
        return None
    return image_result.image_path or image_result.image_url


def _text_score_label(brief: ImageBrief) -> str:
    value = str(brief.text_requirement.value or "").lower()
    no_text_markers = ["不需要文字", "不要文字", "无文字", "no text", "without text"]
    return "文本适配" if any(marker in value for marker in no_text_markers) else "文字要求"


st.set_page_config(page_title="User Flow", layout="wide")
st.title("Generate Image｜一站式生图确认流程")
st.caption("输入需求 → 确认 Brief → 生成图片 → 评估结果 → 二轮优化")

modes = _workflow_mode_selector()

with st.container(border=True):
    st.subheader("1. 输入你的生图需求")
    raw_request = st.text_area(
        "描述你想生成的图片",
        height=120,
        placeholder="例如：帮我做一张白底极简风的绿色饮料图标，不需要文字",
        label_visibility="collapsed",
    )
    if st.button("生成可确认 Brief", type="primary", use_container_width=True):
        try:
            brief = parse_raw_request_to_brief(raw_request, mode=modes.parse_mode)
            brief = complete_brief_with_defaults(raw_request, brief)
            ambiguity = score_ambiguity(brief)
            case = create_empty_case(raw_request)
            case.workflow_modes = modes
            case.image_brief = brief
            case.ambiguity_score = ambiguity
            add_case(case)
            st.session_state[CASE_KEY] = case
            _prime_brief_widget_state(brief, force=True)
            _reset_downstream()
            st.success("已生成可确认 Brief。请检查并修改下方字段。")
        except Exception as exc:
            st.error(f"Brief 生成失败：{exc}")

case = st.session_state.get(CASE_KEY)
if not case:
    st.stop()

brief = complete_brief_with_defaults(case.raw_request, case.confirmed_brief or case.image_brief)
_prime_brief_widget_state(brief)

with st.container(border=True):
    st.subheader("2. 确认或修改 Image Brief")
    if case.ambiguity_score:
        st.caption(f"需求模糊度：{case.ambiguity_score.score} / {case.ambiguity_score.level}")

    with st.form("user_flow_confirm_brief"):
        left, right = st.columns(2, gap="large")
        with left:
            current_task_type = str(brief.task_type.value or "other")
            task_type = st.selectbox(
                "任务类型",
                TASK_TYPES,
                index=TASK_TYPES.index(current_task_type) if current_task_type in TASK_TYPES else 6,
            )
            st.text_input("使用场景", key="uf_use_case")
            st.text_input("目标用户", key="uf_target_audience")
            st.text_input("主体内容", key="uf_subject")
            st.text_input("风格方向", key="uf_style")
            st.text_input("调性", key="uf_tone")
        with right:
            st.text_input("版式结构", key="uf_layout")
            st.text_input("颜色偏好", key="uf_color_preference")
            st.text_input("文字要求", key="uf_text_requirement")
            st.text_input("尺寸比例", key="uf_aspect_ratio")
            st.text_area("必须元素（一行一个）", key="uf_must_have_elements", height=90)
            st.text_area("禁忌项（一行一个）", key="uf_avoid_elements", height=90)
            st.text_area("成功标准（一行一个）", key="uf_success_criteria", height=90)

        confirmed = st.form_submit_button("确认 Brief 并生成图片", type="primary", use_container_width=True)

    if confirmed:
        try:
            confirmed_brief = _build_confirmed_brief(brief, task_type)
            draft_prompt = generate_draft_prompt(case.raw_request, confirmed_brief)
            final_prompt = generate_final_prompt(confirmed_brief, draft_prompt, mode=case.workflow_modes.prompt_mode)
            image_result = generate_image(final_prompt.final_prompt, mode=case.workflow_modes.image_mode)

            case.confirmed_brief = confirmed_brief
            case.draft_prompt = draft_prompt
            case.final_prompt = final_prompt
            case.image_result = image_result
            case.evaluation_result = None
            update_case(case)
            st.session_state[CASE_KEY] = case
            _reset_downstream()
            st.success("图片已生成。")
        except Exception as exc:
            st.error(f"生成失败：{exc}")

if case.image_result:
    with st.container(border=True):
        st.subheader("3. 生成结果")
        image_source = _image_source(case.image_result)
        if image_source:
            st.image(image_source, use_container_width=True)
        with st.expander("查看 Final Prompt", expanded=False):
            st.code(case.final_prompt.final_prompt if case.final_prompt else "")

        if st.button("评估这张图片", use_container_width=True):
            try:
                evaluation = evaluate_result(
                    case.confirmed_brief,
                    case.final_prompt,
                    case.image_result,
                    mode=case.workflow_modes.eval_mode,
                )
                case.evaluation_result = evaluation
                update_case(case)
                st.session_state[CASE_KEY] = case
                st.success("评估完成。")
            except Exception as exc:
                st.error(f"评估失败：{exc}")

if case.evaluation_result:
    evaluation = case.evaluation_result
    with st.container(border=True):
        st.subheader("4. 评估结果")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("整体评价", score_badge(evaluation.overall_score), f"{evaluation.overall_score:.2f}")
        col2.metric("Brief 对齐", evaluation.dimension_scores.brief_alignment)
        col3.metric("风格匹配", evaluation.dimension_scores.style_match)
        col4.metric(_text_score_label(case.confirmed_brief), evaluation.dimension_scores.text_readability)

        if evaluation.primary_failure_reason:
            st.warning(evaluation.primary_failure_reason)
        else:
            st.success("未发现明显失败原因。")
        st.write(evaluation.diagnosis)
        if evaluation.suggestions:
            st.markdown("**修改建议**")
            for suggestion in evaluation.suggestions:
                st.markdown(f"- {suggestion}")

        opt_col, regen_col = st.columns(2)
        with opt_col:
            if st.button("生成二轮优化 Prompt", use_container_width=True):
                try:
                    optimized_prompt = optimize_prompt(case.confirmed_brief, case.final_prompt, evaluation)
                    st.session_state[OPTIMIZED_PROMPT_KEY] = optimized_prompt
                    st.success("二轮优化 Prompt 已生成。")
                except Exception as exc:
                    st.error(f"优化失败：{exc}")

        optimized_prompt = st.session_state.get(OPTIMIZED_PROMPT_KEY)
        if optimized_prompt:
            with st.expander("查看二轮优化 Prompt", expanded=False):
                st.code(optimized_prompt.final_prompt)
            with regen_col:
                if st.button("用二轮 Prompt 再生成图片", use_container_width=True):
                    try:
                        second_image = generate_image(optimized_prompt.final_prompt, mode=case.workflow_modes.image_mode)
                        st.session_state[SECOND_IMAGE_KEY] = second_image
                        st.success("二轮图片已生成。")
                    except Exception as exc:
                        st.error(f"二轮生成失败：{exc}")

second_image = st.session_state.get(SECOND_IMAGE_KEY)
if second_image:
    with st.container(border=True):
        st.subheader("5. 二轮生成结果")
        second_source = _image_source(second_image)
        if second_source:
            st.image(second_source, use_container_width=True)
        st.caption("如果二轮结果更符合预期，可以在工作台页面继续保存评测或导出报告。")
