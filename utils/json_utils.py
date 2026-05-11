from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypeVar


T = TypeVar("T")


def safe_load_json(path: str | Path, default: T) -> T:
    """Load JSON without crashing on missing or damaged files."""
    file_path = Path(path)
    if not file_path.exists():
        return default

    try:
        with file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data
    except (json.JSONDecodeError, OSError, TypeError):
        return default


def safe_save_json(path: str | Path, data: Any) -> None:
    """Save JSON with stable formatting and UTF-8 output."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with file_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")

