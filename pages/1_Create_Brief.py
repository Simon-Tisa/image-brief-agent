from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import parse_raw_request_to_brief
from core.schema import WorkflowModes, create_empty_case
from core.storage import add_case
from utils.json_utils import safe_load_json
from utils.ui_utils import ambiguity_text, render_brief_summary, render_flow_caption, show_json_expander


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = PROJECT_ROOT / "data" / "sample_requests.json"


st.set_page_config(page_title="Create Brief", layout="wide")
st.title("Create Brief｜需求解析与模糊度评分")
render_flow_caption()
st.write("本页面用于将用户模糊生图需求转换为可见、可编辑、可确认的 Image Brief。")

samples = safe_load_json(SAMPLE_PATH, [])
sample_options = ["不使用示例"] + [item["raw_request"] for item in samples if isinstance(item, dict) and "raw_request" in item]

left, right = st.columns([0.9, 1.1], gap="large")

with left:
    st.subheader("输入需求")
    selected_sample = st.selectbox("选择示例需求", sample_options)
    st.markdown("**工作流模式**")
    mode_col1, mode_col2 = st.columns(2)
    with mode_col1:
        parse_mode = st.selectbox(
            "需求解析模式",
            ["mock", "llm"],
            help="mock 使用本地规则；llm 使用 LLM_PROVIDER、对应 API Key 和 LLM_BRIEF_MODEL。",
        )
        prompt_mode = st.selectbox(
            "Prompt 规划模式",
            ["mock", "llm"],
            help="后续 Confirm 页面会沿用这个模式。",
        )
    with mode_col2:
        image_mode = st.selectbox(
            "图像生成模式",
            ["mock", "api"],
            help="后续生成图像会沿用这个模式。",
        )
        eval_mode = st.selectbox(
            "评测模式",
            ["mock", "llm"],
            help="后续 Evaluate 页面会沿用这个模式。",
        )
    default_text = "" if selected_sample == "不使用示例" else selected_sample
    raw_request = st.text_area(
        "输入原始生图需求",
        value=default_text,
        height=180,
        placeholder="例如：帮我做一个高级感 AI 产品海报",
    )
    parse_clicked = st.button("解析需求", type="primary", use_container_width=True)

    if parse_clicked:
        try:
            brief = parse_raw_request_to_brief(raw_request, mode=parse_mode)
            ambiguity = score_ambiguity(brief)
            st.session_state["create_brief_raw_request"] = raw_request
            st.session_state["create_brief_brief"] = brief
            st.session_state["create_brief_ambiguity"] = ambiguity
            st.session_state["create_brief_modes"] = WorkflowModes(
                parse_mode=parse_mode,
                prompt_mode=prompt_mode,
                image_mode=image_mode,
                eval_mode=eval_mode,
            )
            st.success("需求解析完成")
        except Exception as exc:
            st.error(f"解析失败：{exc}")

with right:
    st.subheader("解析结果")
    brief = st.session_state.get("create_brief_brief")
    ambiguity = st.session_state.get("create_brief_ambiguity")
    saved_raw_request = st.session_state.get("create_brief_raw_request", "")

    if not brief or not ambiguity:
        st.info("请先在左侧输入需求并点击“解析需求”。")
    else:
        metric_col, level_col, action_col = st.columns(3)
        metric_col.metric("需求模糊度评分", ambiguity.score)
        level_col.metric("Level", ambiguity.level)
        action_col.metric("Action", ambiguity.action)
        st.caption(ambiguity_text(ambiguity.level))

        st.markdown("**模糊原因**")
        for reason in ambiguity.reasons:
            st.markdown(f"- {reason}")

        st.divider()
        st.markdown("**Image Brief**")
        render_brief_summary(brief)

        show_json_expander("查看 Image Brief JSON", brief)
        show_json_expander("查看 AmbiguityScore JSON", ambiguity)

        if st.button("保存案例并进入确认阶段", use_container_width=True):
            try:
                case = create_empty_case(saved_raw_request)
                case.image_brief = brief
                case.ambiguity_score = ambiguity
                case.workflow_modes = st.session_state.get("create_brief_modes", WorkflowModes())
                add_case(case)
                st.success(f"案例已保存：{case.case_id}。请进入 Confirm Brief 页面继续。")
            except Exception as exc:
                st.error(f"保存失败：{exc}")
