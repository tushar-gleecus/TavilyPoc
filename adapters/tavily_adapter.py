from __future__ import annotations

import asyncio
import logging
import os
from typing import Any

import requests
from tavily import TavilyClient
from tavily.errors import ForbiddenError, UsageLimitExceededError
from dotenv import load_dotenv

logger = logging.getLogger(__name__)


class TavilyAdapter:
    def __init__(self, api_key: str | None = None) -> None:
        # Ensure local env files are considered even if adapter is instantiated directly.
        load_dotenv(".env.local", override=False)

        self.api_key = api_key or os.getenv("ENV_TAVILY_API_KEY") or os.getenv("TAVILY_API_KEY")
        self._client = TavilyClient(api_key=self.api_key) if self.api_key else None

    async def research(
        self,
        prompt: str,
        *,
        timeout_seconds: float = 20.0,
        poll_interval_seconds: float = 2.0,
        max_attempts: int = 10,
    ) -> dict[str, Any] | None:
        if not self._client:
            logger.warning("Tavily API key missing. Set ENV_TAVILY_API_KEY to enable enrichment.")
            return {
                "_tavily_status": "api_key_missing",
                "_tavily_message": "Tavily API key missing. Set ENV_TAVILY_API_KEY or TAVILY_API_KEY.",
            }

        response = await self._research_with_fallback(prompt, timeout_seconds)
        if isinstance(response, str):
            response = {"response": response}

        if not isinstance(response, dict):
            return None

        request_id = response.get("request_id")
        if not request_id:
            return response

        logger.info("Tavily request submitted: %s", request_id)
        poll_method = self._get_poll_method()
        if not poll_method:
            logger.warning(
                "Installed Tavily SDK has no polling method for request_id; returning initial response only."
            )
            fallback_response = await self._try_direct_methods(prompt)
            return fallback_response or response

        start = asyncio.get_running_loop().time()

        for _ in range(max_attempts):
            if asyncio.get_running_loop().time() - start >= timeout_seconds:
                break

            result = await asyncio.to_thread(poll_method, request_id)
            if self._is_terminal_result(result):
                logger.info("Tavily request completed: %s", request_id)
                return result if isinstance(result, dict) else None
            await asyncio.sleep(poll_interval_seconds)

        raise TimeoutError(f"Timed out waiting for Tavily request {request_id}")

    async def _research_with_fallback(self, prompt: str, timeout_seconds: float) -> dict[str, Any] | str | None:
        try:
            return await asyncio.to_thread(
                self._client.research,
                input=prompt,
                model="auto",
                timeout=timeout_seconds,
            )
        except (ForbiddenError, UsageLimitExceededError) as exc:
            logger.warning("Tavily request rejected: %s", exc)
            return {
                "_tavily_status": "quota_exhausted",
                "_tavily_message": str(exc),
            }
        except requests.HTTPError as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code != 422:
                raise

            logger.warning("Tavily research rejected with 422; falling back to qna_search/search.")
        except Exception:
            logger.exception("Tavily research failed before fallback")
            raise

        for method_name in ("qna_search", "search"):
            method = getattr(self._client, method_name, None)
            if not callable(method):
                continue

            try:
                if method_name == "qna_search":
                    result = await asyncio.to_thread(method, query=prompt)
                else:
                    result = await asyncio.to_thread(method, query=prompt)
            except (ForbiddenError, UsageLimitExceededError) as exc:
                logger.warning("Tavily fallback method rejected: %s", exc)
                return {
                    "_tavily_status": "quota_exhausted",
                    "_tavily_message": str(exc),
                }
            except TypeError:
                try:
                    result = await asyncio.to_thread(method, prompt)
                except (ForbiddenError, UsageLimitExceededError) as exc:
                    logger.warning("Tavily fallback method rejected: %s", exc)
                    return {
                        "_tavily_status": "quota_exhausted",
                        "_tavily_message": str(exc),
                    }
                except Exception:
                    logger.debug("Tavily fallback method %s failed", method_name, exc_info=True)
                    continue
            except Exception:
                logger.debug("Tavily fallback method %s failed", method_name, exc_info=True)
                continue

            if isinstance(result, (dict, str)):
                logger.info("Tavily fallback method used: %s", method_name)
                return result

        return None

    def _get_poll_method(self):
        if not self._client:
            return None

        # Tavily SDK method names may vary by version.
        candidate_names = (
            "get_research",
            "get_research_result",
            "get_research_results",
            "research_result",
            "research_results",
        )
        for name in candidate_names:
            method = getattr(self._client, name, None)
            if callable(method):
                return method

        return None

    async def _try_direct_methods(self, prompt: str) -> dict[str, Any] | None:
        if not self._client:
            return None

        # Some SDK builds expose direct methods instead of an async request+poll API.
        for method_name in ("search", "qna", "answer"):
            method = getattr(self._client, method_name, None)
            if not callable(method):
                continue

            try:
                result = await asyncio.to_thread(method, prompt)
            except TypeError:
                try:
                    result = await asyncio.to_thread(method, query=prompt)
                except Exception:
                    logger.debug("Direct Tavily method %s failed", method_name, exc_info=True)
                    continue
            except Exception:
                logger.debug("Direct Tavily method %s failed", method_name, exc_info=True)
                continue

            if isinstance(result, dict):
                logger.info("Tavily fallback method used: %s", method_name)
                return result

            if isinstance(result, str):
                logger.info("Tavily fallback method used: %s", method_name)
                return {"response": result}

        return None

    @staticmethod
    def _is_terminal_result(result: Any) -> bool:
        if not isinstance(result, dict):
            return False

        status = str(result.get("status", "")).lower()
        if status in {"completed", "succeeded", "success", "done", "finished"}:
            return True

        return any(key in result for key in ("result", "results", "answer", "response", "content"))
