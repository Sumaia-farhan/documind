from typing import Any, Protocol


class ProviderUnavailable(Exception):
    """The AI provider is not configured, unreachable or returned something invalid."""


class AIProvider(Protocol):
    @property
    def available(self) -> bool: ...

    def embed(self, texts: list[str]) -> list[list[float]]: ...

    def chat(self, messages: list[dict], tools: list[dict] | None = None, tool_choice: str | None = None,
             response_format: dict | None = None) -> dict:
        """Returns {"content": str | None, "tool_calls": [...], "usage": {...}, "model": str}."""
        ...


_override: Any = None


def get_provider() -> AIProvider:
    if _override is not None:
        return _override
    from app.core.config import get_settings

    if get_settings().ai_provider == "fake":
        from app.ai.providers.fake import FakeProvider

        return FakeProvider()
    from app.ai.providers.openrouter import OpenRouterProvider

    return OpenRouterProvider()


def set_provider_override(provider: Any) -> None:
    """Tests (and demos) can swap in a deterministic provider."""
    global _override
    _override = provider
