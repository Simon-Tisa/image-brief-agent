## 当前版本

v0.1 Mock MVP

当前版本已完成完整产品流程的 Mock 闭环，包括需求解析、模糊度评分、Image Brief 确认面板、Final Prompt 生成、Mock 图像生成、结果评测、失败归因和 Dashboard。后续版本将接入真实 LLM、生图 API 和多模态评测模型。

# Image Brief Agent：AI 生图需求确认与 Prompt 策略工作台

Image Brief Agent 是一个 Streamlit Web MVP，用于把 AI 生图产品中隐式的 Prompt Rewrite 过程显性化为可见、可编辑、可确认的 Image Brief，并在生成后完成评测、失败归因和二轮优化建议。

## 项目背景

很多 AI 生图产品会在后台自动扩写用户 prompt，但用户看不到模型如何理解自己的需求，也无法在生成前修正偏差。用户只输入“帮我生成一个高级感 AI 产品海报”时，系统可能自动理解成深色赛博科技风，但用户真正想要的可能是白底极简苹果风。隐式扩写不可见会导致无效生成、反复试错和用户挫败感。

## 核心价值

本项目将隐式 prompt rewrite 显性化为可见、可编辑、可确认的 Image Brief。系统先解析模糊需求，拆解为任务类型、使用场景、主体、风格、版式、文字、尺寸、禁忌项和成功标准等字段，再通过需求模糊度评分决定是否触发确认面板。

## 核心流程

用户输入 → 需求解析 → 模糊度评分 → Image Brief 确认 → Final Prompt → 图像生成 → 结果评测 → 失败归因 → 二轮优化建议

## 功能模块

- 用户专用单页生图流程
- 需求解析
- 需求模糊度评分
- Image Brief 确认面板
- Final Prompt 生成
- Mock 图像生成 / 图像上传
- 生成结果评测
- 失败归因
- 案例库
- Dashboard
- Markdown 报告导出

## 技术栈

Python, Streamlit, Pydantic v2, Pandas, Pillow, Matplotlib

## 运行方式

```bash
pip install -r requirements.txt
streamlit run app.py
```

默认使用 Mock 模式，不需要任何 API Key。后续可在 `.env` 中配置真实 LLM、生图 API 和多模态评测 API。

## 页面入口

- `User Flow`：普通用户入口，单页完成“输入需求 → 确认 Brief → 生成图片 → 评估结果 → 二轮优化 → 再生成”。
- `Create Brief / Confirm Brief / Evaluate Result`：工作台入口，用于拆解查看每一步。
- `Case Library / Dashboard`：案例管理、报告导出和产品洞察。

普通体验优先使用 `User Flow`。工作台页面更适合调试、面试展示和产品分析。

## 接入真实模型 API

项目已经预留并实现了四类真实 API 接入口，Mock 模式仍然保留。当前支持 OpenAI API 和 OpenRouter。要启用真实模型，请先复制环境变量文件：

```bash
copy .env.example .env
```

### OpenRouter 配置

```env
LLM_PROVIDER=openrouter
IMAGE_PROVIDER=openrouter
EVALUATOR_PROVIDER=openrouter
OPENROUTER_API_KEY=你的 OpenRouter API Key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_HTTP_REFERER=http://localhost:8501
OPENROUTER_APP_TITLE=Image Brief Agent

LLM_BRIEF_MODEL=openai/gpt-4o-mini
LLM_PROMPT_MODEL=anthropic/claude-sonnet-4.5
EVALUATOR_MODEL=google/gemini-2.5-pro
IMAGE_MODEL=google/gemini-2.5-flash-image
IMAGE_SIZE=1024x1024
IMAGE_QUALITY=medium
```

OpenRouter 推荐模型配置：

| 任务 | 默认推荐 | 选择理由 | 可升级选项 |
| --- | --- | --- | --- |
| LLM Brief Parser | `openai/gpt-4o-mini` | 需求解析是分类、抽取和结构化输出任务，成本敏感，适合轻量模型 | 更便宜可试 `google/gemini-2.5-flash` |
| LLM Prompt Planner | `anthropic/claude-sonnet-4.5` | Prompt 策略需要较强指令遵循和英文表达 | 成本敏感可试 `openai/gpt-4o-mini` |
| 多模态评测 | `google/gemini-2.5-pro` | 需要读取图片、对齐 Brief、输出结构化评分 | 成本敏感可试 `google/gemini-2.5-flash` |
| 真实生图 API | `google/gemini-2.5-flash-image` | OpenRouter 上的 image output 模型，适合 Demo 生图 | 可切换到其他支持 image output 的 OpenRouter 模型 |

如果某个 OpenRouter 模型提示不支持 `response_format`、`json_schema` 或 `image output`，请在 `.env` 中更换为支持该能力的模型。

