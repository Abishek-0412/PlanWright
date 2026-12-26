import logging
import uuid
from pathlib import PurePath
from typing import get_args

from fastapi import APIRouter, Depends, UploadFile
from fastapi.responses import StreamingResponse

from planwright.api.dependencies import (
    AppContext,
    get_answering,
    get_changes,
    get_context,
    get_documents,
    get_mapping,
    get_planner,
    get_projects,
    get_vectors,
)
from planwright.api.schemas import (
    ChangeDetail,
    ChangeSummary,
    ChatRequest,
    CodeFolderIn,
    CodeFolderOut,
    ProjectCreate,
    RunRequest,
    SectionOut,
    SystemStatus,
)
from planwright.api.streaming import stream_job
from planwright.core.errors import (
    ModelNotConfiguredError,
    NotFoundError,
    UnreadableFileError,
    VectorStoreError,
)
from planwright.domain import Document, ItemKind, Project, Section
from planwright.ingestion.codebase import Codebase, resolve_code_folder
from planwright.ingestion.extract import SUPPORTED_SUFFIXES, extract_text
from planwright.ingestion.sections import split_sections
from planwright.repositories.changes import ChangeRepository
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.vectors import VectorStore
from planwright.sample.seed import create_sample
from planwright.services.answering import AnsweringService
from planwright.services.handoff import render_handoff
from planwright.services.mapping import MappingService
from planwright.services.planner import PlannerService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


@router.get("/status")
def read_status(context: AppContext = Depends(get_context)) -> SystemStatus:
    settings = context.settings
    return SystemStatus(
        provider=settings.model_provider,
        reader_model=settings.reader_model,
        planner_model=settings.planner_model,
        is_local=settings.model_provider == "ollama",
        problem=str(ModelNotConfiguredError()) if context.model is None else None,
        supported_files=sorted(SUPPORTED_SUFFIXES),
        max_upload_mb=settings.max_upload_mb,
        map_kinds=list(get_args(ItemKind)),
    )


@router.get("/projects")
def list_projects(projects: ProjectRepository = Depends(get_projects)) -> list[Project]:
    return projects.list()


@router.post("/projects", status_code=201)
def create_project(body: ProjectCreate, projects: ProjectRepository = Depends(get_projects)) -> Project:
    return projects.create(body.name)


@router.post("/projects/sample", status_code=201)
async def create_sample_project(
    projects: ProjectRepository = Depends(get_projects),
    documents: DocumentRepository = Depends(get_documents),
    changes: ChangeRepository = Depends(get_changes),
) -> Project:
    return await create_sample(projects, documents, changes)


@router.delete("/projects/{project_id}", status_code=204)
async def delete_project(
    project_id: int,
    projects: ProjectRepository = Depends(get_projects),
    vectors: VectorStore = Depends(get_vectors),
) -> None:
    projects.get(project_id)
    await vectors.keep_only(project_id, [])
    projects.delete(project_id)


@router.get("/projects/{project_id}/code")
def read_code_folder(
    project_id: int, projects: ProjectRepository = Depends(get_projects)
) -> CodeFolderOut | None:
    code_path = projects.get(project_id).code_path
    return _describe_code_folder(code_path) if code_path else None


@router.put("/projects/{project_id}/code")
def connect_code_folder(
    project_id: int, body: CodeFolderIn, projects: ProjectRepository = Depends(get_projects)
) -> CodeFolderOut:
    folder = _describe_code_folder(str(resolve_code_folder(body.path)))
    projects.set_code_path(project_id, folder.path)
    return folder


@router.delete("/projects/{project_id}/code", status_code=204)
def disconnect_code_folder(project_id: int, projects: ProjectRepository = Depends(get_projects)) -> None:
    projects.set_code_path(project_id, None)


@router.get("/projects/{project_id}/documents")
def list_documents(
    project_id: int,
    projects: ProjectRepository = Depends(get_projects),
    documents: DocumentRepository = Depends(get_documents),
) -> list[Document]:
    projects.get(project_id)
    return documents.list(project_id)


