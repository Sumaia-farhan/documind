from pydantic import BaseModel, ConfigDict, Field


class CollectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)


class CollectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=80)
    addDocumentIds: list[str] = Field(default_factory=list, max_length=100)
    removeDocumentIds: list[str] = Field(default_factory=list, max_length=100)