### OpenAI 配置

```env
LLM_PROVIDER=openai
IMAGE_PROVIDER=openai
EVALUATOR_PROVIDER=openai
OPENAI_API_KEY=你的 OpenAI API Key

LLM_BRIEF_MODEL=gpt-5.4-nano
LLM_PROMPT_MODEL=gpt-5.4-mini
EVALUATOR_MODEL=gpt-5.4-mini
IMAGE_MODEL=gpt-image-2
```

页面中的模式选择集中在 Create Brief：

- `需求解析模式`：`mock` 或 `llm`
- `Prompt 规划模式`：`mock` 或 `llm`
- `图像生成模式`：`mock` 或 `api`
- `评测模式`：`mock` 或 `llm`

模式会保存到案例中，后续 Confirm Brief 和 Evaluate Result 页面只读取当前案例的模式，不再重复选择。没有配置 API Key 时，请选择 `mock` 模式，项目仍可完整运行。

## 项目目录结构

```text
image_brief_agent/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── core/
│   ├── __init__.py
│   ├── schema.py
│   ├── brief_parser.py
│   ├── ambiguity_scorer.py
│   ├── prompt_planner.py
│   ├── image_generator.py
│   ├── evaluator.py
│   ├── optimizer.py
│   ├── storage.py
│   └── report_generator.py
├── data/
│   ├── cases.json
│   ├── sample_requests.json
│   └── prompt_templates.json
├── pages/
│   ├── 0_User_Flow.py
│   ├── 1_Create_Brief.py
│   ├── 2_Confirm_and_Generate.py
│   ├── 3_Evaluate_Result.py
│   ├── 4_Case_Library.py
│   └── 5_Dashboard.py
├── utils/
│   ├── __init__.py
│   ├── json_utils.py
│   └── ui_utils.py
├── assets/
│   ├── generated/
│   └── uploads/
└── tests/
    ├── test_schema.py
    ├── test_ambiguity_scorer.py
    ├── test_brief_parser.py
    ├── test_prompt_planner.py
    ├── test_evaluator.py
    └── test_optimizer.py
```

## 需求模糊度评分规则

- 0-40：需求较清晰，可直接生成
- 41-70：中等模糊，建议用户确认 Image Brief
- 71-100：高度模糊，必须用户确认或补充需求后再生成

评分依据包括缺失字段、任务类型是否泛化、主体置信度等。核心缺失字段包括 use_case、subject、style、layout、text_requirement、aspect_ratio、must_have_elements、avoid_elements 和 success_criteria。

## 评测维度

- brief_alignment
- subject_accuracy
- style_match
- composition_clarity
- text_readability
- practical_usability

每个维度 1-5 分，overall_score 为平均分。评分标签：

- >= 4.2：优秀
- 3.5-4.2：可用
- < 3.5：需优化

## 失败标签体系

- brief_mismatch
- subject_deviation
- wrong_style
- cluttered_layout
- low_readability
- text_error_risk
- missing_required_elements
- not_publish_ready
- not_mobile_friendly
- not_practical_enough

## 项目差异化

这不是一个普通 Prompt 生成器，而是一个 Human-in-the-loop 的生成前需求确认与生成后评测闭环。它关注的是 AI 生图产品中的真实交互问题：用户需求模糊时，系统是否应该直接生成，还是先让用户确认模型理解。

项目完整覆盖：

- Understand：解析用户原始需求
- Score Risk：计算需求模糊度
- Confirm Brief：生成可编辑确认面板
- Plan Prompt：生成 Draft Prompt 和 Final Prompt
- Generate：Mock 图像生成或上传评测图像
- Evaluate：按已确认 Brief 评测结果
- Diagnose：输出失败标签和主失败原因
- Improve：生成二轮优化 Prompt

## 后续规划

- 接入真实 LLM
- 接入真实生图 API
- 接入多模态模型评测
- 增加 A/B 测试
- 增加用户反馈与人工复核
- 支持多模型对比

## 简历描述

**AI 生图需求确认与 Prompt 策略工作台｜Image Brief Agent**

· 面向 AI 生图产品中“用户需求模糊、系统隐式扩写不可见、生成结果易跑偏”的痛点，设计 Human-in-the-loop 的生成前任务确认流程；

· 构建 Image Brief 需求确认面板，将用户输入拆解为任务类型、使用场景、主体内容、风格、版式、文字、尺寸、禁忌项和成功标准等可编辑字段；

· 设计需求模糊度评分机制，根据缺失字段判断是否直接生成、建议确认或强制确认，平衡用户操作成本与生成失败风险；

· 搭建“需求解析—用户确认—Final Prompt 生成—图像生成—结果评测—失败归因—二轮优化建议”的轻量 Agentic Workflow MVP。
