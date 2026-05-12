# Image Brief Agent

**AI 生图需求确认与 Prompt 策略工作台**

Image Brief Agent 是一个 Human-in-the-loop 的 AI 生图产品原型。它把模型隐式的 Prompt Rewrite 过程变成可见、可编辑、可确认的 Image Brief，并在生成后对图片进行评测、失败归因和二轮 Prompt 优化。

当前版本已经支持：

- 本地 Mock 完整闭环
- OpenRouter / OpenAI API 接入
- 用户专用单页流程
- 工作台式多页面调试流程
- 图片生成后评测与二轮优化
- 案例库、Dashboard 和 Markdown 报告导出

## 版本演进

### v0.1 Mock MVP

第一版重点验证核心产品假设：把隐式 Prompt Rewrite 显性化为 Image Brief。  
该版本使用本地规则和 Mock 图像生成，完成了需求解析、模糊度评分、Brief 确认、Final Prompt、Mock 图像、规则评测和案例库闭环。

### v0.2 API Workbench

第二版接入真实模型能力，同时保留 Mock fallback。  
该版本支持 OpenRouter / OpenAI API，新增 LLM Brief Parser、LLM Prompt Planner、多模态评测和真实图像生成，并加入 Dashboard、失败标签和 Markdown 报告导出，形成可展示的 Prompt 策略工作台。

### v0.3 User Flow

当前版本在工作台基础上新增普通用户入口。  
复杂的调试信息、JSON 和多页面流程被收敛到 `User Flow` 单页体验中，用户只需要输入需求、确认 Brief、生成图片、查看评估结果，并可一键生成二轮优化 Prompt 和再次生成图片。

## 项目背景

很多 AI 生图产品会在后台自动扩写用户 prompt，但用户看不到模型如何理解自己的需求，也无法在生成前修正偏差。

例如用户输入：

```text
帮我生成一个高级感 AI 产品海报
```

系统可能默认理解成深色赛博科技风，但用户真正想要的可能是白底极简苹果风。由于系统内部扩写不可见，用户只能等图片生成失败后再重新试，造成无效生成、反复试错和挫败感。

本项目的核心思路是：

```text
不要直接替用户生成图片，而是先让用户确认模型如何理解需求。
```

## 核心流程

```text
用户输入
→ 需求解析
→ 模糊度评分
→ Image Brief 确认
→ Final Prompt 生成
→ 图像生成
→ 结果评测
→ 失败归因
→ 二轮优化 Prompt
→ 再生成
```

## 两类入口

### 1. User Flow：普通用户入口

`pages/0_User_Flow.py`

这是推荐体验入口。用户只需要完成一条主流程：

1. 输入生图需求
2. 查看并修改系统生成的 Image Brief
3. 确认 Brief 并生成图片
4. 查看评估结果
5. 不满意时一键生成二轮优化 Prompt
6. 用二轮 Prompt 再生成图片

高级模式选择被放到侧边栏，不干扰普通用户。

### 2. Workbench：策略工作台入口

以下页面用于调试、面试展示和产品分析：

- `Create Brief`：需求解析与模糊度评分
- `Confirm Brief`：确认 Brief、生成 Final Prompt 和图片
- `Evaluate Result`：评估图片、失败归因、二轮优化
- `Case Library`：案例库、删除、CSV / Markdown 导出
- `Dashboard`：模糊度、失败标签、评分维度和产品洞察

## 当前模型配置

项目默认仍可在 Mock 模式下完整运行，不需要 API Key。  
如果使用真实模型，当前推荐通过 OpenRouter 接入。

`.env.example` 中的默认模型配置为：

```env
LLM_PROVIDER=mock
IMAGE_PROVIDER=mock
EVALUATOR_PROVIDER=mock

OPENROUTER_API_KEY=
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_HTTP_REFERER=http://localhost:8501
OPENROUTER_APP_TITLE=Image Brief Agent

LLM_BRIEF_MODEL=qwen/qwen3.5-35b-a3b
LLM_PROMPT_MODEL=qwen/qwen3.5-35b-a3b
EVALUATOR_MODEL=qwen/qwen3.5-27b
IMAGE_MODEL=bytedance-seed/seedream-4.5
IMAGE_SIZE=1024x1024
IMAGE_QUALITY=medium
```

推荐用途：

| 环节 | 当前模型 | 用途 |
| --- | --- | --- |
| LLM Brief Parser | `qwen/qwen3.5-35b-a3b` | 解析用户需求，输出结构化 Image Brief |
| LLM Prompt Planner | `qwen/qwen3.5-35b-a3b` | 根据已确认 Brief 生成英文 Final Prompt |
| Multimodal Evaluator | `qwen/qwen3.5-27b` | 读取图片并按 Brief 评测结果 |
| Image Generation | `bytedance-seed/seedream-4.5` | 真实图片生成 |

说明：

- OpenRouter 模型可用性会变化，如果某个模型报 404、429 或不支持结构化输出，可以直接在 `.env` 中替换模型 ID。
- `IMAGE_MODEL` 必须是支持 image output 的模型，普通文本模型不能用于真实生图。
- 项目对 LLM Prompt Planner 和 LLM Evaluator 做了 fallback：API 不稳定时会自动退回本地规则结果，保证产品流程不中断。

