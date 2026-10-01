from pydantic import BaseModel, ConfigDict, Field


class FolderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)
    parentId: str | None = None


class FolderUpdate(BaseModel):
    """Send parentId: null to move a folder to the root; omit it to leave it in place."""

    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=120)
    parentId: str | None = None
