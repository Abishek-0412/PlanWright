import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable

from planwright.core.errors import ModelError
from planwright.domain import Section


def split_batches(sections: list[Section], max_chars: int) -> list[list[Section]]:
    batches: list[list[Section]] = []
    size = 0
    for section in sections:
        if not batches or size + len(section.text) > max_chars:
            batches.append([])
            size = 0
        batches[-1].append(section)
        size += len(section.text)
    return batches


async def run_batches[T](
    batches: list[list[Section]], call: Callable[[list[Section]], Awaitable[T]]
) -> AsyncIterator[tuple[list[Section], T | ModelError]]:
    """Run every batch, yielding each as it finishes. One failed batch does not stop the others."""

    async def attempt(batch: list[Section]) -> tuple[list[Section], T | ModelError]:
        try:
            return batch, await call(batch)
        except ModelError as error:
            return batch, error

    tasks = [asyncio.create_task(attempt(batch)) for batch in batches]
    try:
        for finished in asyncio.as_completed(tasks):
            yield await finished
    finally:
        for task in tasks:
            task.cancel()
