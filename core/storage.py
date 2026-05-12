from __future__ import annotations

from pathlib import Path

import pandas as pd

from core.schema import CaseRecord, now_iso
from utils.json_utils import safe_load_json, safe_save_json


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CASES_PATH = PROJECT_ROOT / "data" / "cases.json"


def load_cases() -> list[CaseRecord]:
    raw_cases = safe_load_json(CASES_PATH, [])
    if not isinstance(raw_cases, list):
        return []
    cases: list[CaseRecord] = []
    for raw_case in raw_cases:
        try:
            cases.append(CaseRecord.model_validate(raw_case))
        except Exception:
            continue
    return cases


def save_cases(cases: list[CaseRecord]) -> None:
    safe_save_json(CASES_PATH, [case.model_dump(mode="json") for case in cases])


def add_case(case: CaseRecord) -> CaseRecord:
    cases = load_cases()
    case.updated_at = now_iso()
    cases.append(case)
    save_cases(cases)
    return case


def get_case(case_id: str) -> CaseRecord | None:
    for case in load_cases():
        if case.case_id == case_id:
            return case
    return None


def update_case(case: CaseRecord) -> None:
    cases = load_cases()
    case.updated_at = now_iso()
    for index, existing in enumerate(cases):
        if existing.case_id == case.case_id:
            cases[index] = case
            break
    else:
        cases.append(case)
    save_cases(cases)


def delete_case(case_id: str) -> bool:
    cases = load_cases()
    remaining = [case for case in cases if case.case_id != case_id]
    if len(remaining) == len(cases):
        return False
    save_cases(remaining)
    return True


def _task_type(case: CaseRecord) -> str | None:
    brief = case.confirmed_brief or case.image_brief
    if brief:
        return str(brief.task_type.value)
    return None


def cases_to_dataframe() -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case in load_cases():
        evaluation = case.evaluation_result
        ambiguity = case.ambiguity_score
        rows.append(
            {
                "case_id": case.case_id,
                "raw_request": case.raw_request,
                "task_type": _task_type(case),
                "ambiguity_score": ambiguity.score if ambiguity else None,
                "ambiguity_level": ambiguity.level if ambiguity else None,
                "action": ambiguity.action if ambiguity else None,
                "overall_score": evaluation.overall_score if evaluation else None,
                "failure_tags": ", ".join(evaluation.failure_tags) if evaluation else "",
                "parse_mode": case.workflow_modes.parse_mode,
                "prompt_mode": case.workflow_modes.prompt_mode,
                "image_mode": case.workflow_modes.image_mode,
                "eval_mode": case.workflow_modes.eval_mode,
                "created_at": case.created_at,
                "updated_at": case.updated_at,
            }
        )
    return pd.DataFrame(
        rows,
        columns=[
            "case_id",
            "raw_request",
            "task_type",
            "ambiguity_score",
            "ambiguity_level",
            "action",
            "overall_score",
            "failure_tags",
            "parse_mode",
            "prompt_mode",
            "image_mode",
            "eval_mode",
            "created_at",
            "updated_at",
        ],
    )
