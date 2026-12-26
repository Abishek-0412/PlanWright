"""What a running job reports to the browser, one JSON object per line."""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from planwright.domain import SourceSnapshot

Stage = Literal["map", "scan", "code", "analyse", "plan", "design"]


class TextEvent(BaseModel):
    type: Literal["text"] = "text"
    delta: str


class SourcesEvent(BaseModel):
    type: Literal["sources"] = "sources"
    sources: list[SourceSnapshot]


class UsageEvent(BaseModel):
    """What one answer took."""

    type: Literal["usage"] = "usage"
    seconds: float
    input_tokens: int
    output_tokens: int


class ProgressEvent(BaseModel):
    type: Literal["progress"] = "progress"
    stage: Stage
    done: int = 0
    total: int = 0
    checked_ids: list[int] = []
    affected_ids: list[int] = []


class ChangedEvent(BaseModel):
    """The saved change has new content; the browser should load it again."""

    type: Literal["changed"] = "changed"


class ErrorEvent(BaseModel):
    type: Literal["error"] = "error"
    message: str


JobEvent = Annotated[
    TextEvent | SourcesEvent | UsageEvent | ProgressEvent | ChangedEvent | ErrorEvent,
    Field(discriminator="type"),
]
