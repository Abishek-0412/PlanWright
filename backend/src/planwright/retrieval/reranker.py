"""Reads the question and each candidate together, which ranks better than comparing them separately.

A small model that runs in this process: nothing is sent anywhere. Its effect is measured by
scripts/score_search.py.
"""

import asyncio
import logging
import time
from pathlib import Path

from fastembed.rerank.cross_encoder import TextCrossEncoder

from planwright.core.errors import ModelError

logger = logging.getLogger(__name__)
MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
_RETRY_AFTER_SECONDS = 300


class Reranker:
    def __init__(self, cache_dir: Path):
        self._cache_dir = cache_dir
        self._model: TextCrossEncoder | None = None
        self._loading = asyncio.Lock()
        self._retry_at = 0.0

    async def load(self) -> TextCrossEncoder:
        """Downloads the model (about 80 MB) the first time."""
        async with self._loading:
            if self._model is None:
                # Without a connection each attempt takes many seconds, so not on every question.
                if time.monotonic() < self._retry_at:
                    raise ModelError("The reranker did not load a moment ago.")
                try:
                    self._model = await asyncio.to_thread(
                        TextCrossEncoder, MODEL, cache_dir=str(self._cache_dir)
                    )
                except Exception:
                    self._retry_at = time.monotonic() + _RETRY_AFTER_SECONDS
                    raise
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
