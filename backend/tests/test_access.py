import time

import pytest
from fastapi.testclient import TestClient

from planwright.api.access import COOKIE, SESSION_SECONDS
from planwright.core.config import Settings
from planwright.main import create_app
from planwright.sample.script import ScriptedModel

HOST = "planwright.example.com"
PASSWORD = "a-long-test-password"


@pytest.fixture
def hosted(tmp_path):
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("home page")
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path,
        frontend_dist=tmp_path / "dist",
        public_host=HOST,
        password=PASSWORD,
    )
    return TestClient(create_app(settings, ScriptedModel()), base_url=f"https://{HOST}")


def test_home_page_is_public(hosted):
    assert hosted.get("/").text == "home page"


def sign_in(client, password=PASSWORD):
    return client.post("/api/session", json={"password": password})


def test_api_refuses_visitors_without_a_browser_popup(hosted):
    response = hosted.get("/api/projects")
    assert response.status_code == 401
    assert "www-authenticate" not in response.headers
    assert hosted.get("/api/session").json() == {"access": "signed_out"}


@pytest.mark.parametrize("password", ["", "wrong", "wröng"])
def test_a_wrong_password_does_not_sign_in(hosted, password):
    assert sign_in(hosted, password).status_code == 401
    assert hosted.get("/api/projects").status_code == 401


def test_the_password_signs_in_until_sign_out(hosted):
    response = sign_in(hosted, f" {PASSWORD}\n")
    cookie = response.headers["set-cookie"]
    assert all(part in cookie for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))
    assert PASSWORD not in cookie
    assert hosted.get("/api/session").json() == {"access": "signed_in"}
    assert hosted.get("/api/projects").status_code == 200
    assert hosted.delete("/api/session").status_code == 204
    assert hosted.get("/api/projects").status_code == 401


@pytest.mark.parametrize("token", ["", "x", "99999999999.", "99999999999.é", f"99999999999.{'0' * 64}"])
def test_a_made_up_session_is_refused(hosted, token):
    headers = {"Cookie": f"{COOKIE}={token}".encode()}
    assert hosted.get("/api/projects", headers=headers).status_code == 401


def test_sign_in_refuses_a_large_request(hosted):
    parts = iter([b'{"password": "', *[b"a" * 1_000] * 10, b'"}'])
    response = hosted.post("/api/session", content=parts, headers={"Content-Type": "application/json"})
    assert response.status_code == 413


def test_a_session_expires(hosted, monkeypatch):
    sign_in(hosted)
    later = time.time() + SESSION_SECONDS + 1
    monkeypatch.setattr("planwright.api.access.time.time", lambda: later)
    assert hosted.get("/api/session", headers={"Cookie": f"{COOKIE}={hosted.cookies[COOKIE]}"}).json() == {
        "access": "signed_out"
    }


def test_other_sites_cannot_use_a_session(hosted):
    sign_in(hosted)
    response = hosted.post("/api/projects/sample", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403


def test_a_copy_without_a_password_is_open(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, frontend_dist=tmp_path / "dist")
    client = TestClient(create_app(settings, ScriptedModel()), base_url="http://localhost")
    assert client.get("/api/session").json() == {"access": "open"}
    assert client.get("/api/projects").status_code == 200


def test_built_files_are_compressed_and_kept_by_the_browser(hosted, tmp_path):
    (tmp_path / "dist" / "assets").mkdir()
    (tmp_path / "dist" / "assets" / "app-1a2b.js").write_text("x" * 5000)
    script = hosted.get("/assets/app-1a2b.js")
    assert script.headers["content-encoding"] == "gzip"
    assert "immutable" in script.headers["cache-control"]
    assert hosted.get("/").headers["cache-control"] == "no-cache"


def test_other_host_names_are_refused(hosted):
    assert hosted.get("/", headers={"Host": "elsewhere.example.com"}).status_code == 400


def test_a_public_address_needs_a_password(tmp_path):
    with pytest.raises(ValueError, match="PLANWRIGHT_PASSWORD"):
        Settings(_env_file=None, data_dir=tmp_path, public_host=HOST, password="")
