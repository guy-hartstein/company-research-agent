"""Optional Context.dev search and page extraction client."""

import os
from typing import Any, Dict, List, Optional

import httpx
from tavily import AsyncTavilyClient

_CONTEXT_SEARCH_URL = "https://api.context.dev/v1/search"
_CONTEXT_SCRAPE_URL = "https://api.context.dev/v1/web/scrape"


class AsyncContextSearchClient:
    """Async Context.dev client matching the search/extract shape used by researchers and Enricher."""

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None, timeout: float = 30.0) -> None:
        self.api_key = api_key
        self._transport = transport
        self._timeout = timeout

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def search(self, query: str, **kwargs: Any) -> Dict[str, Any]:
        topic = kwargs.get("topic")
        index_cfg: Dict[str, Any] = {"id": "news" if topic == "news" else "web"}
        if kwargs.get("include_domains"):
            index_cfg["includeDomains"] = list(kwargs["include_domains"])[:100]
        if kwargs.get("exclude_domains"):
            index_cfg["excludeDomains"] = list(kwargs["exclude_domains"])[:100]

        max_results = int(kwargs.get("max_results") or 5)
        payload = {
            "query": str(query)[:500],
            "index": index_cfg,
            "limit": max(1, min(max_results, 100)),
        }

        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            response = await client.post(_CONTEXT_SEARCH_URL, headers=self._headers(), json=payload)
            response.raise_for_status()
            data = response.json()

        raw_results = data.get("results", []) if isinstance(data, dict) else []
        normalized: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw_results):
            if not isinstance(item, dict):
                continue
            url = item.get("url") or ""
            if not url:
                continue
            highlights = item.get("highlights")
            content = "\n".join(highlights) if isinstance(highlights, list) and highlights else item.get("description", "")
            normalized.append(
                {
                    "url": url,
                    "title": item.get("title") or url,
                    "content": content,
                    "raw_content": content,
                    "score": max(0.1, 1.0 - idx * 0.05),
                }
            )
        return {"results": normalized}

    async def extract(self, url: str, **kwargs: Any) -> Dict[str, Any]:
        payload = {
            "url": url,
            "formats": {"markdown": True},
            "sharedParams": {"mainContentOnly": True},
        }
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            response = await client.post(_CONTEXT_SCRAPE_URL, headers=self._headers(), json=payload)
            response.raise_for_status()
            data = response.json()

        markdown = data.get("markdown") if isinstance(data, dict) else None
        raw_content = markdown.get("data", "") if isinstance(markdown, dict) else ""
        return {"results": [{"url": url, "raw_content": raw_content or ""}]}


def resolve_search_client(tavily_api_key: Optional[str] = None) -> Any:
    """Return Tavily by default, or Context.dev when SEARCH_PROVIDER=context or only CONTEXT_*_API_KEY is set."""
    provider = (os.getenv("SEARCH_PROVIDER") or "").strip().lower()
    context_key = (os.getenv("CONTEXT_DEV_API_KEY") or os.getenv("CONTEXT_API_KEY") or "").strip()
    tavily_key = (tavily_api_key or os.getenv("TAVILY_API_KEY") or "").strip()

    if provider == "context":
        if not context_key:
            raise ValueError("CONTEXT_DEV_API_KEY is required when SEARCH_PROVIDER=context")
        return AsyncContextSearchClient(api_key=context_key)

    if tavily_key:
        return AsyncTavilyClient(api_key=tavily_key)

    if context_key:
        return AsyncContextSearchClient(api_key=context_key)

    raise ValueError("Missing search API key: set TAVILY_API_KEY or CONTEXT_DEV_API_KEY")
