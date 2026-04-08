from __future__ import annotations

from typing import Any, Protocol

from schemas import Product


class ProductRepositoryProtocol(Protocol):
    async def get_by_upc(self, upc: str) -> dict[str, Any] | None:
        ...

    async def save(self, product: Product) -> None:
        ...
