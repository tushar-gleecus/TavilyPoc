from __future__ import annotations

from typing import Any

REQUIRED_FIELDS: tuple[str, ...] = (
    "upc",
    "product_name",
    "brand",
    "model_number",
    "category",
    "description",
    "weight_kg",
    "weight_lb",
    "dimensions_inches",
    "hazardous_materials",
)


def is_valid_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str) and not value.strip():
        return False
    return True


def contains_number(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    return any(character.isdigit() for character in value)


def find_missing_fields(data: dict[str, Any], fields: tuple[str, ...] = REQUIRED_FIELDS) -> list[str]:
    return [field for field in fields if not is_valid_value(data.get(field))]
