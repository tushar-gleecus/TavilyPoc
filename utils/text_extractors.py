from __future__ import annotations

import re
from typing import Any


_HAZARDOUS_TERMS: tuple[str, ...] = (
    "lead",
    "mercury",
    "cadmium",
    "hexavalent chromium",
    "pbb",
    "pbde",
    "lithium",
    "cobalt",
    "nickel",
    "arsenic",
)


def extract_weight_values(text: str | None) -> tuple[str | None, str | None]:
    if not text:
        return None, None

    try:
        low = text.lower().replace("×", "x")
        kg_matches = _collect_numeric_matches(low, r"(\d+(?:\.\d+)?)\s*kg\b")
        lb_matches = _collect_numeric_matches(low, r"(\d+(?:\.\d+)?)\s*lb\b")
    except Exception:
        return None, None

    weight_kg = f"{min(kg_matches):.2f}" if kg_matches else None
    weight_lb = f"{min(lb_matches):.2f}" if lb_matches else None
    return weight_kg, weight_lb


def extract_dimensions_inches(text: str | None) -> str | None:
    if not text:
        return None

    try:
        low = text.lower().replace("×", "x")
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch|inches|\")\b",
            low,
        )
    except Exception:
        return None

    if not match:
        return None

    return f"{match.group(1)}x{match.group(2)}x{match.group(3)}"


def extract_hazardous_materials(text: str | None) -> list[str] | None:
    if not text:
        return None

    try:
        low = text.lower()
        if "rohs" in low:
            # Generic RoHS mentions are often policy text, not product-specific hazards.
            return None

        found: list[str] = []
        for term in _HAZARDOUS_TERMS:
            if re.search(rf"\b{re.escape(term)}\b", low):
                found.append(term.title())
    except Exception:
        return None

    # Keep stable order, unique values.
    unique: list[str] = []
    for item in found:
        if item not in unique:
            unique.append(item)

    return unique or None


def collect_text(value: Any) -> str:
    chunks: list[str] = []

    def _walk(item: Any) -> None:
        if isinstance(item, str):
            chunks.append(item)
        elif isinstance(item, dict):
            for v in item.values():
                _walk(v)
        elif isinstance(item, list):
            for v in item:
                _walk(v)

    _walk(value)
    return "\n".join(chunks)


def extract_structured_fields(text: str | None) -> tuple[dict[str, Any], list[str]]:
    extracted: dict[str, Any] = {}
    errors: list[str] = []

    try:
        weight_kg, weight_lb = extract_weight_values(text)
        if weight_kg:
            extracted["weight_kg"] = weight_kg
        if weight_lb:
            extracted["weight_lb"] = weight_lb
    except Exception as exc:
        errors.append(f"weight_extraction_failed: {exc}")

    try:
        dimensions_inches = extract_dimensions_inches(text)
        if dimensions_inches:
            extracted["dimensions_inches"] = dimensions_inches
    except Exception as exc:
        errors.append(f"dimensions_extraction_failed: {exc}")

    try:
        hazardous_materials = extract_hazardous_materials(text)
        if hazardous_materials:
            extracted["hazardous_materials"] = hazardous_materials
    except Exception as exc:
        errors.append(f"hazardous_materials_extraction_failed: {exc}")

    return extracted, errors


def _collect_numeric_matches(text: str, pattern: str) -> list[float]:
    matches: list[float] = []
    for match in re.findall(pattern, text):
        try:
            matches.append(float(match))
        except (TypeError, ValueError):
            continue
    return matches
