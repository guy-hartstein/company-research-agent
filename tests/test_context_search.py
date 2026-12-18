import json

import httpx
import pytest

from backend.services.context_search import AsyncContextSearchClient, resolve_search_client


@pytest.mark.asyncio
async def test_context_search_normalizes_results():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode())
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://stripe.com/newsroom",
                        "title": "Stripe Newsroom",
                        "description": "Latest Stripe announcements.",
                    }
                ]
            },
        )

    client = AsyncContextSearchClient(api_key="ctxt-test", transport=httpx.MockTransport(handler))
    out = await client.search("Stripe news", topic="news", include_domains=["stripe.com"], max_results=3)

    assert captured["url"] == "https://api.context.dev/v1/search"
    assert captured["auth"] == "Bearer ctxt-test"
    assert captured["body"] == {
        "query": "Stripe news",
        "index": {"id": "news", "includeDomains": ["stripe.com"]},
        "limit": 3,
    }
    assert len(out["results"]) == 1
    assert out["results"][0]["url"] == "https://stripe.com/newsroom"
    assert out["results"][0]["content"] == "Latest Stripe announcements."


@pytest.mark.asyncio
async def test_context_extract_returns_markdown():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.context.dev/v1/web/scrape"
        return httpx.Response(200, json={"markdown": {"data": "# Stripe\n\nCompany profile"}})

    client = AsyncContextSearchClient(api_key="ctxt-test", transport=httpx.MockTransport(handler))
    out = await client.extract("https://stripe.com")
    assert out == {"results": [{"url": "https://stripe.com", "raw_content": "# Stripe\n\nCompany profile"}]}


def test_resolve_search_client_selection(monkeypatch):
    monkeypatch.delenv("SEARCH_PROVIDER", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.setenv("CONTEXT_DEV_API_KEY", "ctxt-only")
    client = resolve_search_client()
    assert isinstance(client, AsyncContextSearchClient)

    monkeypatch.delenv("CONTEXT_DEV_API_KEY", raising=False)
    with pytest.raises(ValueError, match="CONTEXT_DEV_API_KEY"):
        resolve_search_client()
