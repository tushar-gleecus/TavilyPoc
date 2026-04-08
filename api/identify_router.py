from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse

from schemas import IdentifyRequest
from services.identification_service import IdentificationService
from utils.text_extractors import collect_text

logger = logging.getLogger(__name__)


def _format_tavily_plain_text(raw_payload: Any) -> str:
    if raw_payload is None:
        return "No Tavily response available."

    if isinstance(raw_payload, str):
        text = raw_payload
    else:
        text = collect_text(raw_payload)

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return "No Tavily response text available."

    return "\n".join(f"{index}. {line}" for index, line in enumerate(lines, start=1))


def create_identify_router(service: IdentificationService) -> APIRouter:
    router = APIRouter()

    @router.post("/identify")
    async def identify_product(payload: IdentifyRequest) -> PlainTextResponse:
        try:
            request_payload = payload if payload.debug else payload.model_copy(update={"debug": True})

            _, _, _, debug_info = await service.identify(request_payload)

            if debug_info and not debug_info.tavily_called:
                return PlainTextResponse("Tavily was not called because all required fields were already present.")

            raw_payload = debug_info.tavily_raw if debug_info else None
            return PlainTextResponse(_format_tavily_plain_text(raw_payload))

        except ValueError as exc:
            logger.warning("Validation error: %s", exc)
            return PlainTextResponse(str(exc), status_code=400)
        except Exception:
            logger.exception("Unhandled identify error")
            return PlainTextResponse("Internal server error", status_code=500)

    return router
