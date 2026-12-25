import pytest
from fastapi.testclient import TestClient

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


@pytest.mark.parametrize("auth", [None, ("me", ""), ("me", "wrong")])
def test_api_refuses_a_missing_or_wrong_password(hosted, auth):
    response = hosted.get("/api/projects", auth=auth)
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


def test_api_refuses_a_malformed_header(hosted):
    assert hosted.get("/api/projects", headers={"Authorization": "Basic %%%"}).status_code == 401


def test_api_accepts_the_password(hosted):
    assert hosted.get("/api/projects", auth=("me", PASSWORD)).status_code == 200


def test_other_sites_cannot_use_a_remembered_password(hosted):
    response = hosted.post(
        "/api/projects/sample", auth=("me", PASSWORD), headers={"Sec-Fetch-Site": "cross-site"}
    )
    assert response.status_code == 403


def test_other_host_names_are_refused(hosted):
    assert hosted.get("/", headers={"Host": "elsewhere.example.com"}).status_code == 400


@pytest.mark.parametrize("password", ["", "short"])
def test_a_public_address_needs_a_long_password(tmp_path, password):
    with pytest.raises(ValueError, match="PLANWRIGHT_PASSWORD"):
        Settings(_env_file=None, data_dir=tmp_path, public_host=HOST, password=password)
