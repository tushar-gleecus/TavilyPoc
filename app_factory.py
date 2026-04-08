from __future__ import annotations

import logging

from dotenv import load_dotenv
from fastapi import FastAPI

from api import create_identify_router
from repository.repository_factory import build_product_repository
from schemas import PRODUCT_MASTER_EXAMPLE
from services.identification_service import IdentificationService


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)


def build_identification_service() -> IdentificationService:
    return IdentificationService(repository=build_product_repository())


def create_app(service: IdentificationService | None = None) -> FastAPI:
    # Load local environment variables (for example, ENV_TAVILY_API_KEY).
    load_dotenv(".env.local", override=False)

    identification_service = service or build_identification_service()

    app = FastAPI(
        title="Product Identification Engine",
        version="1.0.0",
        description=(
            "Tavily-only product enrichment POC. Example product-master payload included in the docs for reference."
        ),
    )

    app.include_router(create_identify_router(identification_service))

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/example/product-master", tags=["Examples"])
    async def product_master_example() -> dict:
        return PRODUCT_MASTER_EXAMPLE

    return app
