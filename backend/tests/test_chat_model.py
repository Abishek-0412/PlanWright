import asyncio

import pytest

from planwright.llm import chat_model


class ApiError(Exception):
    def __init__(self, status_code):
        self.status_code = status_code


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(chat_model, "_RATE_LIMIT_WAITS_SECONDS", (0, 0))


def first_answer(behaviours):
    """Each model has a list of what its calls do: a status to fail with, "stall" or an answer."""
    remaining = {name: list(steps) for name, steps in behaviours.items()}

    async def call(name):
        step = remaining[name].pop(0)
        if step == "stall":
            await asyncio.sleep(5)
        if isinstance(step, int):
            raise ApiError(step)
        return step

    return asyncio.run(chat_model._first_answer(list(behaviours), call, 0.02))


@pytest.mark.parametrize("problem", [429, 503, "stall"])
def test_the_next_model_answers_when_one_fails_or_stalls(problem):
    assert first_answer({"a": [problem], "b": ["done"]}) == "done"


def test_busy_models_are_tried_again():
    assert first_answer({"a": [429, 429, "done"]}) == "done"


@pytest.mark.parametrize("statuses", [[429, 429, 429], [402]])
def test_lasting_failures_are_raised(statuses):
    with pytest.raises(ApiError):
        first_answer({"a": statuses})


def test_a_busy_model_is_the_reported_reason_even_if_a_later_one_fails_differently():
    with pytest.raises(ApiError) as failure:
        first_answer({"a": [429, 429, 429], "b": [400, 400, 400]})
    assert failure.value.status_code == 429
