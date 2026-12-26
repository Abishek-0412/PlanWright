"""Measure how often search finds the passage that holds the answer, for each way of splitting and ranking.

    uv run python scripts/score_search.py

Uses only local models: nomic-embed-text on Ollama and a small reranker, downloaded on first use.
"""

import asyncio
import json
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from planwright.core.config import LOCAL_EMBEDDING_MODEL, Settings
from planwright.db.connection import connect
from planwright.db.migrations import migrate
from planwright.ingestion.sections import ParsedSection, split_sections
from planwright.llm.local_embedder import LocalEmbedder
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.ranking import build_fts_query, fuse_rankings, pack_vector, rank_by_similarity
from planwright.retrieval.reranker import Reranker

EVALS = Path(__file__).parents[1] / "evals"
QUESTIONS = [q for q in json.loads((EVALS / "questions.json").read_text()) if q["passage"]]
DOCS = {path.name: path.read_text() for path in sorted((EVALS / "docs").glob("*.md"))}
EMBEDDING_MODEL = "nomic-embed-text"
CANDIDATES = 24
SENT = 6  # Sections given to the model for one answer, as in services/answering.py.

Splitter = Callable[[str], list[ParsedSection]]
embedder = OllamaEmbeddings(model=EMBEDDING_MODEL, base_url=Settings(_env_file=None).ollama_url)


built_in = LocalEmbedder(LOCAL_EMBEDDING_MODEL, Settings(_env_file=None).local_models_dir)


def by_heading(text: str) -> list[ParsedSection]:
    return split_sections(text, Settings(_env_file=None).section_max_chars)


def by_size(size: int, overlap: int) -> Splitter:
    splitter = RecursiveCharacterTextSplitter(chunk_size=size, chunk_overlap=overlap, separators=[" ", ""])
    return lambda text: [ParsedSection("", 0, 0, piece) for piece in splitter.split_text(text)]


def by_meaning(text: str) -> list[ParsedSection]:
    """Start a new piece where a sentence is least like the one before it."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n\n+", text) if s.strip()]
    vectors = np.array(embedder.embed_documents(sentences))
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    likeness = (vectors[1:] * vectors[:-1]).sum(axis=1)
    threshold = np.percentile(likeness, 30)
    pieces = [[sentences[0]]]
    for sentence, alike in zip(sentences[1:], likeness, strict=True):
        if alike < threshold:
            pieces.append([])
        pieces[-1].append(sentence)
    return [ParsedSection("", 0, 0, " ".join(piece)) for piece in pieces]


SPLITTERS: dict[str, Splitter] = {
    "Headings (Planwright)": by_heading,
    "400 characters": by_size(400, 0),
    "400 characters, 80 overlap": by_size(400, 80),
    "800 characters": by_size(800, 0),
    "800 characters, 160 overlap": by_size(800, 160),
    "Meaning": by_meaning,
}


def score(rankings: list[list[int]], texts: dict[int, str]) -> str:
    ranks = []
    for question, ranking in zip(QUESTIONS, rankings, strict=True):
        hits = (rank for rank, id_ in enumerate(ranking, 1) if question["passage"] in texts[id_])
        ranks.append(next(hits, None))
    hit_rates = [sum(rank is not None and rank <= k for rank in ranks) / len(ranks) for k in (1, 3, SENT)]
    sent = np.mean([sum(len(texts[id_]) for id_ in ranking[:SENT]) for ranking in rankings])
    return " | ".join([f"{rate:.0%}" for rate in hit_rates] + [f"{sent:,.0f}"])


async def main(folder: Path) -> None:
    migrate(folder / "eval.db")
    connection = connect(folder / "eval.db")
    documents, projects = DocumentRepository(connection), ProjectRepository(connection)
    questions = [question["question"] for question in QUESTIONS]
    question_vectors = await embedder.aembed_documents(questions)
    marked_vectors = await embedder.aembed_documents([f"search_query: {q}" for q in questions])
    splits, by_ranking = {}, {}

    for name, split in SPLITTERS.items():
        project = projects.create(name)
        for document, text in DOCS.items():
            documents.save(project.id, document, 0, split(text))
        sections = documents.sections(project.id)
        texts = {s.id: s.text for s in sections}
        full = {s.id: f"{s.heading}\n\n{s.text}".strip() for s in sections}

        async def nearest(queries, prefix="", embed=embedder.aembed_documents, full=full) -> list[list[int]]:
            vectors = await embed([prefix + text for text in full.values()])
            stored = [(id_, pack_vector(vector)) for id_, vector in zip(full, vectors, strict=True)]
            return [rank_by_similarity(query, stored, CANDIDATES) for query in queries]

        words = [
            documents.keyword_search(project.id, query, CANDIDATES) if query else []
            for query in map(build_fts_query, questions)
        ]
        meaning = await nearest(question_vectors)

        both = [fuse_rankings(*pair) for pair in zip(words, meaning, strict=True)]

        splits[name] = (len(sections), score(both, texts))
        if split is by_heading:
            reranked, milliseconds = await rerank(questions, both, full)
            rankings = {
                "Words only": words,
                "Meaning only": meaning,
                "Meaning only, texts marked as question or document": await nearest(
                    marked_vectors, "search_document: "
                ),
                "Meaning only, built-in model": await nearest(
                    await built_in.embed(questions), embed=built_in.embed
                ),
                "Words + meaning": both,
                f"Words + meaning, reranked ({milliseconds:.0f} ms)": reranked,
            }
            by_ranking = {label: score(ranking, texts) for label, ranking in rankings.items()}
    connection.close()

    head = f"Hit@1 | Hit@3 | Hit@{SENT} | Characters sent |"
    print(f"{len(QUESTIONS)} questions, {len(DOCS)} documents\n\n| Ranked by | {head}\n|---|---|---|---|---|")
    for label, row in by_ranking.items():
        print(f"| {label} | {row} |")
    print(f"\n| Split by | Pieces | {head}\n|---|---|---|---|---|---|")
    for name, (pieces, row) in splits.items():
        print(f"| {name} | {pieces} | {row} |")


async def rerank(
    questions: list[str], rankings: list[list[int]], full: dict[int, str]
) -> tuple[list[list[int]], float]:
    reranker = Reranker(Settings(_env_file=None).local_models_dir)
    await reranker.load()
    started = time.perf_counter()
    result = []
    for question, ids in zip(questions, rankings, strict=True):
        ids = ids[:CANDIDATES]
        order = await reranker.order(question, [full[id_] for id_ in ids])
        result.append([ids[index] for index in order])
    return result, (time.perf_counter() - started) / len(questions) * 1000


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(main(Path(folder)))
