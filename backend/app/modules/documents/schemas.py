from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Visibility = Literal["workspace", "restricted"]


class DocumentUpdate(BaseModel):
    """Send folderId: null to move to the root; omit it to leave it in place."""

    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    folderId: str | None = None
    tags: list[str] | None = Field(default=None, max_length=20)

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, tags: list[str] | None) -> list[str] | None:
        if tags is None:
            return None
        cleaned: list[str] = []
        for tag in tags:
            t = " ".join(tag.split())
            if not 1 <= len(t) <= 40:
                raise ValueError("each tag must be 1-40 characters")
            if t.casefold() not in {c.casefold() for c in cleaned}:
                cleaned.append(t)
        return cleaned


class Grant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    userId: str
    permission: Literal["read", "edit"]


class PermissionsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visibility: Visibility
    grants: list[Grant] = Field(default_factory=list, max_length=50)
