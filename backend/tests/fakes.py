"""Deterministic stand-ins for OpenRouter so tests never call the network or spend credits."""

import json

from app.ai.providers.fake import bag_of_words_vector


class FakeProvider:
    def __init__(self, replies=None, available=True):
        self.available = available
        self.replies = list(replies or [])  # each: str answer, or list of (tool_name, args) calls
        self.chat_calls: list[list[dict]] = []
        self.embed_calls = 0

    def embed(self, texts):
        self.embed_calls += 1
        return [bag_of_words_vector(t) for t in texts]

    def chat(self, messages, tools=None, tool_choice=None, response_format=None):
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

    def chat(self, messages, tools=None, tool_choice=None, response_format=None):
        from app.ai.providers.base import ProviderUnavailable
        raise ProviderUnavailable("down")
