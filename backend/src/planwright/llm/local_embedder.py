"""Embeddings made inside this process: free, private, and not counted against a hosted service's limits."""

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastembed import TextEmbedding

from planwright.core.errors import ModelError

logger = logging.getLogger(__name__)
# Sections can be long, so few at a time keeps memory low.
_BATCH_SIZE = 4


class LocalEmbedder:
    def __init__(self, model: str, cache_dir: Path):
        self.model = model
        self._cache_dir = cache_dir
        self._embedding: TextEmbedding | None = None
        # One thread: a cancelled request cannot stop its work, so the next one has to wait for it.
        self._thread = ThreadPoolExecutor(max_workers=1)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            return await asyncio.get_running_loop().run_in_executor(self._thread, self._embed, texts)
        except Exception as error:
            logger.warning("Local embedding failed: %s", type(error).__name__)
            raise ModelError("The local search model did not load.") from error

    def _embed(self, texts: list[str]) -> list[list[float]]:
        if self._embedding is None:
            self._embedding = TextEmbedding(self.model, cache_dir=str(self._cache_dir))
        return [vector.tolist() for vector in self._embedding.embed(texts, batch_size=_BATCH_SIZE)]
