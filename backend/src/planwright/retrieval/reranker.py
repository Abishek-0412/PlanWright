"""Reads the question and each candidate together, which ranks better than comparing them separately.

A small model that runs in this process: nothing is sent anywhere. Its effect is measured by
scripts/score_search.py.
"""

import asyncio
import logging
from pathlib import Path

from fastembed.rerank.cross_encoder import TextCrossEncoder

logger = logging.getLogger(__name__)
MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


class Reranker:
    def __init__(self, cache_dir: Path):
        self._cache_dir = cache_dir
        self._model: TextCrossEncoder | None = None
        self._loading = asyncio.Lock()

    async def load(self) -> TextCrossEncoder:
        """Downloads the model (about 80 MB) the first time."""
        async with self._loading:
            if self._model is None:
                self._model = await asyncio.to_thread(TextCrossEncoder, MODEL, cache_dir=str(self._cache_dir))
        return self._model

    async def order(self, question: str, texts: list[str]) -> list[int]:
        """Positions of the texts, best first. Keeps the given order if the model is unavailable."""
        try:
            model = await self.load()
            scores = await asyncio.to_thread(lambda: list(model.rerank(question, texts)))
        except Exception as error:
            logger.warning("Reranking skipped: %s", type(error).__name__)
            return list(range(len(texts)))
        return sorted(range(len(texts)), key=lambda index: -scores[index])
