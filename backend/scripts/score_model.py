"""Score the configured model on the sample change, whose right answers are known.

Run it before switching models:  uv run python scripts/score_model.py
"""

import asyncio
import tempfile
import time
from pathlib import Path

from planwright.core.config import Settings
from planwright.db.connection import connect
from planwright.db.migrations import migrate
from planwright.ingestion.sections import split_sections
from planwright.llm.providers import build_judge, build_models
from planwright.repositories.changes import ChangeRepository
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.search import SectionSearch
from planwright.sample.script import EXPECTED_IMPACT, REQUEST
from planwright.services.planner import PlannerService

DOCS = Path(__file__).parents[1] / "src/planwright/sample/docs"


async def score(db_path: Path) -> None:
    settings = Settings()
    model, embedder = build_models(settings)
    migrate(db_path)
    connection = connect(db_path)
    projects = ProjectRepository(connection)
    documents, changes = DocumentRepository(connection), ChangeRepository(connection)
    project = projects.create("Score")
    for path in sorted(DOCS.glob("*.md")):
        documents.save(project.id, path.name, 0, split_sections(path.read_text(), settings.section_max_chars))
    limits = settings.limits
    search = SectionSearch(documents, embedder)
    planner = PlannerService(
        projects,
        changes,
        documents,
        search,
        model,
        limits.batch_max_chars,
        limits.analysis_max_chars,
        limits.code_max_chars,
        build_judge(settings),
    )
    change_id = changes.create(project.id).id

    started = time.monotonic()
    async for _ in planner.run(change_id, REQUEST, None):
        pass
    state = changes.get(change_id).state
    if state.status == "needs_answers":
        async for _ in planner.run(change_id, None, {}):
            pass
        state = changes.get(change_id).state
    seconds = time.monotonic() - started

    names = {section.id: section.heading.split(" > ")[-1] for section in documents.sections(project.id)}
    found = {names[impact.section_id]: impact.level for impact in state.coverage.affected}
    direct = {name for name, (level, _) in EXPECTED_IMPACT.items() if level == "direct"}
    # The planted conflict: the spec says 21 days, the table defaults to 14.
    has_conflict = any("21" in c.description and "14" in c.description for c in state.analysis.conflicts)

    print(f"Model               {settings.reader_model} / {settings.planner_model}, {seconds:.0f}s")
    print(f"Affected found      {len(found.keys() & EXPECTED_IMPACT.keys())} of {len(EXPECTED_IMPACT)}")
    print(f"Marked must change  {sum(found.get(name) == 'direct' for name in direct)} of {len(direct)}")
    print(f"False alarms        {len(found.keys() - EXPECTED_IMPACT.keys())}")
    print(f"Sections skipped    {len(state.coverage.unchecked_ids)}")
    print(f"Planted conflict    {'found' if has_conflict else 'missed'}")
    print(f"Questions           {[question.question for question in state.analysis.questions]}")
    print(f"Tasks               {[task.title for task in state.plan.tasks]}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(score(Path(folder) / "score.db"))
