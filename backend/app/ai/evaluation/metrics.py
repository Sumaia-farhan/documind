"""Retrieval recall@k and citation correctness over the labelled synthetic questions."""

from dataclasses import dataclass

from bson import ObjectId
from pymongo.database import Database

from app.ai.evaluation.corpus import QUESTIONS
from app.ai.retrieval.scope import resolve_scope
from app.ai.retrieval.service import embedding_model, retrieve
from app.core.dependencies import WorkspaceContext


@dataclass
class Report:
    mode: str
    recall_at_8: float
    misses: list[str]

    def __str__(self) -> str:
        lines = [f"{self.mode}: recall@8 = {self.recall_at_8:.2f} ({len(QUESTIONS) - len(self.misses)}/{len(QUESTIONS)})"]
        lines += [f"  miss: {q}" for q in self.misses]
        return "\n".join(lines)


def _supports(chunk: dict, titles: dict, doc_name: str, phrase: str) -> bool:
    return titles.get(chunk["documentId"]) == doc_name.rsplit(".", 1)[0] and phrase.lower() in chunk["text"].lower()


def recall_at_8(db: Database, ctx: WorkspaceContext, mode: str) -> Report:
    scope = resolve_scope(db, ctx, embedding_model=embedding_model())
    misses = []
    for question, doc_name, phrase in QUESTIONS:
        top = retrieve(db, ctx, scope, question, mode, limit=8).chunks
        if not any(_supports(c, scope.titles, doc_name, phrase) for c in top):
            misses.append(question)
    return Report(mode, 1 - len(misses) / len(QUESTIONS), misses)


def citation_correctness(answers: list[tuple[int, list[dict]]], db: Database, titles: dict) -> float:
    """Share of answers whose every citation points at a passage that really contains the expected fact.

    answers: (question index, citations with chunkId) as returned by the chat API.
    """
    if not answers:
        return 0.0
    good = 0
    for qi, citations in answers:
        _, doc_name, phrase = QUESTIONS[qi]
        chunks = list(db.document_chunks.find({"_id": {"$in": [ObjectId(str(c["chunkId"])) for c in citations]}}))
        if chunks and all(_supports(c, titles, doc_name, phrase) for c in chunks):
            good += 1
    return good / len(answers)
