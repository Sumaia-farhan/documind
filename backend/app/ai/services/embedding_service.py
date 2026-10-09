from app.ai.providers.base import ProviderUnavailable, get_provider
from app.core.config import get_settings


def ai_ready(workspace: dict) -> bool:
    """External AI calls need both the workspace owner's consent and a configured provider."""
    return bool(workspace.get("aiEnabled")) and get_provider().available


def embed_texts(texts: list[str]) -> list[list[float]]:
    s = get_settings()
    provider = get_provider()
    vectors: list[list[float]] = []
    for i in range(0, len(texts), s.embedding_batch_size):
        batch = texts[i : i + s.embedding_batch_size]
        out = provider.embed(batch)
        if len(out) != len(batch) or any(len(v) != s.embedding_dimensions for v in out):
            raise ProviderUnavailable("Embedding response does not match the request")
        vectors.extend(out)
    return vectors
