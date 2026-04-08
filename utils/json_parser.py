from __future__ import annotations

import json
import re
from typing import Any


def parse_json_object(raw_text: str | None) -> dict[str, Any] | None:
    if not raw_text or not isinstance(raw_text, str):
        return None

    try:
        parsed = json.loads(raw_text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    # Remove markdown fences if the response wraps JSON in a code block.
    cleaned = re.sub(r"```(?:json)?", "", raw_text, flags=re.IGNORECASE).strip()

    # Fallback: extract object-like substrings and try each one.
    for candidate in _extract_object_candidates(cleaned):
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue

    return None


def _extract_object_candidates(text: str) -> list[str]:
    candidates: list[str] = []
    stack = 0
    start_idx: int | None = None

    for idx, ch in enumerate(text):
        if ch == "{":
            if stack == 0:
                start_idx = idx
            stack += 1
        elif ch == "}" and stack > 0:
            stack -= 1
            if stack == 0 and start_idx is not None:
                candidates.append(text[start_idx : idx + 1])
                start_idx = None

    return candidates
