import json

import pytest
from fastapi.testclient import TestClient

from planwright.core.config import Settings
from planwright.main import create_app
from planwright.sample.script import ScriptedModel


@pytest.fixture
def settings(tmp_path):
    return Settings(_env_file=None, data_dir=tmp_path, frontend_dist=tmp_path / "none")


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings, ScriptedModel()), base_url="http://localhost") as test_client:
        yield test_client


@pytest.fixture
def run_job(client):
    """POST to a streaming endpoint and return its events."""

    def run(path: str, body: dict | None = None) -> list[dict]:
        response = client.post(path, json=body or {})
        assert response.status_code == 200, response.text
        return [json.loads(line) for line in response.text.splitlines()]

    return run
