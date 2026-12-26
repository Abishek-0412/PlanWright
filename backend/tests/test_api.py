import pytest

from planwright.core.config import Settings
from planwright.core.errors import ModelError
from planwright.domain import ScanBatch, Verdict
from planwright.main import create_app
from planwright.sample.script import REQUEST, ScriptedModel


def upload(client, project_id, name, text):
    return client.post(f"/api/projects/{project_id}/documents", files={"file": (name, text.encode())})


@pytest.fixture
def project_id(client):
    return client.post("/api/projects", json={"name": "Shop"}).json()["id"]


@pytest.fixture
def library(client):
    """The sample project's documents with a new, empty change."""
    project = client.post("/api/projects/sample").json()
    change = client.post(f"/api/projects/{project['id']}/changes").json()
    return project["id"], change["id"]


def test_upload_replaces_a_document_with_the_same_name(client, project_id, run_job):
    upload(client, project_id, "spec.md", "# A\nalpha\n# B\nbeta")
    run_job(f"/api/projects/{project_id}/map")
    upload(client, project_id, "spec.md", "# A\nalpha\n# B\nchanged")
    documents = client.get(f"/api/projects/{project_id}/documents").json()
    sections = client.get(f"/api/projects/{project_id}/sections").json()
    assert [d["section_count"] for d in documents] == [2]
    assert [bool(s["summary"]) for s in sections] == [True, False], "only the edited section is read again"


def test_rejected_input(client, project_id):
    assert upload(client, project_id, "a.exe", "x").status_code == 422
    assert upload(client, 999, "a.md", "x").status_code == 404
    assert client.post("/api/projects", json={"name": " shop "}).status_code == 409
    assert client.post("/api/projects", json={"name": "  "}).status_code == 422
    assert client.get("/api/projects", headers={"host": "evil.example"}).status_code == 400


def test_chat_cites_sections_of_this_project_only(client, project_id, run_job, library):
    upload(client, project_id, "other.md", "# Loans\nloan rules of another product")
    body = {"messages": [{"role": "user", "content": "How long is a loan?"}]}
    events = run_job(f"/api/projects/{library[0]}/chat", body)
    assert events[0]["type"] == "sources"
    assert any(source["heading"].endswith("Borrowing") for source in events[0]["sources"])
    assert "other.md" not in {source["document"] for source in events[0]["sources"]}
    assert events[-1]["type"] == "usage" and events[-1]["seconds"] >= 0


def test_question_syntax_cannot_break_search(client, library, run_job):
    body = {"messages": [{"role": "user", "content": 'loan" OR * NEAR( ^ -- '}]}
    assert run_job(f"/api/projects/{library[0]}/chat", body)[0]["type"] == "sources"


def test_change_goes_from_request_to_prompt(client, library, run_job):
    project_id, change_id = library
    section_count = len(client.get(f"/api/projects/{project_id}/sections").json())
    events = run_job(f"/api/changes/{change_id}/run", {"message": REQUEST})
    scans = [e for e in events if e["type"] == "progress" and e["stage"] == "scan"]
    assert scans[-1]["done"] == scans[-1]["total"] == section_count
    change = client.get(f"/api/changes/{change_id}").json()
    assert change["status"] == "needs_answers"
    assert change["prompt"] is None
    assert change["state"]["coverage"]["unchecked_ids"] == []

    run_job(f"/api/changes/{change_id}/run", {"answers": {"q1": "Once"}})
    change = client.get(f"/api/changes/{change_id}").json()
    assert change["status"] == "planned"
    assert change["state"]["answers"]["q3"] == "The current due date", "skipped questions use the suggestion"
    assert "one renewal" in change["state"]["plan"]["summary"]
    for expected in ["# Let members renew loans", "- [ ]", "api-and-data.md:", "Once", "<!doctype html>"]:
        assert expected in change["prompt"]
    assert [m["role"] for m in change["messages"]] == ["user", "assistant", "user", "assistant"]


