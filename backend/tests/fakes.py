"""Deterministic stand-ins for OpenRouter so tests never call the network or spend credits."""

import hashlib
import json
import math
import re

from app.core.config import get_settings


def bag_of_words_vector(text: str) -> list[float]:
    dims = get_settings().embedding_dimensions
    v = [0.0] * dims
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        v[int(hashlib.md5(word.encode()).hexdigest(), 16) % dims] += 1.0
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


class FakeProvider:
    def __init__(self, replies=None, available=True):
        self.available = available
        self.replies = list(replies or [])  # each: str answer, or list of (tool_name, args) calls
        self.chat_calls: list[list[dict]] = []
        self.embed_calls = 0

    def embed(self, texts):
        self.embed_calls += 1
        return [bag_of_words_vector(t) for t in texts]

    def chat(self, messages, tools=None, tool_choice=None):
        self.chat_calls.append(list(messages))
        reply = self.replies.pop(0) if self.replies else "Fallback answer [S1]."
        if isinstance(reply, list) and tool_choice != "none":
            calls = [{"id": f"call_{i}", "type": "function",
                      "function": {"name": name, "arguments": json.dumps(args)}} for i, (name, args) in enumerate(reply)]
            return {"content": None, "tool_calls": calls, "usage": {"prompt_tokens": 10, "completion_tokens": 2}, "model": "fake"}
        text = reply if isinstance(reply, str) else "Done [S1]."
        return {"content": text, "tool_calls": [], "usage": {"prompt_tokens": 10, "completion_tokens": 5}, "model": "fake"}


class BrokenProvider(FakeProvider):
    def embed(self, texts):
        from app.ai.providers.base import ProviderUnavailable
        raise ProviderUnavailable("down")

    def chat(self, messages, tools=None, tool_choice=None):
        from app.ai.providers.base import ProviderUnavailable
        raise ProviderUnavailable("down")
