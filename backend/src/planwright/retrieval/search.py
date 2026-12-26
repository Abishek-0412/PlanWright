import logging

from planwright.core.errors import ModelError, VectorStoreError
from planwright.domain import Section
from planwright.llm.ports import TextEmbedder
from planwright.repositories.documents import DocumentRepository
from planwright.retrieval.ranking import build_fts_query, fuse_rankings
from planwright.retrieval.reranker import Reranker
from planwright.retrieval.vectors import SqliteVectors, VectorStore

logger = logging.getLogger(__name__)
_MIN_CANDIDATES = 24


class SectionSearch:
    """Exact words (BM25) and meaning (embeddings), merged. Works on words alone without a model."""

    def __init__(
        self,
        documents: DocumentRepository,
        embedder: TextEmbedder | None,
        vectors: VectorStore | None = None,
        reranker: Reranker | None = None,
    ):
        self._documents = documents
        self._embedder = embedder
        self._vectors = vectors or SqliteVectors(documents)
        self._reranker = reranker

    async def search(self, project_id: int, query: str, limit: int) -> list[Section]:
        candidates = max(limit, _MIN_CANDIDATES)
        sections = self._documents.sections(project_id)
        fts_query = build_fts_query(query)
        by_words = self._documents.keyword_search(project_id, fts_query, candidates) if fts_query else []
        by_meaning = await self._by_meaning(project_id, sections, query, candidates)
        by_id = {section.id: section for section in sections}
        return [by_id[section_id] for section_id in fuse_rankings(by_words, by_meaning)[:limit]]

    async def search_for_answer(self, project_id: int, question: str, limit: int) -> list[Section]:
        """For questions. A change request is not one, so the planner uses plain search."""
        found = await self.search(project_id, question, _MIN_CANDIDATES)
        if self._reranker and found:
            texts = [f"{section.heading}\n\n{section.text}" for section in found]
            found = [found[index] for index in await self._reranker.order(question, texts)]
        return found[:limit]

    async def _by_meaning(
        self, project_id: int, sections: list[Section], query: str, candidates: int
    ) -> list[int]:
        if self._embedder is None or not sections:
            return []
        model = self._embedder.model
        try:
            missing = await self._vectors.without_vector(model, project_id, sections)
            if missing:
                texts = [f"{section.heading}\n\n{section.text}" for section in missing]
                await self._vectors.save(model, project_id, missing, await self._embedder.embed(texts))
            query_vector = (await self._embedder.embed([query]))[0]
            return await self._vectors.nearest(model, project_id, sections, query_vector, candidates)
        except (ModelError, VectorStoreError) as error:
            logger.warning("Embedding search skipped, using keywords only: %s", error)
            return []
