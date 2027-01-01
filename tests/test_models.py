from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

import application


def catalog_response(payload):
    return httpx.Response(
        200,
        json=payload,
        request=httpx.Request("GET", "https://example.invalid/models"),
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {
            "error": {"message": "provider detail"},
            "data": [{"id": "wrong/model", "pricing": {"prompt": "0"}}],
        },
        {"error": "temporarily unavailable"},
        {"data": {"id": "not-a-list"}},
        {"data": [{"id": "broken", "pricing": "not-an-object"}]},
    ],
)
async def test_invalid_refresh_preserves_the_last_good_catalog(monkeypatch, payload):
    previous = [{"id": "previous/model"}]
    cache = {"fetched_at": 1.0, "models": previous}
    monkeypatch.setattr(application, "_models_cache", cache)
    fetch = AsyncMock(return_value=catalog_response(payload))
    monkeypatch.setattr(httpx.AsyncClient, "get", fetch)

    assert await application.list_models() == {"models": previous}
    assert cache == {"fetched_at": 1.0, "models": previous}

    cache["models"] = []
    with pytest.raises(HTTPException) as exc:
        await application.list_models()
    assert exc.value.status_code == 502
    assert "provider detail" not in exc.value.detail


@pytest.mark.asyncio
async def test_openrouter_still_filters_sorts_and_caches(monkeypatch):
    monkeypatch.setattr(application, "_models_cache", {"fetched_at": 0.0, "models": []})
    payload = {
        "error": None,
        "data": [
            {"id": "lab/older", "created": 3, "pricing": {"prompt": "0"}},
            {"id": "lab/newer", "created": 4, "pricing": {"prompt": "0.000002"}},
            {"id": "lab/batch:batch", "pricing": {"prompt": "0"}},
            {
                "id": "lab/picture",
                "architecture": {"output_modalities": ["image"]},
                "pricing": {"prompt": "0"},
            },
        ],
    }
    fetch = AsyncMock(return_value=catalog_response(payload))
    monkeypatch.setattr(httpx.AsyncClient, "get", fetch)
    result = await application.list_models()
    assert [row["id"] for row in result["models"]] == ["lab/newer", "lab/older"]
    assert result["models"][0]["prompt_price"] == 2
    assert await application.list_models() == result
    fetch.assert_awaited_once()
