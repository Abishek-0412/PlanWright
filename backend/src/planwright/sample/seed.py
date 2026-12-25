from pathlib import Path

from planwright.domain import Project
from planwright.ingestion.sections import split_sections
from planwright.repositories.changes import ChangeRepository
from planwright.repositories.documents import DocumentRepository
from planwright.repositories.projects import ProjectRepository
from planwright.retrieval.search import SectionSearch
from planwright.sample.script import REQUEST, ScriptedModel
from planwright.services.mapping import MappingService
from planwright.services.planner import PlannerService

SAMPLE_NAME = "Corner Library (sample)"
_MAX_CHARS = 100_000


async def create_sample(
    projects: ProjectRepository, documents: DocumentRepository, changes: ChangeRepository
) -> Project:
    """A finished example, produced by the real pipeline with hand-written model replies."""
    project = projects.create(SAMPLE_NAME, is_sample=True)
    for path in sorted(Path(__file__).with_name("docs").glob("*.md")):
        text = path.read_text()
        documents.save(project.id, path.name, len(text.encode()), split_sections(text, _MAX_CHARS))

    model = ScriptedModel()
    async for _ in MappingService(documents, model, _MAX_CHARS).run(project.id):
        pass
    planner = PlannerService(
        projects,
        changes,
        documents,
        SectionSearch(documents, None),
        model,
        _MAX_CHARS,
        _MAX_CHARS,
        _MAX_CHARS,
    )
    change = changes.create(project.id)
    async for _ in planner.run(change.id, REQUEST, None):
        pass
    async for _ in planner.run(change.id, None, {}):
        pass
    return project
