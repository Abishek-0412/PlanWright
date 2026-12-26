"""Where section embeddings are kept: in SQLite by default, or in a Qdrant vector database."""

import re
import uuid
from typing import Protocol

import httpx
from qdrant_client import AsyncQdrantClient, models
from qdrant_client.http.exceptions import ApiException

from planwright.core.errors import VectorStoreError
from planwright.domain import Section
from planwright.repositories.documents import DocumentRepository
from planwright.retrieval.ranking import pack_vector, rank_by_similarity

_PAGE = 1_000


class VectorStore(Protocol):
    async def without_vector(self, model: str, project_id: int, sections: list[Section]) -> list[Section]: ...

    async def save(
        self, model: str, project_id: int, sections: list[Section], vectors: list[list[float]]
    ) -> None: ...

    async def nearest(
        self, model: str, project_id: int, sections: list[Section], query: list[float], limit: int
    ) -> list[int]: ...

    async def keep_only(self, project_id: int, sections: list[Section]) -> None: ...


class SqliteVectors:
    """Vectors sit next to their sections and are deleted with them."""

    def __init__(self, documents: DocumentRepository):
        self._documents = documents

    async def without_vector(self, model: str, project_id: int, sections: list[Section]) -> list[Section]:
        return self._documents.without_embedding(project_id, model)

    async def save(
        self, model: str, project_id: int, sections: list[Section], vectors: list[list[float]]
    ) -> None:
        packed = {section.id: pack_vector(vector) for section, vector in zip(sections, vectors, strict=True)}
        self._documents.save_embeddings(model, packed)

    async def nearest(
        self, model: str, project_id: int, sections: list[Section], query: list[float], limit: int
    ) -> list[int]:
        return rank_by_similarity(query, self._documents.embeddings(project_id, model), limit)

    async def keep_only(self, project_id: int, sections: list[Section]) -> None:
        pass


class QdrantVectors:
    """One collection per embedding model. Only vectors and ids are stored, never the text.

    A point's id is made from the section's own text, so a vector can never belong to other text, and an
    unchanged section keeps its vector when its document is uploaded again.
    """

    def __init__(self, client: AsyncQdrantClient):
        self._client = client

    async def without_vector(self, model: str, project_id: int, sections: list[Section]) -> list[Section]:
        stored: set[str] = set()
        page = None
        async with _explained():
            if not await self._client.collection_exists(_collection(model)):
                return sections
            while True:
                points, page = await self._client.scroll(
                    _collection(model),
                    scroll_filter=_of_project(project_id),
                    limit=_PAGE,
                    offset=page,
                    with_payload=False,
                )
                stored |= {str(point.id) for point in points}
                if page is None:
                    break
            wanted = {_point_id(project_id, section) for section in sections}
            if removed := stored - wanted:
                await self._client.delete(_collection(model), models.PointIdsList(points=list(removed)))
        return [section for section in sections if _point_id(project_id, section) not in stored]

    async def save(
        self, model: str, project_id: int, sections: list[Section], vectors: list[list[float]]
    ) -> None:
        name = _collection(model)
        async with _explained():
            if not await self._client.collection_exists(name):
                size = models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE)
                await self._client.create_collection(name, vectors_config=size)
                await self._client.create_payload_index(name, "project_id", models.PayloadSchemaType.INTEGER)
            points = [
                models.PointStruct(
                    id=_point_id(project_id, section), vector=vector, payload={"project_id": project_id}
                )
                for section, vector in zip(sections, vectors, strict=True)
            ]
            for start in range(0, len(points), _PAGE):
                await self._client.upsert(name, points[start : start + _PAGE], wait=True)

    async def nearest(
        self, model: str, project_id: int, sections: list[Section], query: list[float], limit: int
    ) -> list[int]:
        section_ids = {_point_id(project_id, section): section.id for section in sections}
        async with _explained():
            found = await self._client.query_points(
                _collection(model),
                query=query,
                query_filter=_of_project(project_id),
                limit=limit,
                with_payload=False,
            )
        return [section_ids[str(point.id)] for point in found.points if str(point.id) in section_ids]

    async def keep_only(self, project_id: int, sections: list[Section]) -> None:
        unwanted = _of_project(project_id)
        if sections:
            wanted = {_point_id(project_id, section) for section in sections}
            unwanted.must_not = [models.HasIdCondition(has_id=list(wanted))]
        async with _explained():
            for collection in (await self._client.get_collections()).collections:
                if collection.name.startswith("sections_"):
                    selector = models.FilterSelector(filter=unwanted)
                    await self._client.delete(collection.name, selector, wait=True)


class _explained:
    async def __aenter__(self) -> None:
        pass

    async def __aexit__(self, _type, error: BaseException | None, _trace) -> None:
        if isinstance(error, (ApiException, httpx.HTTPError)):
            raise VectorStoreError() from error


def _collection(model: str) -> str:
    return "sections_" + re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def _of_project(project_id: int) -> models.Filter:
    match = models.MatchValue(value=project_id)
    return models.Filter(must=[models.FieldCondition(key="project_id", match=match)])


def _point_id(project_id: int, section: Section) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{project_id}\0{section.heading}\0{section.text}"))
