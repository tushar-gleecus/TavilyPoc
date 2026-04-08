from __future__ import annotations

from typing import Any, Optional

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator


class AppBaseModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=("model_validate", "model_dump"))


class Product(AppBaseModel):
    upc: str = Field(..., min_length=1)
    product_name: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    model_number: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    weight: Optional[str] = None
    material: Optional[str] = None
    weight_kg: Optional[str] = None
    weight_lb: Optional[str] = None
    dimensions_inches: Optional[str] = None
    hazardous_materials: list[str] | None = None


class ProductEnrichment(AppBaseModel):
    product_name: Optional[str] = None
    brand: Optional[str] = None
    model: Optional[str] = None
    model_number: Optional[str] = None
    category: Optional[str] = None
    description: Optional[str] = None
    weight: Optional[str] = None
    material: Optional[str] = None
    weight_kg: Optional[str] = None
    weight_lb: Optional[str] = None
    dimensions_inches: Optional[str] = None
    hazardous_materials: list[str] | None = None


PRODUCT_MASTER_EXAMPLE = {
    "id": 72,
    "uuid": "d1514838-3e8d-4f4d-8c06-d8a162a407ba",
    "status": "DRAFT",
    "type": "SMALL_WHITE_GOODS",
    "name": "Test",
    "category": "Appliances",
    "sub_category": "Microwaves",
    "brand": "Test Brand",
    "manufacturer": {},
    "upc": "012345678901",
    "variant": None,
    "model_number": "2424234324",
    "serial_number": None,
    "model_year": 2026,
    "weight_lb": None,
    "weight_kg": None,
    "dimensions_inches": None,
    "repairability_score": None,
    "disassembly_complexity": None,
    "average_life_span_years": None,
    "energy_efficiency_rating": None,
    "authorized_needed": False,
    "special_handling_required": False,
    "contains_user_data": False,
    "mandatory_data_wipe_needed": False,
    "required_certifications": {},
    "market_value": {},
    "market_value_avgs": {},
    "hazardous_materials": {},
    "additional_data": {"created_by": "0535cf17-ab42-4f0c-9c84-481b7dde1694"},
    "created_at": "2026-03-26T11:42:00.282+05:30",
    "updated_at": "2026-03-26T11:42:00.282+05:30",
}


class TavilyEnrichmentResult(AppBaseModel):
    fields: dict[str, Any] = Field(default_factory=dict)
    parse_success: bool = False
    raw_output: Any = None
    parsed_json: dict[str, Any] | None = None
    used_fallback_prompt: bool = False
    attempts: int = 0
    status: str | None = None
    message: str | None = None
    extraction_errors: list[str] = Field(default_factory=list)


class IdentifyRequest(AppBaseModel):
    upc: str = Field(..., min_length=1)
    product_name: Optional[str] = Field(default=None, validation_alias=AliasChoices("product_name", "name"))
    brand: Optional[str] = None
    model: Optional[str] = Field(default=None, validation_alias=AliasChoices("model", "model_number"))
    model_number: Optional[str] = None
    category: Optional[str] = Field(default=None, validation_alias=AliasChoices("category", "sub_category"))
    description: Optional[str] = None
    weight: Optional[str] = None
    material: Optional[str] = None
    weight_kg: Optional[str] = None
    weight_lb: Optional[str] = None
    dimensions_inches: Optional[str] = None
    hazardous_materials: list[str] | None = None
    debug: bool = False

    @model_validator(mode="before")
    @classmethod
    def normalize_product_master_payload(cls, value: Any) -> Any:
        if not isinstance(value, dict):
            return value

        payload = dict(value)

        if "product_name" not in payload and "name" in payload:
            payload["product_name"] = payload.get("name")

        if "model" not in payload and "model_number" in payload:
            payload["model"] = payload.get("model_number")

        if "model_number" not in payload and "model" in payload:
            payload["model_number"] = payload.get("model")

        if "category" not in payload and "sub_category" in payload:
            payload["category"] = payload.get("sub_category")

        additional_data = payload.get("additional_data")
        if "description" not in payload and isinstance(additional_data, dict):
            payload["description"] = additional_data.get("notes")

        return payload

    model_config = {
        "protected_namespaces": ("model_validate", "model_dump"),
        "json_schema_extra": {
            "examples": [
                {
                    "upc": "012345678901",
                    "product_name": "Microwave Oven",
                    "brand": "Test Brand",
                    "model": "2424234324",
                    "debug": True,
                }
            ]
        }
    }


class IdentifyDebug(AppBaseModel):
    missing_before: list[str]
    tavily_called: bool
    tavily_parse_success: bool
    tavily_status: str | None = None
    tavily_message: str | None = None
    extraction_errors: list[str] = Field(default_factory=list)
    fields_filled: list[str]
    missing_after: list[str]
    tavily_raw: Any = None
    parsed_json: dict[str, Any] | None = None


class IdentifyResponse(AppBaseModel):
    product: Product
    sources_used: list[str]
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    debug: IdentifyDebug | None = None

    model_config = {
        "protected_namespaces": ("model_validate", "model_dump"),
        "json_schema_extra": {
            "examples": [
                {
                    "product": {
                        "upc": "012345678901",
                        "product_name": "Microwave Oven",
                        "brand": "Test Brand",
                        "model": "2424234324",
                        "category": "Appliances",
                        "description": "Countertop microwave",
                        "weight": "12 kg",
                        "material": "Stainless steel",
                    },
                    "sources_used": ["input", "tavily"],
                    "confidence_score": 0.7,
                    "debug": {
                        "missing_before": ["category", "description", "weight", "material"],
                        "tavily_called": True,
                        "tavily_parse_success": True,
                        "fields_filled": ["category", "description", "weight", "material"],
                        "missing_after": [],
                        "tavily_raw": None,
                        "parsed_json": {
                            "category": "Appliances",
                            "description": "Countertop microwave",
                            "weight": "12 kg",
                            "material": "Stainless steel",
                        },
                    },
                }
            ]
        }
    }
