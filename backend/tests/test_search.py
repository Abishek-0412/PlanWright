import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import GenericFakeChatModel
from langchain_core.messages import AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
from qdrant_client import AsyncQdrantClient

from planwright.db.connection import connect
from planwright.db.migrations import migrate
from planwright.domain import ChangeMessage, Usage
from planwright.ingestion.sections import split_sections
from planwright.llm.chat_model import LangChainModel
from planwright.main import create_app
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.reranker import Reranker
from planwright.retrieval.search import SectionSearch
from planwright.retrieval.vectors import QdrantVectors, SqliteVectors
from planwright.sample.script import ScriptedModel

EVALS = Path(__file__).parents[1] / "evals"


class CountingEmbedder:
    """Places a text by which of these topics it mentions, and counts what it was asked to embed."""

    model = "test/embedder:1"
    topics = ("boat", "invoice", "crane", "ferry")

    def __init__(self):
        self.embedded: list[str] = []

    async def embed(self, texts):
        self.embedded += texts
        return [[0.1 + text.lower().count(topic) for topic in self.topics] for text in texts]


@pytest.fixture
def documents(tmp_path):
    migrate(tmp_path / "t.db")
    connection = connect(tmp_path / "t.db")
    yield DocumentRepository(connection)
    connection.close()


@pytest.fixture(params=["sqlite", "qdrant"])
def vectors(request, documents):
    return SqliteVectors(documents) if request.param == "sqlite" else memory_qdrant()


def memory_qdrant():
    return QdrantVectors(AsyncQdrantClient(":memory:"))


def new_project(documents, name, text):
    project = ProjectRepository(documents._db).create(name)
    documents.save(project.id, "a.md", 0, split_sections(text, 4_000))
    return project.id


def test_meaning_finds_sections_of_this_project_only(documents, vectors):
    first = new_project(documents, "One", "# A\nboat boat\n# B\ninvoice")
    new_project(documents, "Two", "# A\nboat boat boat")
    embedder = CountingEmbedder()
    search = SectionSearch(documents, embedder, vectors)

    async def run():
        return await search.search(first, "invoice", 2), await search.search(first, "boat", 1)

    invoice, boat = asyncio.run(run())
    assert [section.heading for section in invoice] == ["B", "A"]
    assert [section.heading for section in boat] == ["A"]
    assert len(embedder.embedded) == 2 + 2, "each section is embedded once, and each question once"


def test_an_edit_embeds_only_what_changed_and_drops_the_old_vector(documents, vectors):
    project = new_project(documents, "One", "# A\nboat\n# B\ninvoice")
    embedder = CountingEmbedder()
    search = SectionSearch(documents, embedder, vectors)

    async def run():
        await search.search(project, "boat", 2)
        documents.save(project, "a.md", 0, split_sections("# A\nboat\n# B\ncrane", 4_000))
        embedder.embedded.clear()
        return await search.search(project, "crane", 5)

    found = asyncio.run(run())
    assert embedder.embedded == ["B\n\ncrane", "crane"]
    assert [section.text for section in found] == ["crane", "boat"]


def test_deleting_a_project_removes_its_vectors(documents):
    qdrant = memory_qdrant()
    first, second = (new_project(documents, name, "# A\nboat") for name in ("One", "Two"))
    search = SectionSearch(documents, CountingEmbedder(), qdrant)

    async def run():
        await search.search(first, "boat", 1)
        await search.search(second, "boat", 1)
        await qdrant.forget_project(first)
        return [
            len(await qdrant.without_vector(CountingEmbedder.model, id_, documents.sections(id_)))
            for id_ in (first, second)
        ]

    assert asyncio.run(run()) == [1, 0]


def test_search_uses_words_when_the_vector_database_is_down(documents, settings):
    project = new_project(documents, "One", "# A\nboat\n# B\ninvoice")
    down = QdrantVectors(AsyncQdrantClient("http://127.0.0.1:9", check_compatibility=False, timeout=1))
    search = SectionSearch(documents, CountingEmbedder(), down)
    assert [s.heading for s in asyncio.run(search.search(project, "invoice", 3))] == ["B"]


def test_a_project_is_kept_if_its_vectors_cannot_be_deleted(settings):
    settings.qdrant_url = "http://127.0.0.1:9"
    client = TestClient(create_app(settings, ScriptedModel()), base_url="http://localhost")
    project = client.post("/api/projects", json={"name": "One"}).json()
    response = client.delete(f"/api/projects/{project['id']}")
    assert response.status_code == 502 and "vector database" in response.json()["detail"]
    assert len(client.get("/api/projects").json()) == 1


def test_questions_use_the_reranked_order(documents):
    project = new_project(documents, "One", "# A\nboat boat\n# B\nboat")

    class Reversed(Reranker):
        async def order(self, question, texts):
            return list(reversed(range(len(texts))))

    search = SectionSearch(documents, None, reranker=Reversed(Path()))
    plain = [s.id for s in asyncio.run(search.search(project, "boat", 2))]
    assert [s.id for s in asyncio.run(search.search_for_answer(project, "boat", 2))] == plain[::-1]


def test_a_missing_reranker_keeps_the_order(monkeypatch, tmp_path):
    def fail(*_, **__):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr("planwright.retrieval.reranker.TextCrossEncoder", fail)
    assert asyncio.run(Reranker(tmp_path).order("q", ["a", "b", "c"])) == [0, 1, 2]


def test_ask_moves_to_the_next_model_and_counts_tokens():
    class Broken(GenericFakeChatModel):
        async def _astream(self, *_, **__):
            raise RuntimeError("down")
            yield

    tokens = {"input_tokens": 7, "output_tokens": 3, "total_tokens": 10}

    class Working(GenericFakeChatModel):
        async def _astream(self, *_, **__):
            yield ChatGenerationChunk(message=AIMessageChunk("Ten days "))
            yield ChatGenerationChunk(message=AIMessageChunk("[1].", usage_metadata=tokens))

    models = {"reader": [Broken(messages=iter([])), Working(messages=iter([]))], "planner": []}
    model, usage = LangChainModel(models, 1, 5, str), Usage()

    async def run():
        messages = [ChangeMessage(role="user", content="How long?")]
        return "".join([text async for text in model.stream("", messages, usage)])

    assert asyncio.run(run()) == "Ten days [1]."
    assert (usage.input_tokens, usage.output_tokens) == (7, 3)


def test_every_test_question_points_at_one_real_passage():
    documents = [path.read_text() for path in (EVALS / "docs").glob("*.md")]
    questions = json.loads((EVALS / "questions.json").read_text())
    passages = [question["passage"] for question in questions if question["passage"]]
    assert len(questions) >= 50 and len(passages) < len(questions)
    assert [p for p in passages if sum(text.count(p) for text in documents) != 1] == []
