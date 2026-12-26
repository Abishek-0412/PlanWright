"""Fetches the local search models ahead of time:  python -m planwright.download_models <folder>"""

import asyncio
import sys
from pathlib import Path

from planwright.core.config import LOCAL_EMBEDDING_MODEL
from planwright.llm.local_embedder import LocalEmbedder
from planwright.retrieval.reranker import Reranker


async def main(folder: Path) -> None:
    await LocalEmbedder(LOCAL_EMBEDDING_MODEL, folder).embed(["ready"])
    await Reranker(folder).load()


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1])))
