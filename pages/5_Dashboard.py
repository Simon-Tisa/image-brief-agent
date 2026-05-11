from __future__ import annotations

from collections import Counter

import pandas as pd
import streamlit as st

from core.storage import cases_to_dataframe, load_cases
from utils.ui_utils import render_flow_caption


st.set_page_config(page_title="Dashboard", layout="wide")
st.title("Dashboard｜需求模糊度与生成效果看板")
render_flow_caption()
st.write("看板用于观察需求模糊度、失败标签、评分维度和产品策略优化方向。")

cases = load_cases()
df = cases_to_dataframe()

if df.empty:
    st.info("暂无案例数据。请先创建案例并完成至少一次确认或评测。")
    st.stop()

total_cases = len(cases)
confirmed_count = sum(1 for case in cases if case.confirmed_brief)
evaluated_count = sum(1 for case in cases if case.evaluation_result)
avg_ambiguity = df["ambiguity_score"].dropna().mean()
avg_overall = df["overall_score"].dropna().mean()
must_confirm_ratio = (df["action"].eq("must_confirm").sum() / total_cases) if total_cases else 0

metric_cols = st.columns(6)
metric_cols[0].metric("总案例数", total_cases)
metric_cols[1].metric("已确认 Brief", confirmed_count)
metric_cols[2].metric("已评测案例", evaluated_count)
metric_cols[3].metric("平均模糊度", f"{avg_ambiguity:.1f}" if pd.notna(avg_ambiguity) else "暂无")
metric_cols[4].metric("平均效果评分", f"{avg_overall:.2f}" if pd.notna(avg_overall) else "暂无")
metric_cols[5].metric("must_confirm 占比", f"{must_confirm_ratio:.0%}")

st.divider()
chart_col1, chart_col2 = st.columns(2, gap="large")
with chart_col1:
    st.subheader("task_type 分布")
    task_counts = df["task_type"].fillna("unknown").value_counts()
    st.bar_chart(task_counts)

    st.subheader("action 分布")
    action_counts = df["action"].fillna("unknown").value_counts()
    st.bar_chart(action_counts)

with chart_col2:
    st.subheader("ambiguity level 分布")
    level_counts = df["ambiguity_level"].fillna("unknown").value_counts()
    st.bar_chart(level_counts)

    st.subheader("不同 task_type 的平均 overall_score")
    scored = df.dropna(subset=["overall_score", "task_type"])
    if scored.empty:
        st.info("暂无评测评分，完成评测后显示。")
    else:
        st.bar_chart(scored.groupby("task_type")["overall_score"].mean())

st.divider()
chart_col3, chart_col4 = st.columns(2, gap="large")

with chart_col3:
    st.subheader("failure_tags Top 10")
    tag_counter: Counter[str] = Counter()
    for case in cases:
        if case.evaluation_result:
            tag_counter.update(case.evaluation_result.failure_tags)
    if tag_counter:
        st.bar_chart(pd.Series(dict(tag_counter.most_common(10))))
    else:
        st.info("暂无失败标签。")

with chart_col4:
    st.subheader("六个评分维度平均值")
    dimension_rows = []
    for case in cases:
        if case.evaluation_result:
            dimension_rows.append(case.evaluation_result.dimension_scores.model_dump())
    if dimension_rows:
        dimension_df = pd.DataFrame(dimension_rows)
        st.bar_chart(dimension_df.mean().sort_values(ascending=False))
    else:
        st.info("暂无维度评分。")

st.divider()
st.subheader("产品洞察")

insights: list[str] = []
if df["ambiguity_score"].notna().any() and df["task_type"].notna().any():
    ambiguity_by_task = df.dropna(subset=["ambiguity_score", "task_type"]).groupby("task_type")["ambiguity_score"].mean()
    if not ambiguity_by_task.empty:
        most_ambiguous = ambiguity_by_task.sort_values(ascending=False).index[0]
        insights.append(f"{most_ambiguous} 类需求平均模糊度最高，建议优先优化该场景的确认表单。")

if tag_counter:
    top_tag, top_count = tag_counter.most_common(1)[0]
    insights.append(f"最常见失败标签是 {top_tag}，出现 {top_count} 次，说明该风险需要在生成前被显式提示。")

missing_counter: Counter[str] = Counter()
for case in cases:
    brief = case.image_brief or case.confirmed_brief
    if brief:
        missing_counter.update(brief.missing_fields)
if missing_counter:
    field, count = missing_counter.most_common(1)[0]
    insights.append(f"最常缺失字段是 {field}，出现 {count} 次，可考虑在输入阶段增加引导问题。")

if df["overall_score"].notna().any() and df["task_type"].notna().any():
    score_by_task = df.dropna(subset=["overall_score", "task_type"]).groupby("task_type")["overall_score"].mean()
    if not score_by_task.empty:
        weakest_task = score_by_task.sort_values().index[0]
        insights.append(f"{weakest_task} 类任务平均效果评分最低，适合增加模板化 Prompt 策略或人工确认。")

if not insights:
    insights.append("数据量仍不足，建议先跑通 5 个以上案例，再观察任务类型、模糊度和失败标签分布。")

for insight in insights:
    st.markdown(f"- {insight}")

st.markdown("**产品优化建议**")
pm_suggestions = [
    "对高模糊需求增加确认面板，避免系统直接替用户决定风格、主体和文字。",
    "对海报场景增加风格模板，区分深色科技、白底极简、品牌活动等常见方向。",
    "对带文字需求增加文字风险提示，引导用户使用短标题或后期编辑文字。",
    "对流程图场景建议引导用户选择结构化图形模板，先确认节点和箭头关系。",
]
for suggestion in pm_suggestions:
    st.markdown(f"- {suggestion}")
