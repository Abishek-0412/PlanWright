import logging

from planwright.core.errors import ModelError
from planwright.domain import Section
from planwright.llm.ports import TextEmbedder
from planwright.repositories.documents import DocumentRepository
from planwright.retrieval.ranking import build_fts_query, fuse_rankings, pack_vector, rank_by_similarity

logger = logging.getLogger(__name__)
_MIN_CANDIDATES = 24


class SectionSearch:
    """Exact words (BM25) and meaning (embeddings), merged. Works on words alone without a model."""

    def __init__(self, documents: DocumentRepository, embedder: TextEmbedder | None):
        self._documents = documents
        self._embedder = embedder

    async def search(self, project_id: int, query: str, limit: int) -> list[Section]:
        candidates = max(limit, _MIN_CANDIDATES)
        fts_query = build_fts_query(query)
        by_words = self._documents.keyword_search(project_id, fts_query, candidates) if fts_query else []
        by_meaning = await self._by_meaning(project_id, query, candidates)
        ranked_ids = fuse_rankings(by_words, by_meaning)[:limit]
        sections = {section.id: section for section in self._documents.sections(project_id)}
        return [sections[section_id] for section_id in ranked_ids]

    async def _by_meaning(self, project_id: int, query: str, candidates: int) -> list[int]:
        if self._embedder is None:
            return []
        try:
            await self._embed_new_sections(project_id, self._embedder)
            query_vector = (await self._embedder.embed([query]))[0]
        except ModelError as error:
            logger.warning("Embedding search skipped, using keywords only: %s", error)
            return []
        stored = self._documents.embeddings(project_id, self._embedder.model)
        return rank_by_similarity(query_vector, stored, candidates)

    async def _embed_new_sections(self, project_id: int, embedder: TextEmbedder) -> None:
        missing = self._documents.without_embedding(project_id, embedder.model)
        if not missing:
            return
        vectors = await embedder.embed([f"{section.heading}\n\n{section.text}" for section in missing])
        self._documents.save_embeddings(
            embedder.model,
            {section.id: pack_vector(vector) for section, vector in zip(missing, vectors, strict=True)},
        )
