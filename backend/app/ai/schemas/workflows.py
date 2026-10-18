"""JSON schemas the model must return for each workflow (OpenRouter `json_schema` response mode) + Pydantic validators."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CitedText(_Strict):
    text: str = Field(max_length=1200)
    citations: list[str] = Field(max_length=6)


class SummaryBatch(_Strict):
    points: list[CitedText] = Field(max_length=8)


class SummaryFinal(_Strict):
    overview: str = Field(max_length=4000)
    keyPoints: list[CitedText] = Field(max_length=12)


class Side(_Strict):
    text: str = Field(max_length=800)
    citations: list[str] = Field(max_length=6)


class Topic(_Strict):
    topic: str = Field(max_length=200)
    relation: Literal["agree", "differ", "only_left", "only_right"]
    left: Side | None
    right: Side | None


class Comparison(_Strict):
    overview: str = Field(max_length=2000)
    topics: list[Topic] = Field(max_length=15)


class Contact(_Strict):
    name: str | None = Field(max_length=200)
    role: str | None = Field(max_length=200)
    email: str | None = Field(max_length=200)
    phone: str | None = Field(max_length=60)
    evidence: list[str] = Field(max_length=4)


class KeyDate(_Strict):
    date: str | None = Field(max_length=60)
    description: str | None = Field(max_length=400)
    evidence: list[str] = Field(max_length=4)


class ActionItem(_Strict):
    action: str | None = Field(max_length=400)
    owner: str | None = Field(max_length=200)
    due: str | None = Field(max_length=60)
    evidence: list[str] = Field(max_length=4)


class Extraction(_Strict):
    items: list[dict] = Field(max_length=40)


PRESETS: dict[str, tuple[type[_Strict], tuple[str, ...], str]] = {
    # preset: (item model, fields that must appear verbatim in the cited text, instruction)
    "contacts": (Contact, ("name", "email", "phone"),
                 "List people or organisations named as contacts, with role, email and phone when stated."),
    "key_dates": (KeyDate, ("date",), "List dates and deadlines with what happens on each, writing the date exactly as in the text."),
    "action_items": (ActionItem, ("owner", "due"), "List tasks someone must do, with owner and due date when stated."),
}


def response_format(name: str, model: type[BaseModel]) -> dict:
    # strict=False: not every provider supports length limits in strict mode; we validate with Pydantic anyway.
    return {"type": "json_schema", "json_schema": {"name": name, "strict": False, "schema": model.model_json_schema()}}


def extraction_format(preset: str) -> dict:
    item, _, _ = PRESETS[preset]
    schema = {"type": "object", "additionalProperties": False, "required": ["items"],
              "properties": {"items": {"type": "array", "items": item.model_json_schema()}}}
    return {"type": "json_schema", "json_schema": {"name": f"extract_{preset}", "strict": False, "schema": schema}}
