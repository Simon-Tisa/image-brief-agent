# Image Brief Agent

**Zhongguo Cai** · Lead developer · [中文文档](README.zh-CN.md) · [Annotated demo](docs/medical-figure.md) · [User Flow](pages/0_User_Flow.py)

A request for a “simple figure” leaves room for very different interpretations. This Streamlit prototype shows the assumptions behind an image prompt, lets the user edit them before generation, and checks the result against the approved brief.

<picture>
  <source media="(max-width: 700px)" srcset="docs/figures/case-mobile.svg">
  <img src="docs/figures/case.svg" width="100%" alt="A request for a medical imaging figure scores 75 out of 100 for ambiguity. A reviewer specifies a 4:3 diagram with a fundus image, a vessel mask and an overlay.">
</picture>

*Worked example using the local parser. The vector drawings illustrate the reviewer’s plan. The app’s mock generator produces a placeholder.*

## What changes after review?

The [first sample request](data/sample_requests.json#L1-L6) asks for a simple overview figure for a medical imaging paper. The parser infers a widescreen layout. In this example, the reviewer chooses a narrower figure to fit a manuscript. The [scorer](core/ambiguity_scorer.py) flags six omissions and returns **75/100**. The automated workflow pauses for confirmation.

| Decision | Initial suggestion | Reviewer’s edit |
| --- | --- | --- |
| Subject | Medical imaging overview | Retinal vessel segmentation |
| Layout | Pipeline or multiple panels | Three panels, left to right |
| Labels | Unspecified | Fundus, Mask, Overlay |
| Aspect ratio | 16:9 | 4:3 |

The prompt planner carries those choices into generation. A reviewer can inspect the prompt, evaluate the image, then decide whether to run a second pass. [See the actual prompt and reproduce the example →](docs/medical-figure.md)

<details>
<summary>What makes the agent pause? Follow the score from 75 to 65 to 35.</summary>

![The original request requires approval at 75. Specifying 4:3 lowers the score to 65. Naming the three images and their labels lowers it to 35.](docs/figures/ambiguity.svg)

Here I change the wording **before** the reviewer opens the brief. The 4:3 ratio resolves one missing field worth 10 points. Naming the required images and their labels resolves two more worth 15 points each. At 35, the scorer recommends generation even though the panel order is still open. A reviewer can still choose the left-to-right layout above.

Try it from the repository root after installing the dependencies. The local rules score missing information in this example. No model runs, and the score says nothing about image quality.

```python
from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import parse_raw_request_to_brief

request = "生成一个医学影像论文概述图，简洁一点"
for edit in ("", "，比例 4:3", "，文案为 Fundus、Mask、Overlay，包含眼底图、血管掩膜、叠加图"):
    request += edit
    brief = parse_raw_request_to_brief(request, mode="mock")
    result = score_ambiguity(brief)
    print(result.score, result.action)
```

```text
75 must_confirm
65 suggest_confirm
35 direct_generate
```

</details>

## How it works

```mermaid
flowchart LR
    B["Draft and score brief"] --> H["Human review"]
    H --> P["Plan prompt"]
    P --> G["Generate image"]
    G --> E["Evaluate against brief"]
    E -->|Optional revision| P
    E --> C["Update saved case"]
    classDef review fill:#d1faf2,stroke:#158577,color:#123e39
    class H review
```

- **Interpret.** The [parser](core/brief_parser.py) records which fields came from the user and which were inferred. Missing constraints and low confidence contribute to the ambiguity score.
- **Confirm.** [User Flow](pages/0_User_Flow.py) always offers an editable brief. The [workbench](pages/2_Confirm_and_Generate.py) also supports an automatic run that pauses for unconfirmed high-ambiguity cases.
- **Evaluate.** The [evaluator](core/evaluator.py) checks alignment, subject, style, composition, text and usability. The [optimizer](core/optimizer.py) uses issues such as clutter or illegible text to suggest targeted changes.
- **Inspect.** The [case library](pages/4_Case_Library.py) and [dashboard](pages/5_Dashboard.py) expose saved prompts, evaluation results and recurring failure tags.

## Running the prototype

The interface is in Chinese. For authorized local review, install the [dependencies](requirements.txt) in a virtual environment and start the app from the repository root.

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open **User Flow** in the sidebar. Paste `生成一个医学影像论文概述图，简洁一点`, select **生成可确认 Brief** to draft a brief, then **确认 Brief 并生成图片** to approve your edits and generate an image.

| Mode | What runs |
| --- | --- |
| **Mock** · default, no key | Local rules parse the request and plan a prompt. Pillow draws a placeholder. The evaluator checks prompt and brief consistency without inspecting pixels. |
| **API** · optional | OpenAI or OpenRouter can parse, plan, generate and evaluate. Each stage can use a different mode. The planner and evaluator can fall back to local rules on API errors. |

For API runs, copy [`.env.example`](.env.example) to a local `.env`, choose compatible models and supply your own credentials. Keep keys out of version control. The [configuration guide](README.zh-CN.md#api-配置) covers both providers.

Run `python -m pytest -q` for the [unit tests](tests/). They cover the schema, parser, ambiguity scoring, prompt planning, evaluation and revision logic. They do not measure live model performance.

## License

This repository is public for portfolio, demonstration and review. All rights reserved. See the [license](LICENSE) for the terms of use.
