from collections.abc import AsyncIterator

from planwright.core.errors import ModelError
from planwright.domain import MapBatch, Section, SectionNote, Usage
from planwright.llm.ports import LanguageModel
from planwright.repositories.documents import DocumentRepository
from planwright.services import prompts
from planwright.services.batching import run_batches, split_batches
from planwright.services.events import ProgressEvent


class MappingService:
    """Reads sections that have no note yet and records what each one defines."""

    def __init__(self, documents: DocumentRepository, model: LanguageModel, batch_max_chars: int):
        self._documents = documents
        self._model = model
        self._batch_max_chars = batch_max_chars

    async def run(self, project_id: int) -> AsyncIterator[ProgressEvent]:
        sections = self._documents.sections(project_id)
        waiting = [section for section in sections if section.note is None]
        done = len(sections) - len(waiting)
        yield ProgressEvent(stage="map", done=done, total=len(sections))

        failures: list[ModelError] = []
        batches = split_batches(waiting, self._batch_max_chars)
        async for _, outcome in run_batches(batches, self._read):
            if isinstance(outcome, ModelError):
                failures.append(outcome)
                continue
            self._documents.save_notes(outcome)
            done += len(outcome)
            yield ProgressEvent(stage="map", done=done, total=len(sections), checked_ids=list(outcome))
        if failures and len(failures) == len(batches):
            raise failures[-1]

    async def _read(self, batch: list[Section]) -> dict[int, SectionNote]:
        reply = await self._model.fill(
            "reader", MapBatch, prompts.MAP, prompts.render_sections(batch), Usage()
        )
        known_ids = {section.id for section in batch}
        return {
            entry.section_id: SectionNote(summary=entry.summary, items=entry.items)
            for entry in reply.sections
            if entry.section_id in known_ids
        }
