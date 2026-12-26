import logging
import time
from collections.abc import AsyncIterator

from planwright.domain import ChangeMessage, SourceSnapshot, Usage
from planwright.llm.ports import LanguageModel
from planwright.repositories.documents import DocumentRepository
from planwright.retrieval.search import SectionSearch
from planwright.services import prompts
from planwright.services.events import JobEvent, SourcesEvent, TextEvent, UsageEvent

logger = logging.getLogger(__name__)
_SECTIONS_PER_ANSWER = 6
_HISTORY_LENGTH = 8


class AnsweringService:
    def __init__(self, documents: DocumentRepository, search: SectionSearch, model: LanguageModel):
        self._documents = documents
        self._search = search
        self._model = model

    async def answer(self, project_id: int, messages: list[ChangeMessage]) -> AsyncIterator[JobEvent]:
        started = time.monotonic()
        # The previous question is included so a follow-up like "and for admins?" finds the topic.
        questions = [message.content for message in messages if message.role == "user"][-2:]
        sections = await self._search.search_for_answer(
            project_id, "\n".join(questions), _SECTIONS_PER_ANSWER
        )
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
        usage = Usage()
        async for delta in self._model.stream(system, messages[-_HISTORY_LENGTH:], usage):
            yield TextEvent(delta=delta)
        seconds = round(time.monotonic() - started, 1)
        logger.info(
            "Answered in %ss with %s input and %s output tokens",
            seconds,
            usage.input_tokens,
            usage.output_tokens,
        )
        yield UsageEvent(seconds=seconds, **usage.model_dump())
