import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field

from fastapi import Depends, Request

from planwright.core.config import Settings
from planwright.core.errors import ModelNotConfiguredError
from planwright.db.connection import connect
from planwright.llm.ports import LanguageModel, SectionJudge, TextEmbedder
from planwright.repositories.changes import ChangeRepository
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.reranker import Reranker
from planwright.retrieval.search import SectionSearch
from planwright.retrieval.vectors import QdrantVectors, SqliteVectors, VectorStore
from planwright.services.answering import AnsweringService
from planwright.services.mapping import MappingService
from planwright.services.planner import PlannerService


@dataclass
class AppContext:
    settings: Settings
    model: LanguageModel | None
    embedder: TextEmbedder | None
    judge: SectionJudge | None = None
    qdrant: QdrantVectors | None = None
    reranker: Reranker | None = None
    # Jobs in progress, such as "change:4", so the same work cannot run twice at once.
    running: set[str] = field(default_factory=set)


def get_context(request: Request) -> AppContext:
    return request.app.state.context


def get_connection(context: AppContext = Depends(get_context)) -> Iterator[sqlite3.Connection]:
    connection = connect(context.settings.db_path)
    try:
        yield connection
    finally:
        connection.close()


def get_projects(connection: sqlite3.Connection = Depends(get_connection)) -> ProjectRepository:
    return ProjectRepository(connection)


def get_documents(connection: sqlite3.Connection = Depends(get_connection)) -> DocumentRepository:
    return DocumentRepository(connection)


def get_changes(connection: sqlite3.Connection = Depends(get_connection)) -> ChangeRepository:
    return ChangeRepository(connection)


def get_model(context: AppContext = Depends(get_context)) -> LanguageModel:
    if context.model is None:
        raise ModelNotConfiguredError()
    return context.model


def get_vectors(
    documents: DocumentRepository = Depends(get_documents), context: AppContext = Depends(get_context)
) -> VectorStore:
    return context.qdrant or SqliteVectors(documents)


def get_search(
    documents: DocumentRepository = Depends(get_documents),
    vectors: VectorStore = Depends(get_vectors),
    context: AppContext = Depends(get_context),
) -> SectionSearch:
    return SectionSearch(documents, context.embedder, vectors, context.reranker)


def get_answering(
    documents: DocumentRepository = Depends(get_documents),
    search: SectionSearch = Depends(get_search),
    model: LanguageModel = Depends(get_model),
) -> AnsweringService:
    return AnsweringService(documents, search, model)


def get_mapping(
    documents: DocumentRepository = Depends(get_documents),
    model: LanguageModel = Depends(get_model),
    context: AppContext = Depends(get_context),
) -> MappingService:
    return MappingService(documents, model, context.settings.limits.batch_max_chars)


def get_planner(
    projects: ProjectRepository = Depends(get_projects),
    changes: ChangeRepository = Depends(get_changes),
    documents: DocumentRepository = Depends(get_documents),
    search: SectionSearch = Depends(get_search),
    model: LanguageModel = Depends(get_model),
    context: AppContext = Depends(get_context),
) -> PlannerService:
    limits = context.settings.limits
    return PlannerService(
        projects,
        changes,
        documents,
        search,
        model,
        limits.batch_max_chars,
        limits.analysis_max_chars,
        limits.code_max_chars,
        context.judge,
    )
