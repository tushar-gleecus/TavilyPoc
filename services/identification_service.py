from __future__ import annotations

import asyncio
import logging
from typing import Any

from adapters.tavily_adapter import TavilyAdapter
from repository.contracts import ProductRepositoryProtocol
from repository.json_product_repository import JsonProductRepository
from schemas import IdentifyDebug, IdentifyRequest, Product
from services.enrichment_service import EnrichmentService
from services.merge_service import MergeService
from utils.field_checker import REQUIRED_FIELDS, find_missing_fields, is_valid_value

logger = logging.getLogger(__name__)


class IdentificationService:
    def __init__(
        self,
        repository: ProductRepositoryProtocol | None = None,
        tavily_adapter: TavilyAdapter | None = None,
        merge_service: MergeService | None = None,
        enrichment_service: EnrichmentService | None = None,
    ) -> None:
        self.repository = repository or JsonProductRepository()
        self.tavily_adapter = tavily_adapter or TavilyAdapter()
        self.merge_service = merge_service or MergeService()
        self.enrichment_service = enrichment_service or EnrichmentService(self.tavily_adapter)
        self._cache: dict[str, Product] = {}
        self._cache_lock = asyncio.Lock()

    async def identify(self, request: IdentifyRequest) -> tuple[Product, list[str], float, IdentifyDebug | None]:
        upc = request.upc.strip()
        sources_used: list[str] = []
        tavily_used = False
        tavily_called = False
        tavily_parse_success = False
        tavily_status: str | None = None
        tavily_message: str | None = None
        extraction_errors: list[str] = []
        missing_before: list[str] = []
        fields_filled: list[str] = []
        tavily_raw = None
        parsed_json = None

        cached = await self._get_cached(upc)
        if cached:
            sources_used.append("cache")
            base_data: dict[str, Any] = cached.model_dump()
        else:
            local = await self.repository.get_by_upc(upc)
            if local:
                sources_used.append("local_db")
                base_data = dict(local)
            else:
                sources_used.append("input")
                base_data = {
                    "upc": upc,
                    "product_name": None,
                    "brand": None,
                    "model": None,
                    "model_number": None,
                    "category": None,
                    "description": None,
                    "weight": None,
                    "material": None,
                    "weight_kg": None,
                    "weight_lb": None,
                    "dimensions_inches": None,
                    "hazardous_materials": None,
                }

        # Always allow direct user input to fill missing fields first.
        input_data: dict[str, Any] = {
            "upc": upc,
            "product_name": request.product_name,
            "brand": request.brand,
            "model": request.model,
            "model_number": request.model_number or request.model,
            "category": request.category,
            "description": request.description,
            "weight": request.weight,
            "material": request.material,
            "weight_kg": request.weight_kg,
            "weight_lb": request.weight_lb,
            "dimensions_inches": request.dimensions_inches,
            "hazardous_materials": request.hazardous_materials,
        }

        base_data = self.merge_service.merge_fill_missing(base_data, input_data)

        missing_fields = [field for field in find_missing_fields(base_data) if field != "upc"]
        missing_before = list(missing_fields)

        if missing_fields:
            tavily_called = True
            enriched = await self.enrichment_service.enrich(base_data, missing_fields, debug=request.debug)
            if enriched:
                tavily_parse_success = enriched.parse_success
                tavily_status = enriched.status
                tavily_message = enriched.message
                extraction_errors = enriched.extraction_errors
                tavily_raw = enriched.raw_output
                parsed_json = enriched.parsed_json
                fields_filled = list(enriched.fields.keys())
                if fields_filled:
                    tavily_used = True
                    sources_used.append("tavily")
                    base_data = self.merge_service.merge_fill_missing(base_data, enriched.fields)

        product = Product.model_validate(base_data)
        await self.repository.save(product)
        await self._set_cached(product)

        confidence_score = self._calculate_confidence(product)
        debug_info = None
        if request.debug:
            missing_after = [field for field in find_missing_fields(product.model_dump()) if field != "upc"]
            debug_info = IdentifyDebug(
                missing_before=missing_before,
                tavily_called=tavily_called,
                tavily_parse_success=tavily_parse_success,
                tavily_status=tavily_status,
                tavily_message=tavily_message,
                extraction_errors=extraction_errors,
                fields_filled=fields_filled,
                missing_after=missing_after,
                tavily_raw=tavily_raw,
                parsed_json=parsed_json,
            )

        return product, sources_used, confidence_score, debug_info

    async def _get_cached(self, upc: str) -> Product | None:
        async with self._cache_lock:
            return self._cache.get(upc)

    async def _set_cached(self, product: Product) -> None:
        async with self._cache_lock:
            self._cache[product.upc] = product

    @staticmethod
    def _calculate_confidence(product: Product) -> float:
        payload = product.model_dump()
        total = len(REQUIRED_FIELDS)
        filled = sum(1 for field in REQUIRED_FIELDS if is_valid_value(payload.get(field)))
        return round(filled / total, 2)
