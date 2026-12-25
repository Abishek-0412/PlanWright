import logging
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse

from planwright.core.errors import ConflictError, PlanwrightError
from planwright.services.events import ErrorEvent, JobEvent

logger = logging.getLogger(__name__)


def stream_job(events: AsyncIterator[JobEvent], running: set[str], job: str) -> StreamingResponse:
    """Send events as newline-delimited JSON. A failure becomes the last event."""
    if job in running:
        raise ConflictError("This is already running. Wait for it to finish.")
    running.add(job)

    async def lines() -> AsyncIterator[str]:
        try:
            async for event in events:
                yield event.model_dump_json() + "\n"
        except PlanwrightError as error:
            yield ErrorEvent(message=str(error)).model_dump_json() + "\n"
        except Exception:
            logger.exception("Job %s failed", job)
            yield ErrorEvent(message="Something went wrong. Run it again.").model_dump_json() + "\n"
        finally:
            running.discard(job)

    return StreamingResponse(lines(), media_type="application/x-ndjson")
