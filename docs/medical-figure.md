# Medical imaging figure · A local run

[Image Brief Agent](../README.md) · [Source request](../data/sample_requests.json#L1-L6) · [Scoring rules](../core/ambiguity_scorer.py)

The user asks for a simple overview figure for a medical imaging paper. The parser can identify an academic figure, but the request leaves the content and format open. A reviewer chooses a three-panel explanation of retinal vessel segmentation.

## Why the workflow pauses

The mock parser supplies editable defaults even when the user leaves a field unspecified. The scorer still counts those omissions. In this run the six missing constraints add up to **75**, above the required-confirmation threshold of 70.

| Missing information | Points |
| --- | ---: |
| Layout | 10 |
| Text requirements | 15 |
| Aspect ratio | 10 |
| Required elements | 15 |
| Elements to avoid | 10 |
| Success criteria | 15 |

The sample file labels this request `medium`. The current rule-based scorer returns `high`. The labels in the sample file describe expectations, not measured predictions.

## Reproduce the review

In an authorized local checkout with the project dependencies installed, run this snippet from the repository root. It supplies explicit reviewer choices, writes one placeholder image under `assets/generated/`, and prints the prompt and evaluation trace. It does not call an external model.

```python
import json
from pathlib import Path

from core.ambiguity_scorer import score_ambiguity
from core.brief_parser import complete_brief_with_defaults, parse_raw_request_to_brief
from core.evaluator import evaluate_result
from core.image_generator import generate_mock_image
from core.optimizer import optimize_prompt
from core.prompt_planner import generate_draft_prompt, generate_final_prompt
from core.schema import FieldValue

samples = json.loads(Path("data/sample_requests.json").read_text(encoding="utf-8"))
request = samples[0]["raw_request"]
brief = complete_brief_with_defaults(request, parse_raw_request_to_brief(request))
score = score_ambiguity(brief)
print(request)
print(brief.task_type.value, score.score, score.level, score.action)
print(", ".join(brief.missing_fields))

# These choices come from the reviewer.
confirmed = brief.model_copy(deep=True)
for name, value in {
    "subject": "A retinal vessel segmentation pipeline",
    "layout": "Three panels, left to right",
    "text_requirement": "Use the labels Fundus, Mask and Overlay",
    "aspect_ratio": "4:3",
}.items():
    setattr(confirmed, name, FieldValue(value=value, source="edited", confidence=1.0))
confirmed.must_have_elements = ["Fundus", "Mask", "Overlay"]
confirmed.missing_fields = []

draft = generate_draft_prompt(request, confirmed)
plan = generate_final_prompt(confirmed, draft)
print(plan.final_prompt)

placeholder = generate_mock_image(plan.final_prompt)
evaluation = evaluate_result(confirmed, plan, placeholder)
revision = optimize_prompt(confirmed, plan, evaluation)
print(evaluation.failure_tags)
print(revision.final_prompt[len(plan.final_prompt):].strip())
```

## Recorded output

```text
生成一个医学影像论文概述图，简洁一点
academic_figure 75 high must_confirm
aspect_ratio, avoid_elements, layout, must_have_elements, success_criteria, text_requirement
Create a clean academic infographic on a white background.
Task type: academic figure.
Use case: 用于论文或科研展示.
Target audience: 学术评审或研究人员.
Main subject: A retinal vessel segmentation pipeline.
Visual style: 简洁; include clean academic infographic, white background, publication-ready, journal-friendly, minimal text.
Tone: rigorous, minimal, professional.
Layout and composition: Three panels, left to right; use structured layout, pipeline, multi-panel layout, readable labels, arrows/modules.
Color preference: white background with medical blue/green accents.
Text requirements: Use the labels Fundus, Mask and Overlay. Use readable labels, legible text, clear typography, and avoid tiny or distorted text.
Aspect ratio: 4:3.
Must-have elements: Fundus, Mask, Overlay.
Success criteria: structured, readable, publication-friendly, logical hierarchy.
[]
Next-round optimization instructions:
- Keep the confirmed brief unchanged and only refine color balance, spacing, and local visual polish.
```

The empty list means the local evaluator raised no failure tags. It checks the prompt against the brief, so this result says nothing about the visual accuracy of retinal vessels. To assess a generated image, use the multimodal evaluation path or review it directly.
