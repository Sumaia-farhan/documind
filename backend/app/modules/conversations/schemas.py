from pydantic import BaseModel, ConfigDict, Field


class ConversationScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    documentIds: list[str] | None = Field(default=None, max_length=50)
    collectionId: str | None = None


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, max_length=120)
    scope: ConversationScope = Field(default_factory=ConversationScope)
