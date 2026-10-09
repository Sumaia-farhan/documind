import math
import tempfile
from pathlib import Path

import pytest
from bson import ObjectId

from app.ai.guardrails.citations import validate_citations
from app.ai.retrieval.chunking import MAX_TOKENS, chunk_blocks, estimate_tokens
from app.ai.retrieval.fusion import reciprocal_rank_fusion, select_evidence
from app.ai.retrieval.semantic import cosine
from app.integrations.parsers import Block, ParseError, parse
from tests.helpers import pdf_with_pages, real_docx


def _write(data: bytes, suffix: str) -> Path:
    f = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    f.write(data)
    f.close()
    return Path(f.name)


def test_pdf_parser_keeps_page_numbers():
    blocks = parse(_write(pdf_with_pages("Refunds take 14 days", "", "Shipping is free"), ".pdf"), "pdf")
    assert [(b.kind, b.number) for b in blocks] == [("page", 1), ("page", 3)]
    assert "14 days" in blocks[0].text


def test_pdf_without_text_is_rejected():
    with pytest.raises(ParseError) as err:
        parse(_write(pdf_with_pages(""), ".pdf"), "pdf")
    assert err.value.code == "NO_TEXT"


def test_docx_parser_numbers_paragraphs_and_tables():
    data = real_docx("First paragraph.", "Second paragraph.", heading="Policy", table=[["Name", "Role"], ["Ana", "Owner"]])
    blocks = parse(_write(data, ".docx"), "docx")
    assert [b.number for b in blocks] == [1, 2, 3, 4]
    assert blocks[1].heading == "Policy"
    assert blocks[3].text == "Name | Role\nAna | Owner"


def test_txt_parser_uses_line_numbers_and_skips_blanks():
    blocks = parse(_write(b"alpha\n\n  beta  gamma \n", ".txt"), "txt")
    assert [(b.number, b.text) for b in blocks] == [(1, "alpha"), (3, "beta gamma")]


def test_chunking_bounds_overlap_and_page_boundaries():
    long_text = " ".join(f"word{i}" for i in range(2000))
    chunks = chunk_blocks([Block(long_text, "page", 1), Block("short page", "page", 2)])
    assert all(c.token_count <= MAX_TOKENS for c in chunks)
    assert chunks[-1].text == "short page" and chunks[-1].locator == {"kind": "page", "start": 2, "end": 2}
    first, second = chunks[0].text.split(), chunks[1].text.split()
    assert set(first[-5:]) & set(second[:40]), "consecutive chunks should overlap"
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))


def test_chunking_merges_lines_and_reports_range():
    chunks = chunk_blocks([Block("a", "line", 1), Block("b", "line", 2), Block("c", "line", 5)])
    assert len(chunks) == 1
    assert chunks[0].text == "a\nb\nc" and chunks[0].locator == {"kind": "line", "start": 1, "end": 5}
    assert estimate_tokens("abcdef") == 2


def test_cosine():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 1]) == 0.0
    assert cosine([1, 1], [1, 0]) == pytest.approx(1 / math.sqrt(2))


def test_rrf_rewards_agreement():
    a, b, c = ({"_id": ObjectId(), "x": n} for n in range(3))
    fused = reciprocal_rank_fusion([a, b], [b, c])
    assert fused[0]["_id"] == b["_id"]
    assert fused[0]["score"] == pytest.approx(1 / 62 + 1 / 61)


def test_select_evidence_dedupes_and_spreads():
    doc1, doc2 = ObjectId(), ObjectId()
    chunks = [{"_id": ObjectId(), "documentId": doc1, "textHash": f"h{i}", "tokenCount": 100} for i in range(5)]
    chunks.insert(1, {**chunks[0], "_id": ObjectId()})  # duplicate text
    chunks.append({"_id": ObjectId(), "documentId": doc2, "textHash": "other", "tokenCount": 100})
    picked = select_evidence(chunks, max_chunks=8, per_document=3)
    assert [c["textHash"] for c in picked] == ["h0", "h1", "h2", "other"]


def test_validate_citations_strips_fabricated_labels():
    text, labels = validate_citations("Refunds take 14 days [S1] and 30 days [S9].", {"S1", "S2"})
    assert labels == ["S1"]
    assert "[S9]" not in text and "[S1]" in text
