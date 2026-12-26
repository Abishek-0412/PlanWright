"""LanguageModel and TextEmbedder on top of any LangChain chat model and embeddings."""

import asyncio
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

from langchain_core.embeddings import Embeddings
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ValidationError

from planwright.core.errors import ModelError
from planwright.domain import ChangeMessage, Usage
from planwright.llm.ports import ModelRole

logger = logging.getLogger(__name__)

ErrorExplainer = Callable[[Exception], str]
_SCHEMA_ATTEMPTS = 2
_RATE_LIMITED = 429
# Free hosted models are often full for a few seconds at a time.
_RATE_LIMIT_WAITS_SECONDS = (5, 15, 30)


def _to_model_error(error: Exception, explain: ErrorExplainer) -> ModelError:
    # The exception text can hold request details, so only its type is logged.
    logger.warning("Model call failed: %s", type(error).__name__)
    return ModelError(explain(error))


async def _first_answer[M, T](
    models: list[M], call: Callable[[M], Awaitable[T]], timeout_seconds: float
) -> T:
    """Try each model in turn. If all fail and any was only busy, wait and go round again."""
    for wait_seconds in (*_RATE_LIMIT_WAITS_SECONDS, None):
        errors: list[Exception] = []
        for model in models:
            try:
                # A stalled host can keep the connection open, which the HTTP client's timeout never catches.
                async with asyncio.timeout(timeout_seconds):
                    return await call(model)
            except Exception as error:
                logger.warning(
                    "Model %s of %s failed: %s", len(errors) + 1, len(models), type(error).__name__
                )
                errors.append(error)
        busy = next((error for error in errors if getattr(error, "status_code", None) == _RATE_LIMITED), None)
        if wait_seconds is None or not busy:
            break
        await asyncio.sleep(wait_seconds)
    raise busy or errors[-1]


class LangChainModel:
    def __init__(
        self,
        models: dict[ModelRole, list[BaseChatModel]],
        parallel_calls: int,
        timeout_seconds: float,
        explain: ErrorExplainer,
    ):
        self._models = models
        self._timeout_seconds = timeout_seconds
        self._slots = asyncio.Semaphore(parallel_calls)
        self._explain = explain

    async def fill[T: BaseModel](
        self, role: ModelRole, schema: type[T], system: str, prompt: str, usage: Usage
    ) -> T:
        messages = [SystemMessage(system), HumanMessage(prompt)]

        async def ask(model: BaseChatModel) -> dict:
            structured = model.with_structured_output(schema, method="json_schema", include_raw=True)
            result = await structured.ainvoke(messages)
            _add_usage(usage, result["raw"])
            if result["parsed"] is None:
                raise OutputParserException(f"The reply did not match {schema.__name__}")
            return result

        for _ in range(_SCHEMA_ATTEMPTS):
            async with self._slots:
                try:
                    result = await _first_answer(self._models[role], ask, self._timeout_seconds)
                    return result["parsed"]
                except (ValidationError, OutputParserException):
                    continue
                except Exception as error:
                    raise _to_model_error(error, self._explain) from error
        raise ModelError("The model's answer was incomplete twice. Run it again or choose another model.")

    async def write(self, role: ModelRole, system: str, prompt: str, usage: Usage) -> str:
        messages = [SystemMessage(system), HumanMessage(prompt)]
        async with self._slots:
            try:
                reply = await _first_answer(
                    self._models[role], lambda model: model.ainvoke(messages), self._timeout_seconds
                )
            except Exception as error:
                raise _to_model_error(error, self._explain) from error
        _add_usage(usage, reply)
        return str(reply.text)

    async def stream(self, system: str, messages: list[ChangeMessage], usage: Usage) -> AsyncIterator[str]:
        history: list[BaseMessage] = [
            HumanMessage(message.content) if message.role == "user" else AIMessage(message.content)
            for message in messages
        ]
        prompt = [SystemMessage(system), *history]

        async def begin(model: BaseChatModel) -> tuple[str, AsyncIterator[BaseMessage]]:
            chunks = aiter(model.astream(prompt))
            async for chunk in chunks:
                _add_usage(usage, chunk)
                if text := str(chunk.text):
                    return text, chunks
            raise ModelError("The model sent an empty answer. Try again.")

        try:
            # Another model can take over only until the first words have been shown.
            first_words, rest = await _first_answer(self._models["reader"], begin, self._timeout_seconds)
            yield first_words
            async for chunk in rest:
                _add_usage(usage, chunk)
                if text := str(chunk.text):
                    yield text
        except ModelError:
            raise
        except Exception as error:
            raise _to_model_error(error, self._explain) from error


class LangChainEmbedder:
    def __init__(self, model: str, client: Embeddings, explain: ErrorExplainer):
        self.model = model
        self._client = client
        self._explain = explain

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            return await self._client.aembed_documents(texts)
        except Exception as error:
            raise _to_model_error(error, self._explain) from error


def _add_usage(usage: Usage, message: BaseMessage) -> None:
    metadata = getattr(message, "usage_metadata", None) or {}
    usage.input_tokens += metadata.get("input_tokens", 0)
    usage.output_tokens += metadata.get("output_tokens", 0)
