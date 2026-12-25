from collections.abc import AsyncIterator

from planwright.domain import ChangeMessage, SourceSnapshot
from planwright.llm.ports import LanguageModel
from planwright.repositories.documents import DocumentRepository
from planwright.retrieval.search import SectionSearch
from planwright.services import prompts
from planwright.services.events import JobEvent, SourcesEvent, TextEvent

_SECTIONS_PER_ANSWER = 6
_HISTORY_LENGTH = 8


class AnsweringService:
    def __init__(self, documents: DocumentRepository, search: SectionSearch, model: LanguageModel):
        self._documents = documents
        self._search = search
        self._model = model

    async def answer(self, project_id: int, messages: list[ChangeMessage]) -> AsyncIterator[JobEvent]:
        # The previous question is included so a follow-up like "and for admins?" finds the topic.
        questions = [message.content for message in messages if message.role == "user"][-2:]
        sections = await self._search.search(project_id, "\n".join(questions), _SECTIONS_PER_ANSWER)
        if not sections:
            # A broad question such as "what is this?" shares no words with the text: start at the top.
            sections = self._documents.sections(project_id)[:_SECTIONS_PER_ANSWER]
        if not sections:
            yield TextEvent(delta="This project has no documents yet. Add one in Documents.")
            return
        # Sent in the order they are numbered for the model, so citation [2] is the second source.
        yield SourcesEvent(
            sources=[
                SourceSnapshot(**section.model_dump(include=set(SourceSnapshot.model_fields)))
                for section in sections
            ]
        )
        system = f"{prompts.ANSWER}\n\n{prompts.numbered_sections(sections)}"
        async for delta in self._model.stream(system, messages[-_HISTORY_LENGTH:]):
            yield TextEvent(delta=delta)
