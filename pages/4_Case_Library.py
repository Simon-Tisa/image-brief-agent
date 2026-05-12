from __future__ import annotations

import streamlit as st

from core.report_generator import generate_case_report
from core.storage import cases_to_dataframe, delete_case, load_cases
from utils.ui_utils import case_label, render_flow_caption, show_json_expander


st.set_page_config(page_title="Case Library", layout="wide")
st.title("Case Library｜案例库")
render_flow_caption()

cases = load_cases()
if not cases:
    st.info("暂无案例。请先到 Create Brief 页面创建。")
    st.stop()

df = cases_to_dataframe()
table_df = df.copy()
table_df["raw_request"] = table_df["raw_request"].fillna("").astype(str).str.slice(0, 60)
st.subheader("案例列表")
st.dataframe(
    table_df[
        [
            "case_id",
            "raw_request",
            "task_type",
            "ambiguity_score",
            "action",
            "overall_score",
            "failure_tags",
            "parse_mode",
            "prompt_mode",
            "image_mode",
            "eval_mode",
            "created_at",
            "updated_at",
        ]
    ],
    use_container_width=True,
    hide_index=True,
)

csv = df.to_csv(index=False).encode("utf-8-sig")
st.download_button("导出案例 CSV", csv, file_name="image_brief_agent_cases.csv", mime="text/csv")

st.divider()
labels = [case_label(case) for case in cases]
selected_label = st.selectbox("选择查看案例详情", labels)
case = cases[labels.index(selected_label)]

st.subheader("完整详情")
st.markdown("**原始需求**")
st.write(case.raw_request)

show_json_expander("Image Brief", case.image_brief, expanded=False)
show_json_expander("Ambiguity Score", case.ambiguity_score, expanded=False)
show_json_expander("Draft Prompt", case.draft_prompt, expanded=False)
show_json_expander("Confirmed Brief", case.confirmed_brief, expanded=False)
show_json_expander("Final Prompt", case.final_prompt, expanded=False)
show_json_expander("Image Result", case.image_result, expanded=False)
show_json_expander("Evaluation Result", case.evaluation_result, expanded=False)

report = generate_case_report(case)
download_col, delete_col = st.columns(2)
with download_col:
    st.download_button(
        "导出单个案例 Markdown 报告",
        report.encode("utf-8"),
        file_name=f"{case.case_id}_report.md",
        mime="text/markdown",
        use_container_width=True,
    )
with delete_col:
    if st.button("删除案例", use_container_width=True):
        if delete_case(case.case_id):
            st.success("案例已删除。请刷新页面查看最新列表。")
        else:
            st.error("删除失败：未找到该案例。")
