from bson import ObjectId

RRF_K = 60


def reciprocal_rank_fusion(*ranked_lists: list[dict], k: int = RRF_K) -> list[dict]:
    """score(c) = sum over lists of 1 / (k + rank(c)), rank starting at 1."""
    scores: dict[ObjectId, float] = {}
    chunks: dict[ObjectId, dict] = {}
    for ranked in ranked_lists:
        for rank, chunk in enumerate(ranked, start=1):
            scores[chunk["_id"]] = scores.get(chunk["_id"], 0.0) + 1.0 / (k + rank)
            chunks.setdefault(chunk["_id"], chunk)
    order = sorted(scores, key=lambda cid: -scores[cid])
    return [{**chunks[cid], "score": scores[cid]} for cid in order]


def select_evidence(ranked: list[dict], max_chunks: int = 8, token_budget: int = 6000,
                    per_document: int = 3) -> list[dict]:
    """Drop duplicate text, spread across documents and stay inside the context budget."""
    picked: list[dict] = []
    seen_hashes: set[str] = set()
    per_doc: dict[ObjectId, int] = {}
    used = 0
    for chunk in ranked:
        if chunk["textHash"] in seen_hashes or per_doc.get(chunk["documentId"], 0) >= per_document:
            continue
        if used + chunk["tokenCount"] > token_budget:
            continue
        picked.append(chunk)
        seen_hashes.add(chunk["textHash"])
        per_doc[chunk["documentId"]] = per_doc.get(chunk["documentId"], 0) + 1
        used += chunk["tokenCount"]
        if len(picked) == max_chunks:
            break
    return picked
