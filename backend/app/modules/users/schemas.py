from pydantic import BaseModel, ConfigDict, Field


class UserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fullName: str = Field(min_length=1, max_length=100)
