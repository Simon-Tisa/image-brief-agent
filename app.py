from __future__ import annotations

import streamlit as st

from utils.ui_utils import render_flow_caption


st.set_page_config(
    page_title="Image Brief Agent",
    layout="wide",
)

st.title("Image Brief Agent")
st.subheader("AI 生图需求确认与 Prompt 策略工作台")
st.markdown("**把模型隐式的 Prompt 扩写变成可见、可编辑、可确认的 Image Brief，减少无效生成。**")
render_flow_caption()

st.divider()

left, right = st.columns([1.15, 0.85], gap="large")

with left:
    st.markdown("### 项目背景")
    st.write(
        "很多 AI 生图产品会在后台自动扩写用户 Prompt，但用户看不到模型到底如何理解需求，"
        "也无法在生成前修正偏差。用户只输入“高级感 AI 产品海报”时，系统可能默认生成深色赛博科技风，"
        "但用户真正想要的可能是白底极简苹果风。"
    )
    st.write(
        "Image Brief Agent 将这段隐式 Prompt Rewrite 过程显性化：先解析需求、评估模糊度，"
        "再让用户确认结构化 Brief，最后生成 Final Prompt、Mock 图像，并对结果进行评测和失败归因。"
    )

    st.markdown("### 核心流程")
    st.info(
        "用户输入 → 需求解析 → 模糊度评分 → Image Brief 确认 → Final Prompt → "
        "图像生成 → 结果评测 → 失败归因 → 二轮优化建议"
    )

with right:
    st.markdown("### 核心模块")
    st.markdown(
        """
- 需求解析
- 模糊度评分
- Image Brief 确认面板
- Final Prompt 生成
- Mock 图像生成 / 图像上传
- 结果评测
- 失败归因
- 案例库
- Dashboard
"""
    )

    st.markdown("### 技术栈")
    st.write("Python, Streamlit, Pydantic v2, Pandas, Pillow, Matplotlib")

st.divider()

st.markdown("### 页面导航")
col0, col1, col2, col3, col4, col5 = st.columns(6)
with col0:
    st.markdown("**0. User Flow**")
    st.caption("普通用户入口：单页完成确认、生成、评估和二轮优化")
with col1:
    st.markdown("**1. Create Brief**")
    st.caption("输入需求，生成 Brief 与模糊度评分")
with col2:
    st.markdown("**2. Confirm and Generate**")
    st.caption("确认 Brief，生成 Final Prompt 和 Mock 图")
with col3:
    st.markdown("**3. Evaluate Result**")
    st.caption("评测图像结果，输出失败归因")
with col4:
    st.markdown("**4. Case Library**")
    st.caption("查看、删除、导出案例报告")
with col5:
    st.markdown("**5. Dashboard**")
    st.caption("查看产品数据闭环和优化洞察")
