from __future__ import annotations

import streamlit as st

from core.evaluator import evaluate_result
from core.image_generator import generate_image, save_uploaded_image
from core.optimizer import optimize_prompt
from core.storage import load_cases, update_case
from utils.ui_utils import case_label, render_brief_summary, render_flow_caption, score_badge, show_json_expander


def _text_score_label(case) -> str:
    value = str(case.confirmed_brief.text_requirement.value or "").lower()
    no_text_markers = ["不需要文字", "不要文字", "无文字", "no text", "without text"]
    return "文本适配（无文字）" if any(marker in value for marker in no_text_markers) else "文字可读"


st.set_page_config(page_title="Evaluate Result", layout="wide")
st.title("Evaluate Result｜结果评测与失败归因")
render_flow_caption()
st.write("闭环路径：Image Brief → Final Prompt → Image → Evaluation → Diagnosis → Improve")

all_cases = load_cases()
eligible_cases = [case for case in all_cases if case.confirmed_brief and case.final_prompt]
if not eligible_cases:
    st.info("暂无可评测案例。请先在 Confirm Brief 页面确认 Brief 并生成 Final Prompt。")
    st.stop()

labels = [case_label(case) for case in eligible_cases]
selected_label = st.selectbox("选择案例", labels)
case = eligible_cases[labels.index(selected_label)]
modes = case.workflow_modes
st.caption(
    "当前案例工作流模式："
    f"需求解析={modes.parse_mode}，Prompt 规划={modes.prompt_mode}，"
    f"图像生成={modes.image_mode}，评测={modes.eval_mode}。"
    "如需更换模式，请在 Create Brief 页面新建案例。"
)

left, right = st.columns([1, 1], gap="large")
with left:
    st.subheader("已确认需求")
    st.markdown("**原始需求**")
    st.write(case.raw_request)
    render_brief_summary(case.confirmed_brief)
with right:
    st.subheader("Final Prompt")
    st.code(case.final_prompt.final_prompt)
    if case.image_result and (case.image_result.image_path or case.image_result.image_url):
        st.image(
            case.image_result.image_path or case.image_result.image_url,
            caption=f"{case.image_result.mode}｜{case.image_result.image_id}",
            use_container_width=True,
        )
    else:
        st.info("当前案例还没有图像结果，可 Mock 生成或上传图片作为评测对象。")

if not case.image_result:
    gen_col, upload_col = st.columns(2, gap="large")
    with gen_col:
        if st.button("生成图像", use_container_width=True):
            try:
                case.image_result = generate_image(case.final_prompt.final_prompt, mode=modes.image_mode)
                update_case(case)
                st.success(f"{modes.image_mode} 图像已生成。")
                st.image(case.image_result.image_path or case.image_result.image_url, use_container_width=True)
            except Exception as exc:
                st.error(f"Mock 生成失败：{exc}")
    with upload_col:
        uploaded_file = st.file_uploader("上传 png / jpg / jpeg 作为评测图像", type=["png", "jpg", "jpeg"])
        if st.button("保存上传图片", use_container_width=True):
            try:
                case.image_result = save_uploaded_image(uploaded_file, prompt_used=case.final_prompt.final_prompt)
                update_case(case)
                st.success("上传图片已保存。")
                st.image(case.image_result.image_path, use_container_width=True)
            except Exception as exc:
                st.error(f"上传失败：{exc}")

st.divider()
eval_key = f"pending_eval_{case.case_id}"
opt_key = f"pending_opt_{case.case_id}"

if st.button("评测生成结果", type="primary", use_container_width=True):
    try:
        if not case.image_result:
            st.error("请先生成或上传图像。")
        else:
            result = evaluate_result(case.confirmed_brief, case.final_prompt, case.image_result, mode=modes.eval_mode)
            st.session_state[eval_key] = result
            st.success("评测完成。")
    except Exception as exc:
        st.error(f"评测失败：{exc}")

evaluation = st.session_state.get(eval_key) or case.evaluation_result
if evaluation:
    st.subheader("评分结果")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("总评分", evaluation.overall_score, score_badge(evaluation.overall_score))
    c2.metric("Brief 对齐", evaluation.dimension_scores.brief_alignment)
    c3.metric("主体准确", evaluation.dimension_scores.subject_accuracy)
    c4.metric("风格匹配", evaluation.dimension_scores.style_match)
    c5, c6, c7 = st.columns(3)
    c5.metric("构图清晰", evaluation.dimension_scores.composition_clarity)
    c6.metric(_text_score_label(case), evaluation.dimension_scores.text_readability)
    c7.metric("实用性", evaluation.dimension_scores.practical_usability)

    st.markdown("**Failure Tags**")
    st.write(", ".join(evaluation.failure_tags) if evaluation.failure_tags else "暂无")
    st.markdown("**Primary Failure Reason**")
    st.write(evaluation.primary_failure_reason or "暂无")
    st.markdown("**Diagnosis**")
    st.write(evaluation.diagnosis)
    st.markdown("**Suggestions**")
    for suggestion in evaluation.suggestions:
        st.markdown(f"- {suggestion}")
    with st.expander("Revised Prompt", expanded=True):
        st.code(evaluation.revised_prompt or "暂无")

    opt_col, save_col = st.columns(2)
    with opt_col:
        if st.button("生成二轮优化 Prompt", use_container_width=True):
            try:
                optimized = optimize_prompt(case.confirmed_brief, case.final_prompt, evaluation)
                st.session_state[opt_key] = optimized
                st.success("二轮优化 Prompt 已生成。")
            except Exception as exc:
                st.error(f"优化失败：{exc}")
    with save_col:
        if st.button("保存评测结果", use_container_width=True):
            try:
                optimized = st.session_state.get(opt_key)
                if optimized:
                    evaluation.revised_prompt = optimized.final_prompt
                case.evaluation_result = evaluation
                update_case(case)
                st.success("评测结果已保存。")
            except Exception as exc:
                st.error(f"保存失败：{exc}")

optimized_prompt = st.session_state.get(opt_key)
if optimized_prompt:
    st.subheader("二轮优化 Prompt")
    st.code(optimized_prompt.final_prompt)
    st.markdown("**修改点**")
    for change in optimized_prompt.changes_from_draft:
        st.markdown(f"- {change}")

show_json_expander("当前 Evaluation JSON", evaluation if evaluation else {})
