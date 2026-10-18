from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requestId: str = Field(min_length=1, max_length=100)


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documentId: str
    revisionId: str | None = None


class SummarizeIn(_In, SourceRef):
    mode: Literal["short", "detailed"] = "short"


class CompareIn(_In):
    left: SourceRef
    right: SourceRef
    focus: str | None = Field(default=None, max_length=200)


class ExtractIn(_In, SourceRef):
    preset: Literal["contacts", "key_dates", "action_items"]
