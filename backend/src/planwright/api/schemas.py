from typing import Annotated

from pydantic import BaseModel, StringConstraints

from planwright.domain import Change, ChangeMessage, ChangeStatus, ItemKind, MapItem

ProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
MessageText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]


class ProjectCreate(BaseModel):
    name: ProjectName


class CodeFolderIn(BaseModel):
    path: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1_000)]


class CodeFolderOut(BaseModel):
    path: str
    file_count: int
    name_count: int


class SectionOut(BaseModel):
    """A section without its text, which is loaded only when it is opened."""

    id: int
    document_id: int
    document: str
    heading: str
    line_start: int
    line_end: int
    summary: str | None
    items: list[MapItem]


class ChatRequest(BaseModel):
    messages: Annotated[list[ChangeMessage], "Oldest first"]


class ChangeSummary(BaseModel):
    id: int
    title: str
    status: ChangeStatus
    updated_at: str


class ChangeDetail(Change):
    status: ChangeStatus
    messages: list[ChangeMessage]
    prompt: str | None


class RunRequest(BaseModel):
    """Send a message, or answers to the open questions, or neither to continue a stopped run."""

    message: MessageText | None = None
    answers: dict[str, Annotated[str, StringConstraints(max_length=2_000)]] | None = None


class SystemStatus(BaseModel):
    provider: str
    reader_model: str
    planner_model: str
    is_local: bool
    problem: str | None
    supported_files: list[str]
    max_upload_mb: int
    map_kinds: list[ItemKind]
