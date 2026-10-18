"""OpenRouter client: hosted embeddings and chat completions. The key never leaves the backend."""

import httpx

from app.ai.providers.base import ProviderUnavailable
from app.core.config import get_settings

# Ask OpenRouter to route only to providers that do not store or train on our data.
PRIVACY = {"data_collection": "deny"}


class OpenRouterProvider:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def available(self) -> bool:
        return bool(self.settings.openrouter_api_key)

    def _post(self, path: str, body: dict) -> dict:
        if not self.available:
            raise ProviderUnavailable("OPENROUTER_API_KEY is not configured")
        s = self.settings
        try:
            res = httpx.post(
                f"{s.openrouter_base_url}{path}",
                json=body,
                headers={"Authorization": f"Bearer {s.openrouter_api_key}", "X-Title": "DocuMind"},
                timeout=s.ai_timeout,
            )
        except httpx.HTTPError as err:
            raise ProviderUnavailable(f"OpenRouter request failed: {type(err).__name__}") from err
        if res.status_code >= 400:
            raise ProviderUnavailable(f"OpenRouter returned HTTP {res.status_code}")
        try:
            return res.json()
        except ValueError as err:
            raise ProviderUnavailable("OpenRouter returned invalid JSON") from err

    def embed(self, texts: list[str]) -> list[list[float]]:
        s = self.settings
        data = self._post("/embeddings", {
            "model": s.embedding_model,
            "input": texts,
            "dimensions": s.embedding_dimensions,
            "provider": PRIVACY,
        })
        items = sorted(data.get("data") or [], key=lambda d: d.get("index", 0))
        vectors = [item.get("embedding") for item in items]
        # Validate order, count and dimension before anything is stored.
        if [item.get("index") for item in items] != list(range(len(texts))):
            raise ProviderUnavailable("Embedding response order or count is wrong")
        if any(not isinstance(v, list) or len(v) != s.embedding_dimensions for v in vectors):
            raise ProviderUnavailable("Embedding dimension mismatch")
        return vectors

    def chat(self, messages: list[dict], tools: list[dict] | None = None, tool_choice: str | None = None,
             response_format: dict | None = None) -> dict:
        s = self.settings
        body: dict = {
            "model": s.ai_agent_model,
            "messages": messages,
            "max_tokens": s.ai_max_tokens,
            "temperature": s.ai_temperature,
            "provider": PRIVACY,
            "usage": {"include": True},  # OpenRouter then reports the cost of each call
        }
        if response_format:
            body["response_format"] = response_format
        if tools:
            body["tools"] = tools
            body["tool_choice"] = tool_choice or "auto"
        data = self._post("/chat/completions", body)
        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as err:
            raise ProviderUnavailable("Chat response had no message") from err
        return {
            "content": message.get("content"),
            "tool_calls": message.get("tool_calls") or [],
            "usage": data.get("usage") or {},
            "model": data.get("model") or s.ai_agent_model,
        }
