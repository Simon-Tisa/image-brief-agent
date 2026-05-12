from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


FieldSource = Literal["user", "inferred", "default", "edited", "system"]
TaskType = Literal[
    "academic_figure",
    "poster",
    "social_media_cover",
    "workflow_diagram",
    "icon_or_illustration",
    "product_mockup",
    "other",
]
AmbiguityLevel = Literal["clear", "medium", "high"]
AmbiguityAction = Literal["direct_generate", "suggest_confirm", "must_confirm"]
ImageMode = Literal["mock", "api", "uploaded"]
EvaluatorMode = Literal["mock", "llm", "human"]

TASK_TYPES: tuple[str, ...] = (
    "academic_figure",
    "poster",
    "social_media_cover",
    "workflow_diagram",
    "icon_or_illustration",
    "product_mockup",
    "other",
)


def now_iso() -> str:
    """Return a timezone-aware ISO timestamp."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    """Create a short stable identifier with a readable prefix."""
    safe_prefix = (prefix or "id").strip().lower().replace(" ", "_")
    return f"{safe_prefix}_{uuid4().hex[:12]}"


class FieldValue(BaseModel):
    """A structured field value with provenance and confidence."""

    model_config = ConfigDict(validate_assignment=True)

    value: str | int | float | list[str] | None = None
    source: FieldSource = "default"
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    note: str | None = None


def _field(
    value: str | int | float | list[str] | None = None,
    source: FieldSource = "default",
    confidence: float = 0.0,
    note: str | None = None,
) -> FieldValue:
    return FieldValue(value=value, source=source, confidence=confidence, note=note)


class ImageBrief(BaseModel):
    """The user-visible and editable image generation brief."""

    model_config = ConfigDict(validate_assignment=True)

    task_type: FieldValue = Field(
        default_factory=lambda: _field("other", "default", 0.4, "未识别到明确任务类型")
    )
    use_case: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    target_audience: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    subject: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    style: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    tone: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    layout: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    color_preference: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    text_requirement: FieldValue = Field(
        default_factory=lambda: _field("未明确是否需要文字", "default", 0.2)
    )
    aspect_ratio: FieldValue = Field(default_factory=lambda: _field(None, "default", 0.0))
    must_have_elements: list[str] = Field(default_factory=list)
    avoid_elements: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
    inferred_fields: list[str] = Field(default_factory=list)

    @field_validator("task_type")
    @classmethod
    def validate_task_type(cls, value: FieldValue) -> FieldValue:
        if value.value not in TASK_TYPES:
            raise ValueError(f"task_type must be one of {', '.join(TASK_TYPES)}")
        return value


class AmbiguityScore(BaseModel):
    """Ambiguity score and routing decision for an Image Brief."""

    score: int = Field(default=0, ge=0, le=100)
    level: AmbiguityLevel = "clear"
    action: AmbiguityAction = "direct_generate"
    reasons: list[str] = Field(default_factory=list)
    missing_field_weights: dict[str, int] = Field(default_factory=dict)


class DraftPrompt(BaseModel):
    draft_prompt: str = ""
    negative_prompt: str = ""
    strategy_explanation: str = ""
    assumptions: list[str] = Field(default_factory=list)


class FinalPrompt(BaseModel):
    final_prompt: str = ""
    negative_prompt: str = ""
    based_on_confirmed_brief: bool = True
    changes_from_draft: list[str] = Field(default_factory=list)


class ImageResult(BaseModel):
    image_id: str = Field(default_factory=lambda: new_id("img"))
    image_path: str | None = None
    image_url: str | None = None
    prompt_used: str = ""
    mode: ImageMode = "mock"
    created_at: str = Field(default_factory=now_iso)


class DimensionScores(BaseModel):
    brief_alignment: float = Field(default=3.0, ge=1.0, le=5.0)
    subject_accuracy: float = Field(default=3.0, ge=1.0, le=5.0)
    style_match: float = Field(default=3.0, ge=1.0, le=5.0)
    composition_clarity: float = Field(default=3.0, ge=1.0, le=5.0)
    text_readability: float = Field(default=3.0, ge=1.0, le=5.0)
    practical_usability: float = Field(default=3.0, ge=1.0, le=5.0)


class EvaluationResult(BaseModel):
    overall_score: float = Field(default=3.0, ge=1.0, le=5.0)
    dimension_scores: DimensionScores = Field(default_factory=DimensionScores)
    failure_tags: list[str] = Field(default_factory=list)
    primary_failure_reason: str | None = None
    diagnosis: str = ""
    suggestions: list[str] = Field(default_factory=list)
    revised_prompt: str | None = None
    evaluator_mode: EvaluatorMode = "mock"
    created_at: str = Field(default_factory=now_iso)


class WorkflowModes(BaseModel):
    parse_mode: Literal["mock", "llm"] = "mock"
    prompt_mode: Literal["mock", "llm"] = "mock"
    image_mode: Literal["mock", "api"] = "mock"
    eval_mode: Literal["mock", "llm"] = "mock"


class CaseRecord(BaseModel):
    case_id: str = Field(default_factory=lambda: new_id("case"))
    raw_request: str = ""
    image_brief: ImageBrief | None = None
    ambiguity_score: AmbiguityScore | None = None
    draft_prompt: DraftPrompt | None = None
    confirmed_brief: ImageBrief | None = None
    final_prompt: FinalPrompt | None = None
    image_result: ImageResult | None = None
    evaluation_result: EvaluationResult | None = None
    workflow_modes: WorkflowModes = Field(default_factory=WorkflowModes)
    user_rating: int | None = Field(default=None, ge=1, le=5)
    user_comment: str | None = None
    created_at: str = Field(default_factory=now_iso)
    updated_at: str = Field(default_factory=now_iso)

    def to_json_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


def create_empty_case(raw_request: str) -> CaseRecord:
    """Create a new case with only the original user request."""
    timestamp = now_iso()
    return CaseRecord(
        case_id=new_id("case"),
        raw_request=raw_request,
        created_at=timestamp,
        updated_at=timestamp,
    )
