import subprocess

import pytest

from planwright.core.errors import UnreadableFileError
from planwright.db.connection import connect
from planwright.db.migrations import MIGRATIONS_DIR, migrate
from planwright.domain import BuildPlan, PlanTask
from planwright.ingestion.codebase import Codebase
from planwright.sample.script import REQUEST, ScriptedModel

FILES = {
    "db/schema.sql": "CREATE TABLE loans (id int);\ncreate table if not exists sync_mutations (id int);",
    "api/src/routes/loans.ts": 'export function listLoans() {}\napp.get("/api/me/loans", listLoans)',
    "web/src/LoansPage.tsx": "export const LoansPage = () => null",
    "web/src/index.ts": "",
    "api/src/index.ts": "",
    "README.md": "The reminder job runs daily.",
    ".env": "TOKEN=hidden-value",
    ".env.example": "TOKEN=",
    "certs/server.pem": "hidden-value",
    "node_modules/lib/index.js": "export const reminderJob = 1",
    "ignored/notes.py": "def reminder_job(): ...",
}


@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "shop"
    for path, text in FILES.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    (tmp_path / "outside.py").write_text("hidden = 1")
    (root / "link.py").symlink_to(tmp_path / "outside.py")
    return root


@pytest.mark.parametrize("uses_git", [True, False])
def test_secrets_links_and_ignored_files_are_never_read(folder, uses_git):
    if uses_git:
        subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
        (folder / ".gitignore").write_text("ignored/\n")
    codebase = Codebase.read(str(folder))
    assert {"db/schema.sql", ".env.example"} <= codebase.paths
    assert not codebase.paths & {".env", "certs/server.pem", "node_modules/lib/index.js", "link.py"}
    assert ("ignored/notes.py" in codebase.paths) is not uses_git
    assert not any("hidden" in file.text for file in codebase.files)


def test_names_and_evidence_come_from_the_code(folder):
    codebase = Codebase.read(str(folder))
    names = {file.path: file.names for file in codebase.files}
    assert names["db/schema.sql"] == ["loans", "sync_mutations"]
    assert set(names["api/src/routes/loans.ts"]) == {"get /api/me/loans", "listLoans"}
    assert codebase.find("syncMutation", 3) == []
    assert codebase.find("sync mutation", 3) == ["db/schema.sql"]
    assert codebase.find("loans page", 3) == ["web/src/LoansPage.tsx"]
    assert "README.md" not in codebase.find("reminder job", 3), "documents are not proof of code"
    assert "more files not listed" in codebase.describe("loans", 60)


@pytest.mark.parametrize("path", ["relative/folder", "/", "~", "/no/such/folder"])
def test_unsuitable_folders_are_refused(path):
    with pytest.raises(UnreadableFileError):
        Codebase.read(path)


class CodeAwareModel(ScriptedModel):
    """Plans with one path in the wrong folder, one invented path and one new file."""

    async def fill(self, role, schema, system, prompt, usage):
        reply = await super().fill(role, schema, system, prompt, usage)
        if schema is BuildPlan:
            first: PlanTask = reply.tasks[0]
            first.details.append("Edit src/loans.ts and lib/magic/renew.ts")
            first.files = [
                {"path": "src/loans.ts", "is_new": False},
                {"path": "db/renewals.sql", "is_new": True},
                {"path": "./db/schema.sql", "is_new": True},
                {"path": "lib/magic/renew.ts", "is_new": False},
            ]
            return BuildPlan.model_validate(reply.model_dump(warnings=False))
        return reply


def test_plan_reports_missing_parts_and_uses_real_paths(client, run_job, folder):
    client.app.state.context.model = CodeAwareModel()
    project_id = client.post("/api/projects/sample").json()["id"]
    connected = client.put(f"/api/projects/{project_id}/code", json={"path": f"{folder}/"}).json()
    assert connected["path"] == str(folder)
    change_id = client.post(f"/api/projects/{project_id}/changes").json()["id"]
    (folder / "ignored/notes.py").unlink()

    run_job(f"/api/changes/{change_id}/run", {"message": REQUEST})
    state = client.get(f"/api/changes/{change_id}").json()["state"]
    parts = {part["name"]: part for part in state["code"]["parts"] if part["section_id"] is None}
    assert {name: bool(part["files"]) for name, part in parts.items()} == {
        "Loans": True,
        "Desk screen": False,
    }, "the reminder job is not repeated, because its section is already listed"
    unbuilt = {part["name"]: part["search_terms"] for part in state["code"]["parts"] if part["section_id"]}
    assert "due_on" in next(names for heading, names in unbuilt.items() if "Loans table" in heading), (
        "found by comparing names, without a model"
    )
    assert parts["Desk screen"]["search_terms"] == ["desk"], "invented names are ignored"
    assert "Reminder job" in state["analysis"]["questions"][0]["question"]

    run_job(f"/api/changes/{change_id}/run", {"answers": {}})
    change = client.get(f"/api/changes/{change_id}").json()
    task = change["state"]["plan"]["tasks"][0]
    assert task["files"] == [
        {"path": "api/src/routes/loans.ts", "is_new": False},
        {"path": "db/renewals.sql", "is_new": True},
        {"path": "db/schema.sql", "is_new": False},
    ]
    assert "Edit api/src/routes/loans.ts and lib/magic/renew.ts" in task["details"]
    assert change["state"]["code"]["unsettled_paths"] == ["lib/magic/renew.ts"]
    for expected in [
        "but not found in the code",
        "> Reminder job",
        "confirm\n\n- lib/magic",
        "`db/renewals.sql` (new)",
    ]:
        assert expected in change["prompt"]


def test_folder_can_be_disconnected_and_a_moved_folder_is_explained(client, run_job, folder):
    project_id = client.post("/api/projects/sample").json()["id"]
    url = f"/api/projects/{project_id}/code"
    assert client.get(url).json() is None
    client.put(url, json={"path": str(folder)})
    folder.rename(folder.with_name("moved"))
    assert client.get(url).status_code == 422
    change_id = client.post(f"/api/projects/{project_id}/changes").json()["id"]
    assert "no folder" in run_job(f"/api/changes/{change_id}/run", {"message": REQUEST})[-1]["message"]
    assert client.delete(url).status_code == 204
    assert client.get(url).json() is None


def test_databases_from_the_first_version_are_upgraded(tmp_path):
    path = tmp_path / "old.db"
    old = connect(path)
    old.executescript((MIGRATIONS_DIR / "0001_initial.sql").read_text() + "PRAGMA user_version = 1;")
    old.execute("INSERT INTO projects (name) VALUES ('Kept')")
    old.commit()
    old.close()
    assert migrate(path) == 2
    assert tuple(connect(path).execute("SELECT name, code_path FROM projects").fetchone()) == ("Kept", None)
