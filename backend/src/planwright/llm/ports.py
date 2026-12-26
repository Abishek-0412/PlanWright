from collections.abc import AsyncIterator
from typing import Literal, Protocol

from pydantic import BaseModel

from planwright.domain import ChangeMessage, Section, Usage, Verdict

# reader: cheap and fast, reads every section. planner: stronger, called a few times per change.
ModelRole = Literal["reader", "planner"]


class LanguageModel(Protocol):
    async def fill[T: BaseModel](
        self, role: ModelRole, schema: type[T], system: str, prompt: str, usage: Usage
    ) -> T: ...

    async def write(self, role: ModelRole, system: str, prompt: str, usage: Usage) -> str: ...

    def stream(self, system: str, messages: list[ChangeMessage], usage: Usage) -> AsyncIterator[str]: ...


class SectionJudge(Protocol):
    async def judge(self, request: str, sections: list[Section]) -> dict[int, Verdict]: ...


class TextEmbedder(Protocol):
    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]: ...
