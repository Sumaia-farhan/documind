"""Resolve what a caller may search: authorised documents and their published active generation."""

from dataclasses import dataclass, field

from bson import ObjectId
from pymongo.database import Database

from app.core.dependencies import WorkspaceContext
from app.core.exceptions import not_found
from app.modules.permissions.service import readable_filter
from app.shared.utils import parse_oid


@dataclass
class Scope:
    # revisionId -> (documentId, generationId)
    pairs: dict[ObjectId, tuple[ObjectId, ObjectId]] = field(default_factory=dict)
    titles: dict[ObjectId, str] = field(default_factory=dict)
    vector_revisions: set[ObjectId] = field(default_factory=set)

    @property
    def revision_ids(self) -> list[ObjectId]:
        return list(self.pairs)

    def allows(self, chunk: dict) -> bool:
        pair = self.pairs.get(chunk["revisionId"])
        return pair is not None and pair == (chunk["documentId"], chunk["generationId"])


def resolve_scope(db: Database, ctx: WorkspaceContext, *, document_ids: list[ObjectId] | None = None,
                  collection_id: str | ObjectId | None = None, folder_id: str | None = None,
                  embedding_model: str | None = None) -> Scope:
    query = {**readable_filter(ctx), "activeRevisionId": {"$ne": None}}
    if document_ids is not None:
        query["_id"] = {"$in": document_ids}
    if collection_id:
        cid = collection_id if isinstance(collection_id, ObjectId) else parse_oid(collection_id, "Collection")
        coll = db.collections.find_one({"_id": cid, "workspaceId": ctx.workspace_id, "archivedAt": None})
        if not coll:
            raise not_found("Collection not found")
        allowed = set(coll["documentIds"])
        if document_ids is not None:
            allowed &= set(document_ids)
        query["_id"] = {"$in": list(allowed)}
    if folder_id:
        query["folderId"] = parse_oid(folder_id, "Folder")

    docs = {d["activeRevisionId"]: d for d in db.documents.find(query, {"activeRevisionId": 1, "title": 1})}
    scope = Scope()
    for rev in db.document_revisions.find(
        {"_id": {"$in": list(docs)}, "generationId": {"$ne": None}},
        {"documentId": 1, "generationId": 1, "embeddingModel": 1},
    ):
        scope.pairs[rev["_id"]] = (rev["documentId"], rev["generationId"])
        scope.titles[rev["documentId"]] = docs[rev["_id"]]["title"]
        # Never mix vector spaces: only revisions embedded with the current model are vector-searchable.
        if embedding_model and rev.get("embeddingModel") == embedding_model:
            scope.vector_revisions.add(rev["_id"])
    return scope
