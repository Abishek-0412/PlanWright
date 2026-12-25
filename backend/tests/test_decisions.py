import asyncio
import json

import httpx
import pytest

from planwright.core.config import Settings
from planwright.core.errors import ModelError
from planwright.domain import Section
from planwright.llm.decisions import DecisionJudge

SECTIONS = [
    Section(id=n, document_id=1, document="a.md", heading=f"H{n}", line_start=1, line_end=1, text="text")
    for n in (7, 8)
]


def judge_with(handler):
    judge = DecisionJudge(
        Settings(_env_file=None, openrouter_api_key="k"), ["down", "up"], httpx.MockTransport(handler)
    )
    return asyncio.run(judge.judge("Add renewals", SECTIONS))


def test_falls_back_to_the_next_model_and_flags_unlikely_sections_only_above_the_threshold():
    def reply(request):
        if json.loads(request.content)["model"] == "down":
            return httpx.Response(400, json={"error": {"message": "DEGRADED"}})
        return httpx.Response(
            200,
            json={
                "answers": {
                    "7": {"probabilities": {"none": 0.6, "indirect": 0.1, "direct": 0.3}},
                    "8": {"probabilities": {"none": 0.97, "indirect": 0.02, "direct": 0.01}},
                }
            },
        )

    verdicts = judge_with(reply)
    assert {section_id: verdict.level for section_id, verdict in verdicts.items()} == {7: "direct", 8: "none"}


def test_all_models_down():
    with pytest.raises(ModelError):
        judge_with(lambda _: httpx.Response(503))
