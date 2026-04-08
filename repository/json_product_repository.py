from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

from schemas import Product

logger = logging.getLogger(__name__)


class JsonProductRepository:
    def __init__(self, file_path: str = "data/products.json") -> None:
        self.file_path = Path(file_path)
        self._lock = asyncio.Lock()

    async def get_by_upc(self, upc: str) -> dict[str, Any] | None:
        data = await self._read_all()
        return data.get(upc)

    async def save(self, product: Product) -> None:
        async with self._lock:
            data = await self._read_all()
            data[product.upc] = product.model_dump()
            await asyncio.to_thread(self._write_all_sync, data)
            logger.info("Product persisted for UPC %s", product.upc)

    async def _read_all(self) -> dict[str, Any]:
        await self._ensure_file()

        def _read() -> dict[str, Any]:
            try:
                raw = self.file_path.read_text(encoding="utf-8")
                payload = json.loads(raw or "{}")
                return payload if isinstance(payload, dict) else {}
            except (json.JSONDecodeError, OSError):
                logger.exception("Failed reading %s, defaulting to empty store", self.file_path)
                return {}

        return await asyncio.to_thread(_read)

    async def _ensure_file(self) -> None:
        def _ensure() -> None:
            self.file_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.file_path.exists():
                self.file_path.write_text("{}", encoding="utf-8")

        await asyncio.to_thread(_ensure)

    def _write_all_sync(self, payload: dict[str, Any]) -> None:
        self.file_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