## 运行方式

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 启动项目

```bash
streamlit run app.py
```

如果使用指定 Conda 环境：

```powershell
C:\ProgramData\Anaconda\envs\imagebrief\python.exe -m streamlit run app.py
```

浏览器打开：

```text
http://localhost:8501
```

## API 配置

复制环境变量模板：

```powershell
copy .env.example .env
```

### 使用 Mock 模式

无需填写 Key，保持：

```env
LLM_PROVIDER=mock
IMAGE_PROVIDER=mock
EVALUATOR_PROVIDER=mock
```

### 使用 OpenRouter

```env
LLM_PROVIDER=openrouter
IMAGE_PROVIDER=openrouter
EVALUATOR_PROVIDER=openrouter
OPENROUTER_API_KEY=你的 OpenRouter Key
```

注意：

- `.env` 已被 `.gitignore` 忽略，不要提交真实 Key。
- `.env.example` 只能放占位字段，不能放真实 Key。

### 使用 OpenAI

也支持 OpenAI API：

```env
LLM_PROVIDER=openai
IMAGE_PROVIDER=openai
EVALUATOR_PROVIDER=openai
OPENAI_API_KEY=你的 OpenAI Key

LLM_BRIEF_MODEL=gpt-5.4-nano
LLM_PROMPT_MODEL=gpt-5.4-mini
EVALUATOR_MODEL=gpt-5.4-mini
IMAGE_MODEL=gpt-image-2
```

## Image Brief 字段

系统会把用户需求拆解为：

- task_type
- use_case
- target_audience
- subject
- style
- tone
- layout
- color_preference
- text_requirement
- aspect_ratio
- must_have_elements
- avoid_elements
- success_criteria

即使原始需求很模糊，系统也会先生成一版完整 Brief，用户只需要修改或确认。

## 模糊度评分

系统根据缺失字段和置信度计算需求模糊度：

- `0-40`：需求较清晰，可直接生成
- `41-70`：中等模糊，建议确认
- `71-100`：高度模糊，必须确认

核心缺失字段包括：

- use_case
- subject
- style
- layout
- text_requirement
- aspect_ratio
- must_have_elements
- avoid_elements
- success_criteria

## 评测维度

生成后评测包含六个维度：

- brief_alignment
- subject_accuracy
- style_match
- composition_clarity
- text_readability / text_applicability
- practical_usability

如果 Brief 明确不需要文字，文字维度会被视为“文本适配”，不会因为图片没有文字而拉低分数。

评分解释：

- `>= 4.2`：优秀
- `3.5 - 4.2`：可用
- `< 3.5`：需优化

## 失败标签

评测模块会输出失败标签：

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

这些标签会驱动二轮 Prompt 优化。

## 项目结构

```text
image_brief_agent/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── core/
│   ├── schema.py
│   ├── llm_client.py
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

## 测试

```bash
python -m pytest -q
```

当前测试覆盖：

- Pydantic schema 创建
- 需求类型识别
- 模糊度评分
- Prompt Planner 关键约束
- Evaluator 评分范围与文字需求逻辑
- Optimizer 失败标签触发逻辑

## GitHub 上传注意

上传前请确认：

```bash
git check-ignore -v .env
git ls-files .env
```

`.env` 应该被忽略，且 `git ls-files .env` 没有任何输出。

建议清空本地案例库：

```powershell
Set-Content -Path data\cases.json -Value "[]" -Encoding UTF8
```

## License

This repository is publicly visible for portfolio, demonstration, and review purposes only.

All rights reserved. No permission is granted to use, copy, modify, distribute, sublicense, publish, sell, commercialize, or create derivative works from this project without explicit written permission from the author.

## 项目差异化

这不是一个普通 Prompt 优化器，而是一个生成前确认与生成后评测闭环：

- 生成前：把模型理解拆成可编辑 Brief
- 生成中：根据确认后的 Brief 生成 Final Prompt
- 生成后：按 Brief 评测图片是否符合需求
- 失败后：输出失败标签、诊断和二轮优化 Prompt

本质是一个轻量 Agentic Workflow：

```text
Understand → Score Risk → Confirm Brief → Plan Prompt → Generate → Evaluate → Diagnose → Improve
```

## 后续规划

- 增加用户反馈和人工评分
- 增加多模型对比
- 增加 Prompt / 图片版本管理
- 增加 A/B 测试看板
- 支持云端案例库
- 支持团队协作与审核流

## 简历描述

**AI 生图需求确认与 Prompt 策略工作台｜Image Brief Agent**

- 面向 AI 生图产品中“用户需求模糊、系统隐式扩写不可见、生成结果易跑偏”的痛点，设计 Human-in-the-loop 的生成前任务确认流程。
- 构建 Image Brief 需求确认面板，将用户输入拆解为任务类型、使用场景、主体内容、风格、版式、文字、尺寸、禁忌项和成功标准等可编辑字段。
- 设计需求模糊度评分机制，根据缺失字段判断是否直接生成、建议确认或强制确认，平衡用户操作成本与生成失败风险。
- 搭建“需求解析 → 用户确认 → Final Prompt 生成 → 图像生成 → 结果评测 → 失败归因 → 二轮优化建议”的轻量 Agentic Workflow MVP。
