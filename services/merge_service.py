from __future__ import annotations

from typing import Any

from utils.field_checker import is_valid_value


class MergeService:
    @staticmethod
    def merge_fill_missing(base: dict[str, Any], incoming: dict[str, Any] | None) -> dict[str, Any]:
        if not incoming:
            return base

        merged = dict(base)
        for field, new_value in incoming.items():
            current_value = merged.get(field)
            if not is_valid_value(current_value) and is_valid_value(new_value):
                merged[field] = new_value
        return merged
