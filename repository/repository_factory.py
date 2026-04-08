from __future__ import annotations

import os

from repository.json_product_repository import JsonProductRepository


def build_product_repository() -> JsonProductRepository:
    backend = os.getenv("PRODUCT_STORAGE_BACKEND", "json").strip().lower()

    if backend == "json":
        return JsonProductRepository()

    raise NotImplementedError(
        f"Storage backend '{backend}' is not implemented yet. "
        "Use PRODUCT_STORAGE_BACKEND=json for this POC."
    )
