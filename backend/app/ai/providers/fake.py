"""Deterministic offline provider for demos, evaluation and end-to-end tests. It never calls the network.

Embeddings are hashed bags of words. Chat answers are extractive: they quote the evidence they were given
and cite it, so the whole pipeline (labels, validation, artifacts) can be exercised without an API key.
"""

import hashlib
import json
import math
import re

from app.core.config import get_settings

EVIDENCE = re.compile(r'<evidence label="([A-Z]\d+)"[^>]*>\n(.*?)\n</evidence>', re.S)
WORD = re.compile(r"[a-z0-9]+")
EMAIL = re.compile(r"([A-Z][a-z]+ [A-Z][a-z]+)\W[^\n@]{0,60}?([\w.+-]+@[\w-]+\.[\w.]+)")
DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})\b")
ACTION = re.compile(r"(?im)^\s*(?:action|todo|- \[ \])\s*:?\s*(.+)$")


def bag_of_words_vector(text: str) -> list[float]:
    dims = get_settings().embedding_dimensions
    v = [0.0] * dims
    for word in WORD.findall(text.lower()):
        v[int(hashlib.md5(word.encode()).hexdigest(), 16) % dims] += 1.0
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


def _first_sentence(text: str, words: int = 25) -> str:
    return " ".join(text.split()[:words]).rstrip(".,;:") + "."


class FakeProvider:
    available = True

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [bag_of_words_vector(t) for t in texts]

    def chat(self, messages, tools=None, tool_choice=None, response_format=None) -> dict:
        prompt = messages[-1]["content"] if messages else ""
        evidence = EVIDENCE.findall(prompt)
        if response_format:
            name = response_format["json_schema"]["name"]
            content = json.dumps(self._structured(name, evidence, prompt))
        elif evidence:
            label, text = evidence[0]
            content = f"According to the documents, {_first_sentence(text)} [{label}]"
        else:
            content = "I could not find this in the documents."
        return {"content": content, "tool_calls": [], "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": len(content) // 4},
                "model": "fake/extractive"}

    def _structured(self, name: str, evidence: list[tuple[str, str]], prompt: str) -> dict:
        if name == "summary_batch":
            return {"points": [{"text": _first_sentence(t, 18), "citations": [label]} for label, t in evidence[:3]]}
        if name == "summary_final":
            points = re.findall(r"^- (.+?) \[([A-Z]\d+)\]$", prompt, re.M)
            return {"overview": " ".join(f"{t} [{label}]" for t, label in points[:3]),
                    "keyPoints": [{"text": t, "citations": [label]} for t, label in points[:6]]}
        if name == "comparison":
            left = [(label, t) for label, t in evidence if label.startswith("L")]
            right = [(label, t) for label, t in evidence if label.startswith("R")]
            topics = []
            for (ll, lt), (rl, rt) in zip(left[:4], right[:4], strict=False):
                same = set(WORD.findall(lt.lower())) == set(WORD.findall(rt.lower()))
                topics.append({"topic": " ".join(lt.split()[:5]), "relation": "agree" if same else "differ",
                               "left": {"text": _first_sentence(lt, 15), "citations": [ll]},
                               "right": {"text": _first_sentence(rt, 15), "citations": [rl]}})
            return {"overview": f"Compared {len(left)} and {len(right)} passages.", "topics": topics}
        items: list[dict] = []
        for label, text in evidence:
            if name == "extract_contacts":
                items += [{"name": n, "role": None, "email": e, "phone": None, "evidence": [label]} for n, e in EMAIL.findall(text)]
            elif name == "extract_key_dates":
                items += [{"date": d, "description": _first_sentence(text, 10), "evidence": [label]} for d in DATE.findall(text)]
            elif name == "extract_action_items":
                items += [{"action": a.strip(), "owner": None, "due": None, "evidence": [label]} for a in ACTION.findall(text)]
        return {"items": items}
