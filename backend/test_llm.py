import pytest
from langchain_openai import ChatOpenAI

from backend.llm import (
    ATLASCLOUD_BASE_URL,
    DEFAULT_ATLASCLOUD_MODEL,
    OPENROUTER_BASE_URL,
    LLMConfig,
    create_llm,
)

KEYS = ("OPENROUTER_API_KEY", "OPENROUTER_MODEL", "ATLASCLOUD_API_KEY", "ATLASCLOUD_MODEL",
        "OPENAI_API_KEY", "GEMINI_API_KEY")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)


def _base_url(llm: ChatOpenAI) -> str:
    return str(llm.openai_api_base)


def test_atlascloud_used_when_only_atlas_key_set(monkeypatch):
    monkeypatch.setenv("ATLASCLOUD_API_KEY", "atlas-test")
    llm = create_llm("research", LLMConfig.resolve())
    assert _base_url(llm) == ATLASCLOUD_BASE_URL
    assert llm.model_name == DEFAULT_ATLASCLOUD_MODEL
    assert llm.openai_api_key.get_secret_value() == "atlas-test"


def test_atlascloud_model_override(monkeypatch):
    monkeypatch.setenv("ATLASCLOUD_API_KEY", "atlas-test")
    monkeypatch.setenv("ATLASCLOUD_MODEL", "zai-org/glm-5.2")
    llm = create_llm("briefing", LLMConfig.resolve(model="google/gemini-3.8-flash"))
    assert llm.model_name == "zai-org/glm-5.2"


def test_request_openrouter_key_wins_over_atlascloud(monkeypatch):
    monkeypatch.setenv("ATLASCLOUD_API_KEY", "atlas-test")
    llm = create_llm("research", LLMConfig.resolve("or-request", "anthropic/claude-sonnet-5.5"))
    assert _base_url(llm) == OPENROUTER_BASE_URL
    assert llm.model_name == "anthropic/claude-sonnet-5.5"
    assert llm.openai_api_key.get_secret_value() == "or-request"


def test_atlascloud_wins_over_direct_providers(monkeypatch):
    monkeypatch.setenv("ATLASCLOUD_API_KEY", "atlas-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    llm = create_llm("editor", LLMConfig.resolve())
    assert _base_url(llm) == ATLASCLOUD_BASE_URL


def test_openai_fallback_without_atlascloud(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    llm = create_llm("editor", LLMConfig.resolve())
    assert llm.model_name == "gpt-4o"
    assert llm.openai_api_key.get_secret_value() == "openai-test"


def test_no_provider_raises():
    with pytest.raises(ValueError):
        create_llm("research", LLMConfig.resolve())
