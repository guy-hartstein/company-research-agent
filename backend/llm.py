"""LLM provider selection.

When a key for the selected gateway (OpenRouter or TrustedRouter) is available, per
request or via its environment variable, every node uses the selected model through
that gateway. Otherwise the original direct providers are used: OpenAI for queries and
editing, Gemini for briefings (falling back to OpenAI when GEMINI_API_KEY is not set).
"""

import os
from dataclasses import dataclass
from typing import Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI

Role = Literal["research", "briefing", "editor"]
GatewayId = Literal["openrouter", "trustedrouter"]


@dataclass(frozen=True)
class Gateway:
    """An OpenAI-compatible API that serves many vendors' models with one key."""

    name: str
    base_url: str
    models_url: str
    key_env: str
    model_env: str
    default_model: str
    temperature: float | None

    @property
    def env_key(self) -> str | None:
        return os.getenv(self.key_env) or None

    @property
    def env_model(self) -> str:
        return os.getenv(self.model_env) or self.default_model


# In order of preference when a request doesn't say which one to use
GATEWAYS: dict[GatewayId, Gateway] = {
    "openrouter": Gateway(
        name="OpenRouter",
        base_url="https://openrouter.ai/api/v1",
        models_url="https://openrouter.ai/api/v1/models",
        key_env="OPENROUTER_API_KEY",
        model_env="OPENROUTER_MODEL",
        default_model="google/gemini-3.8-flash",
        temperature=0,
    ),
    "trustedrouter": Gateway(
        name="TrustedRouter",
        base_url="https://api.trustedrouter.com/v1",
        models_url="https://api.trustedrouter.com/v1/models?output_modalities=text",
        key_env="TRUSTEDROUTER_API_KEY",
        model_env="TRUSTEDROUTER_MODEL",
        default_model="google/gemini-3.8-flash",
        # Many models in its catalog don't list temperature as a supported parameter
        temperature=None,
    ),
}

# Direct-provider models used when no gateway is configured
_OPENAI_MODELS: dict[Role, str] = {
    "research": "gpt-5.1",
    "briefing": "gpt-5.1",
    "editor": "gpt-4o",
}
_GEMINI_BRIEFING_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class LLMConfig:
    gateway: GatewayId = "openrouter"
    api_key: str | None = None
    model: str | None = None

    @classmethod
    def resolve(
        cls,
        openrouter_api_key: str | None = None,
        model: str | None = None,
        trustedrouter_api_key: str | None = None,
        gateway: GatewayId | None = None,
    ) -> "LLMConfig":
        """Merge request-supplied settings with environment fallbacks.

        A key is only ever used with its own gateway: selecting one that has no key
        falls through to the direct providers, not to the other gateway.
        """
        request_keys = {
            "openrouter": (openrouter_api_key or "").strip(),
            "trustedrouter": (trustedrouter_api_key or "").strip(),
        }
        if gateway is None:
            gateway = (
                next((g for g in GATEWAYS if request_keys[g]), None)
                or next((g for g in GATEWAYS if GATEWAYS[g].env_key), "openrouter")
            )
        selected = GATEWAYS[gateway]
        return cls(
            gateway=gateway,
            api_key=request_keys[gateway] or selected.env_key,
            model=(model or "").strip() or selected.env_model,
        )

    @property
    def uses_gateway(self) -> bool:
        return bool(self.api_key)


def create_llm(role: Role, config: LLMConfig | None = None, *, streaming: bool = False) -> BaseChatModel:
    config = config or LLMConfig.resolve()

    if config.uses_gateway:
        gateway = GATEWAYS[config.gateway]
        return ChatOpenAI(
            model=config.model or gateway.default_model,
            temperature=gateway.temperature,
            streaming=streaming,
            api_key=config.api_key,
            base_url=gateway.base_url,
            default_headers={
                "HTTP-Referer": "https://github.com/guy-hartstein/company-research-agent",
                "X-Title": "Company Research Agent",
            },
        )

    gemini_key = os.getenv("GEMINI_API_KEY")
    if role == "briefing" and gemini_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=_GEMINI_BRIEFING_MODEL,
            temperature=0,
            google_api_key=gemini_key,
            max_retries=0,
        )

    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise ValueError(
            "No LLM provider configured. Add an OpenRouter or TrustedRouter API key in Settings, "
            "or set OPENROUTER_API_KEY, TRUSTEDROUTER_API_KEY or OPENAI_API_KEY in the backend .env file."
        )
    return ChatOpenAI(
        model=_OPENAI_MODELS[role],
        temperature=0,
        streaming=streaming,
        api_key=openai_key,
    )