def test_revision_is_recorded_as_a_decision(client, library, run_job):
    _, change_id = library
    run_job(f"/api/changes/{change_id}/run", {"message": REQUEST})
    run_job(f"/api/changes/{change_id}/run", {"answers": {}})
    run_job(f"/api/changes/{change_id}/run", {"message": "Skip the reminder work"})
    change = client.get(f"/api/changes/{change_id}").json()
    assert change["state"]["revisions"] == ["Skip the reminder work"]
    assert "- Skip the reminder work" in change["prompt"]


def test_running_without_a_request_or_documents(client, project_id, run_job):
    change_id = client.post(f"/api/projects/{project_id}/changes").json()["id"]
    assert run_job(f"/api/changes/{change_id}/run")[-1]["type"] == "error"
    events = run_job(f"/api/changes/{change_id}/run", {"message": "Add refunds"})
    assert "Add at least one document" in events[-1]["message"]


class FlakyModel(ScriptedModel):
    """Never manages to scan "Part 2", skips one section the first time, and fails its first analysis."""

    def __init__(self):
        self.calls = 0
        self.has_skipped = False
        self.has_failed = False

    async def fill(self, role, schema, system, prompt, usage):
        self.calls += 1
        if schema in (ScanBatch, Verdict):
            if "Part 2" in prompt:
                raise ModelError("scan failed")
            reply = await super().fill(role, schema, system, prompt, usage)
            if schema is ScanBatch and not self.has_skipped:
                self.has_skipped = True
                reply.verdicts.pop()
            return reply
        if not self.has_failed:
            self.has_failed = True
            raise ModelError("analysis failed")
        return await super().fill(role, schema, system, prompt, usage)


def test_only_sections_that_fail_twice_are_unchecked_and_a_stopped_run_continues(client, library, run_job):
    project_id, change_id = library
    context = client.app.state.context
    context.settings.model_provider = "openrouter"  # Uses batches of several sections.
    context.model = FlakyModel()
    text = "\n".join(f"# Part {n}\n{'words ' * 1200}" for n in range(4))
    upload(client, project_id, "aaa.md", text)

    events = run_job(f"/api/changes/{change_id}/run", {"message": REQUEST})
    assert events[-1] == {"type": "error", "message": "analysis failed"}
    sections = {s["id"]: s for s in client.get(f"/api/projects/{project_id}/sections").json()}
    coverage = client.get(f"/api/changes/{change_id}").json()["state"]["coverage"]
    unchecked = {sections[section_id]["heading"] for section_id in coverage["unchecked_ids"]}
    assert unchecked == {"Part 2"}

    events = run_job(f"/api/changes/{change_id}/run")
    assert not [e for e in events if e.get("stage") == "scan"], "finished stages are not repeated"
    assert client.get(f"/api/changes/{change_id}").json()["status"] == "needs_answers"


def test_same_change_cannot_run_twice_at_once(client, library):
    client.app.state.context.running.add(f"change:{library[1]}")
    assert client.post(f"/api/changes/{library[1]}/run", json={}).status_code == 409


def test_missing_key_is_explained(tmp_path):
    from fastapi.testclient import TestClient

    settings = Settings(_env_file=None, data_dir=tmp_path, model_provider="openrouter", openrouter_api_key="")
    client = TestClient(create_app(settings), base_url="http://localhost")
    assert "OPENROUTER_API_KEY" in client.get("/api/status").json()["problem"]
    project = client.post("/api/projects", json={"name": "A"}).json()
    assert client.post(f"/api/projects/{project['id']}/map").status_code == 503


def test_deleting_a_project_removes_everything(client, library):
    project_id, change_id = library
    assert client.delete(f"/api/projects/{project_id}").status_code == 204
    assert client.get(f"/api/changes/{change_id}").status_code == 404
    assert client.get(f"/api/projects/{project_id}/sections").json() == []