@router.post("/projects/{project_id}/documents", status_code=201)
def upload_document(
    project_id: int,
    file: UploadFile,
    projects: ProjectRepository = Depends(get_projects),
    documents: DocumentRepository = Depends(get_documents),
    context: AppContext = Depends(get_context),
) -> Document:
    projects.get(project_id)
    settings = context.settings
    name = PurePath((file.filename or "").replace("\\", "/")).name
    max_bytes = settings.max_upload_mb * 1024 * 1024
    content = file.file.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise UnreadableFileError(f"{name}: files can be up to {settings.max_upload_mb} MB.")
    sections = split_sections(extract_text(name, content), settings.section_max_chars)
    if not sections:
        raise UnreadableFileError(f"{name}: this file has headings but no text under them.")
    return documents.save(project_id, name, len(content), sections)


@router.delete("/documents/{document_id}", status_code=204)
async def delete_document(
    document_id: int,
    documents: DocumentRepository = Depends(get_documents),
    vectors: VectorStore = Depends(get_vectors),
) -> None:
    project_id = documents.get(document_id).project_id
    # Deleted before anything is awaited, so a copy uploaded in the meantime is never the one deleted.
    documents.delete(document_id)
    try:
        await vectors.keep_only(project_id, documents.sections(project_id))
    except VectorStoreError as error:
        logger.warning("Vectors of a deleted document were not removed yet: %s", error)


@router.get("/projects/{project_id}/sections")
def list_sections(
    project_id: int, documents: DocumentRepository = Depends(get_documents)
) -> list[SectionOut]:
    return [
        SectionOut(
            **section.model_dump(exclude={"text", "note"}),
            summary=section.note.summary if section.note else None,
            items=section.note.items if section.note else [],
        )
        for section in documents.sections(project_id)
    ]


@router.get("/projects/{project_id}/sections/{section_id}")
def read_section(
    project_id: int, section_id: int, documents: DocumentRepository = Depends(get_documents)
) -> Section:
    for section in documents.sections(project_id):
        if section.id == section_id:
            return section
    raise NotFoundError("This section is from an older version of the document.")


@router.post("/projects/{project_id}/map")
async def build_map(
    project_id: int,
    mapping: MappingService = Depends(get_mapping),
    context: AppContext = Depends(get_context),
) -> StreamingResponse:
    return stream_job(mapping.run(project_id), context.running, f"map:{project_id}")


@router.post("/projects/{project_id}/chat")
async def chat(
    project_id: int,
    body: ChatRequest,
    answering: AnsweringService = Depends(get_answering),
    context: AppContext = Depends(get_context),
) -> StreamingResponse:
    return stream_job(answering.answer(project_id, body.messages), context.running, f"chat:{uuid.uuid4()}")


@router.get("/projects/{project_id}/changes")
def list_changes(project_id: int, changes: ChangeRepository = Depends(get_changes)) -> list[ChangeSummary]:
    return [
        ChangeSummary(id=c.id, title=c.title, status=c.state.status, updated_at=c.updated_at)
        for c in changes.list(project_id)
    ]


@router.post("/projects/{project_id}/changes", status_code=201)
def create_change(
    project_id: int,
    projects: ProjectRepository = Depends(get_projects),
    changes: ChangeRepository = Depends(get_changes),
) -> ChangeDetail:
    projects.get(project_id)
    return _change_detail(changes, changes.create(project_id).id)


@router.get("/changes/{change_id}")
def read_change(change_id: int, changes: ChangeRepository = Depends(get_changes)) -> ChangeDetail:
    return _change_detail(changes, change_id)


@router.delete("/changes/{change_id}", status_code=204)
def delete_change(change_id: int, changes: ChangeRepository = Depends(get_changes)) -> None:
    changes.delete(change_id)


@router.post("/changes/{change_id}/run")
async def run_change(
    change_id: int,
    body: RunRequest,
    planner: PlannerService = Depends(get_planner),
    changes: ChangeRepository = Depends(get_changes),
    context: AppContext = Depends(get_context),
) -> StreamingResponse:
    changes.get(change_id)
    return stream_job(
        planner.run(change_id, body.message, body.answers), context.running, f"change:{change_id}"
    )


def _describe_code_folder(path: str) -> CodeFolderOut:
    codebase = Codebase.read(path)
    return CodeFolderOut(
        path=path,
        file_count=len(codebase.files),
        name_count=sum(len(file.names) for file in codebase.files),
    )


def _change_detail(changes: ChangeRepository, change_id: int) -> ChangeDetail:
    change = changes.get(change_id)
    return ChangeDetail(
        **change.model_dump(),
        status=change.state.status,
        messages=changes.messages(change_id),
        prompt=render_handoff(change),
    )
