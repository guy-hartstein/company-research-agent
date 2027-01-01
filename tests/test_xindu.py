import json
from unittest.mock import Mock

import httpx
import pytest
from fastapi import HTTPException
from langchain_core.messages import AIMessageChunk
from langchain_core.runnables import RunnableLambda

import application
from backend.llm import LLMConfig, create_llm
from backend.nodes.researchers.base import BaseResearcher


@pytest.mark.asyncio
async def test_xindu_catalog_is_explicit_and_never_uses_the_public_cache(monkeypatch):
    public = {"fetched_at": 1.0, "models": [{"id": "public/model"}]}
    monkeypatch.setattr(application, "_models_cache", public)
    monkeypatch.setenv("OPENROUTER_API_KEY", "unrelated")
    monkeypatch.setenv("OPENAI_API_KEY", "another-provider")
    calls = []

    async def serve(self, request):
        calls.append(request)
        assert str(request.url) == "https://xindu.xyz/v1/models"
        if request.headers["authorization"] == "Bearer first":
            return httpx.Response(200, json={"data": [{"id": "gemini-4-argon"}]})
        return httpx.Response(200, json={"error": "not allowed", "data": []})

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", serve)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=application.app), base_url="http://test"
    ) as browser:
        url = "/models?provider=xindu"
        preflight = await browser.options(
            url,
            headers={
                "Origin": "http://localhost:5174",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            },
        )
        assert preflight.status_code == 200
        assert (
            "authorization" in preflight.headers["access-control-allow-headers"].lower()
        )
        assert (await browser.get(url)).status_code == 400
        assert (
            await browser.get(url, headers={"Authorization": "Basic other"})
        ).status_code == 400
        assert not calls
        response = await browser.get(url, headers={"Authorization": "Bearer first"})
        assert response.headers["cache-control"] == "no-store"
        assert [m["id"] for m in response.json()["models"]] == ["gemini-4-argon"]
        assert response.json()["models"][0]["prompt_price"] is None
        assert (
            await browser.get(url, headers={"Authorization": "Bearer second"})
        ).status_code == 502
    assert [r.headers["authorization"] for r in calls] == [
        "Bearer first",
        "Bearer second",
    ]
    assert public == {"fetched_at": 1.0, "models": [{"id": "public/model"}]}


@pytest.mark.asyncio
async def test_missing_xindu_key_never_falls_back_or_starts_a_job(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "server-key")
    monkeypatch.setenv("OPENAI_API_KEY", "direct-key")
    assert LLMConfig.resolve().openrouter_api_key == "server-key"
    assert LLMConfig.resolve("request-key").openrouter_api_key == "request-key"
    with pytest.raises(ValueError, match="Xindu"):
        LLMConfig.resolve(provider="xindu", xindu_api_key=" ")
    with pytest.raises(HTTPException) as exc:
        await application.research(
            application.ResearchRequest(company="Example", provider="xindu")
        )
    assert exc.value.status_code == 400


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("model", "path"),
    [
        ("gpt-6.3-astra", "/v1/responses"),
        ("claude-opus-5-6", "/v1/chat/completions"),
        ("gemini-4-argon", "/v1/chat/completions"),
    ],
)
async def test_model_routes_and_authorization(monkeypatch, model, path):
    monkeypatch.setenv("OPENAI_API_KEY", "unrelated")
    monkeypatch.setenv("OPENROUTER_API_KEY", "other")
    config = LLMConfig.resolve(provider="xindu", xindu_api_key="fixture", model=model)
    calls = []

    async def serve(self, request):
        calls.append(request)
        assert str(request.url) == "https://xindu.xyz" + path
        assert request.headers["authorization"] == "Bearer fixture"
        assert json.loads(request.content)["model"] == model
        if path.endswith("responses"):
            return httpx.Response(
                200,
                json={
                    "id": "resp_fixture",
                    "object": "response",
                    "created_at": 1,
                    "model": model,
                    "status": "completed",
                    "tools": [],
                    "parallel_tool_calls": False,
                    "output": [
                        {
                            "type": "message",
                            "id": "msg_1",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {"type": "output_text", "text": "OK", "annotations": []}
                            ],
                        }
                    ],
                },
            )
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl_fixture",
                "object": "chat.completion",
                "model": model,
                "created": 1,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "OK"},
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", serve)
    assert (await create_llm("briefing", config).ainvoke("hello")).text == "OK"
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_job_persists_no_request_keys(monkeypatch):
    db = Mock()
    graph = Mock()

    async def run(thread):
        yield {"report": "ready"}

    graph.return_value.run = run
    monkeypatch.setattr(application, "mongodb", db)
    monkeypatch.setattr(application, "Graph", graph)
    request = application.ResearchRequest(
        company="Example",
        provider="xindu",
        model="gemini-4-argon",
        openrouter_api_key="other",
        xindu_api_key="fixture",
        tavily_api_key="research-key",
    )
    await application.process_research("test-job", request)
    saved = db.create_job.call_args.args[1]
    assert not {"openrouter_api_key", "xindu_api_key", "tavily_api_key"}.intersection(
        saved
    )
    assert graph.call_args.kwargs["xindu_api_key"] == "fixture"
    assert graph.call_args.kwargs["openrouter_api_key"] is None


