"""Split parsed blocks into overlapping, bounded chunks that never cross a PDF page."""

import hashlib
import math
from dataclasses import dataclass

from app.integrations.parsers import Block

TARGET_TOKENS = 500
OVERLAP_TOKENS = 80
MAX_TOKENS = 800
MAX_WORD_CHARS = 200


def estimate_tokens(text: str) -> int:
    # Conservative (over-)estimate: ~3 characters per token, so real counts stay under the limits.
    return math.ceil(len(text) / 3)


@dataclass
class Chunk:
    ordinal: int
    text: str
    locator: dict
    heading: str | None
    token_count: int
    text_hash: str


def _groups(blocks: list[Block]) -> list[list[Block]]:
    # PDF pages are hard boundaries; paragraphs and lines may share a chunk.
    if blocks and blocks[0].kind == "page":
        return [[b] for b in blocks]
    return [blocks]


def chunk_blocks(blocks: list[Block], target: int = TARGET_TOKENS, overlap: int = OVERLAP_TOKENS) -> list[Chunk]:
    assert 0 <= overlap < target <= MAX_TOKENS
    chunks: list[Chunk] = []
    for group in _groups(blocks):
        # Words tagged with their block, so every chunk knows its exact source range.
        words = [(w[:MAX_WORD_CHARS], b) for b in group for w in b.text.split()]
        start = 0
        while start < len(words):
            end, size = start, 0
            while end < len(words) and size < target:
                size += estimate_tokens(words[end][0] + " ")
                end += 1
            window = words[start:end]
            parts: list[str] = []
            for i, (word, block) in enumerate(window):
                if i and block is not window[i - 1][1]:
                    parts.append("\n")
                elif i:
                    parts.append(" ")
                parts.append(word)
            text = "".join(parts)
            first, last = window[0][1], window[-1][1]
            chunks.append(Chunk(
                ordinal=len(chunks),
                text=text,
                locator={"kind": first.kind, "start": first.number, "end": last.number},
                heading=last.heading,
                token_count=estimate_tokens(text),
                text_hash=hashlib.sha256(text.encode()).hexdigest(),
            ))
            if end >= len(words):
                break
            # Step back so the next chunk repeats about `overlap` tokens of context.
            back, carried = end, 0
            while back > start + 1 and carried + estimate_tokens(words[back - 1][0] + " ") <= overlap:
                back -= 1
                carried += estimate_tokens(words[back][0] + " ")
            start = back
    return chunks
