"""Judges sections with OpenRouter's Decisions API: models that return probabilities instead of text."""

import logging

import httpx

from planwright.core.config import Settings
from planwright.core.errors import ModelError
from planwright.domain import Section, Verdict

logger = logging.getLogger(__name__)

# Healthy models answer in about three seconds, so a slow one is treated as down.
_TIMEOUT_SECONDS = 10
# These models lean towards "none", so a section counts as affected well below 50%.
_AFFECTED_FROM = 0.1
_CRITERIA = {
    "none": "Unrelated to the change, or only about the same product or topic.",
    "indirect": "States a specific rule, limit, permission, message or job that the change must respect "
    "or could break.",
    "direct": "Describes the exact table, endpoint, screen or rule that must be edited to make the change.",
}


class DecisionJudge:
    def __init__(
        self, settings: Settings, models: list[str], transport: httpx.AsyncBaseTransport | None = None
    ):
        self._models = models
        self._http = httpx.AsyncClient(
            base_url=settings.openrouter_base_url,
            headers={"Authorization": f"Bearer {settings.openrouter_api_key.get_secret_value()}"},
            timeout=_TIMEOUT_SECONDS,
            transport=transport,
        )

    async def judge(self, request: str, sections: list[Section]) -> dict[int, Verdict]:
        for model in self._models:
            try:
                response = await self._http.post("/decisions", json=_question(model, request, sections))
                response.raise_for_status()
                answers = response.json()["answers"]
                return {
                    section.id: _to_verdict(answers[str(section.id)]["probabilities"])
                    for section in sections
                    if str(section.id) in answers
                }
            except (httpx.HTTPError, KeyError, ValueError) as error:
                logger.warning("Decision model %s failed: %s", model, type(error).__name__)
        raise ModelError("No decision model is available right now.")


def _question(model: str, request: str, sections: list[Section]) -> dict:
    return {
        "model": model,
        "state": {
            "requested_change": request,
            "sections": {
                str(section.id): {"heading": section.heading, "text": section.text} for section in sections
            },
        },
        "questions": {
            str(section.id): {
                "type": "choice",
                "instructions": f"How does the requested change affect documentation section {section.id} "
                f'("{section.heading}")?',
                "criteria": _CRITERIA,
            }
            for section in sections
        },
    }


def _to_verdict(probabilities: dict[str, float]) -> Verdict:
    affected = 1 - probabilities["none"]
    if affected < _AFFECTED_FROM:
        return Verdict(level="none", reason="Unlikely to be affected.")
    level = "direct" if probabilities["direct"] >= probabilities["indirect"] else "indirect"
    return Verdict(level=level, reason=f"Rated {affected:.0%} likely to be affected.")