@pytest.mark.asyncio
async def test_research_queries_accept_text_blocks_as_well_as_strings():
    async def chunks(_prompt):
        yield AIMessageChunk(content=[{"type": "text", "text": "one query"}])
        yield AIMessageChunk(content="\nanother query")

    researcher = object.__new__(BaseResearcher)
    researcher.analyst_type = "news"
    researcher.llm = RunnableLambda(chunks)
    events = [
        event
        async for event in researcher.generate_queries({"company": "Example"}, "test")
    ]
    assert events[-1]["queries"] == ["one query", "another query"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("gateway", "endpoint"),
    [
        ("openrouter", "https://openrouter.ai/api/v1/chat/completions"),
        ("direct", "https://api.openai.com/v1/chat/completions"),
    ],
)
async def test_existing_routes_remain_independent(monkeypatch, gateway, endpoint):
    monkeypatch.setenv("OPENAI_API_KEY", "direct-fixture")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("XINDU_API_KEY", "unselected")
    if gateway == "openrouter":
        monkeypatch.setenv("OPENROUTER_API_KEY", "router-fixture")
    calls = []

    async def serve(self, request):
        calls.append(request)
        assert str(request.url) == endpoint
        expected = "router-fixture" if gateway == "openrouter" else "direct-fixture"
        assert request.headers["authorization"] == f"Bearer {expected}"
        model = json.loads(request.content)["model"]
        assert model == ("lab/original" if gateway == "openrouter" else "gpt-4o")
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl_fixture",
                "object": "chat.completion",
                "model": model,
                "created": 1,
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "OK"},
                    }
                ],
            },
        )

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", serve)
    config = LLMConfig.resolve(model="lab/original", xindu_api_key="unselected")
    assert (await create_llm("editor", config).ainvoke("hello")).text == "OK"
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_job_error_does_not_persist_echoed_request_keys(monkeypatch, caplog):
    db = Mock()
    monkeypatch.setattr(application, "mongodb", db)
    monkeypatch.setattr(
        application,
        "Graph",
        Mock(side_effect=ValueError("invalid: xindu-fake, router-fake, search-fake")),
    )
    request = application.ResearchRequest(
        company="Example",
        provider="xindu",
        xindu_api_key=" xindu-fake ",
        openrouter_api_key="router-fake",
        tavily_api_key="search-fake",
    )
    await application.process_research("error-job", request)
    expected = "invalid: [redacted], [redacted], [redacted]"
    assert db.update_job.call_args.kwargs["error"] == expected
    assert application.job_status["error-job"]["error"] == expected
    assert expected in caplog.text
    assert all(
        value not in caplog.text
        for value in ("xindu-fake", "router-fake", "search-fake")
    )
