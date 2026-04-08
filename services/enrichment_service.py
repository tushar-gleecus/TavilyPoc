from __future__ import annotations

import json
import logging
from typing import Any

from adapters.tavily_adapter import TavilyAdapter
from schemas import ProductEnrichment, TavilyEnrichmentResult
from utils.field_checker import contains_number
from utils.json_parser import parse_json_object
from utils.prompt_builder import build_product_research_prompt
from utils.text_extractors import collect_text, extract_structured_fields

logger = logging.getLogger(__name__)


class EnrichmentService:
    def __init__(self, tavily_adapter: TavilyAdapter) -> None:
        self.tavily_adapter = tavily_adapter

    async def enrich(
        self,
        product_data: dict[str, Any],
        missing_fields: list[str],
        *,
        debug: bool = False,
    ) -> TavilyEnrichmentResult | None:
        remaining_fields = list(missing_fields)
        accumulated_fields: dict[str, str] = {}
        last_raw_output: Any = None
        last_parsed_json: dict[str, Any] | None = None
        parse_success = False
        tavily_status: str | None = None
        tavily_message: str | None = None
        extraction_errors: list[str] = []

        # Attempt 1: strict broad prompt. Attempt 2: fallback targeted prompt for unresolved fields.
        for attempt in range(1, 3):
            prompt = build_product_research_prompt(
                product_name=product_data.get("product_name"),
                brand=product_data.get("brand"),
                model_number=product_data.get("model_number") or product_data.get("model"),
                category=product_data.get("category"),
                upc=product_data.get("upc"),
                requested_fields=remaining_fields,
                fallback=attempt > 1,
            )

            try:
                raw_result = await self.tavily_adapter.research(prompt, max_attempts=10)
            except TimeoutError:
                logger.warning("Tavily polling timed out")
                break
            except Exception:
                logger.exception("Unexpected Tavily error")
                break

            if raw_result is None:
                logger.warning("Tavily returned no result for attempt %s", attempt)
                continue

            if isinstance(raw_result, dict) and raw_result.get("_tavily_status"):
                tavily_status = str(raw_result.get("_tavily_status"))
                tavily_message = str(raw_result.get("_tavily_message") or "")
                logger.warning("Tavily status on attempt %s: %s", attempt, tavily_status)
                # Quota exhaustion or auth-like issues are not recoverable within the same request.
                if tavily_status in {"quota_exhausted", "api_key_missing"}:
                    break
                continue

            last_raw_output = raw_result if debug else None

            parsed = self._extract_structured_json(raw_result)
            if not parsed:
                logger.warning("Failed to parse Tavily response (attempt %s)", attempt)
                continue

            parsed, extracted_errors = self._merge_text_extractions(parsed, raw_result)
            extraction_errors.extend(extracted_errors)

            parse_success = True
            last_parsed_json = parsed if debug else None

            try:
                validated = ProductEnrichment.model_validate(parsed).model_dump(exclude_none=True)
            except Exception:
                logger.exception("Tavily payload validation failed")
                break

            if "weight_kg" in validated and not contains_number(validated.get("weight_kg")):
                validated.pop("weight_kg", None)

            if "weight_lb" in validated and not contains_number(validated.get("weight_lb")):
                validated.pop("weight_lb", None)

            filled_fields = {
                field: validated.get(field)
                for field in remaining_fields
                if field in validated and validated.get(field) is not None
            }

            if filled_fields:
                accumulated_fields.update(filled_fields)
                remaining_fields = [field for field in remaining_fields if field not in filled_fields]

            if not remaining_fields:
                return TavilyEnrichmentResult(
                    fields=accumulated_fields,
                    parse_success=parse_success,
                    raw_output=last_raw_output,
                    parsed_json=last_parsed_json,
                    used_fallback_prompt=attempt > 1,
                    attempts=attempt,
                    status=tavily_status,
                    message=tavily_message,
                    extraction_errors=extraction_errors,
                )

        if accumulated_fields:
            return TavilyEnrichmentResult(
                fields=accumulated_fields,
                parse_success=parse_success,
                raw_output=last_raw_output,
                parsed_json=last_parsed_json,
                used_fallback_prompt=True,
                attempts=2,
                status=tavily_status,
                message=tavily_message,
                extraction_errors=extraction_errors,
            )

        if tavily_status:
            return TavilyEnrichmentResult(
                fields={},
                parse_success=False,
                raw_output=last_raw_output,
                parsed_json=last_parsed_json,
                used_fallback_prompt=True,
                attempts=2,
                status=tavily_status,
                message=tavily_message,
                extraction_errors=extraction_errors,
            )

        return None

    def _merge_text_extractions(self, parsed: dict[str, Any], raw_result: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
        merged = dict(parsed)
        text = collect_text(raw_result)
        if not text:
            return merged, []

        extracted, errors = extract_structured_fields(text)

        for field, value in extracted.items():
            if field not in merged and value is not None:
                merged[field] = value

        return merged, errors

    def _extract_structured_json(self, raw_result: dict[str, Any] | None) -> dict[str, Any] | None:
        if not raw_result:
            return None

        target_keys = {
            "product_name",
            "brand",
            "model",
            "model_number",
            "category",
            "description",
            "weight",
            "material",
            "weight_kg",
            "weight_lb",
            "dimensions_inches",
            "hazardous_materials",
        }

        if any(key in raw_result for key in target_keys):
            return {key: raw_result.get(key) for key in target_keys}

        snippets = self._collect_text_snippets(raw_result)
        snippets.append(json.dumps(raw_result))

        for snippet in snippets:
            parsed = parse_json_object(snippet)
            if parsed:
                return parsed

        return None

    def _collect_text_snippets(self, value: Any) -> list[str]:
        snippets: list[str] = []

        if isinstance(value, str):
            snippets.append(value)
            return snippets

        if isinstance(value, dict):
            for item in value.values():
                snippets.extend(self._collect_text_snippets(item))
            return snippets

        if isinstance(value, list):
            for item in value:
                snippets.extend(self._collect_text_snippets(item))

        return snippets
