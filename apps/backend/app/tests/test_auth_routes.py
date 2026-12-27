import uuid
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.dependencies import get_http_client
from app.config import get_settings
from app.core.security import create_session_token
from app.db import get_db
from app.main import app
from app.models import User, UserInstallation


def github_ok(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/login/oauth/access_token":
        return httpx.Response(200, json={"access_token": "gho_fake"})
    if request.url.path == "/user":
        return httpx.Response(200, json={"id": 555, "login": "octocat", "email": None})
    if request.url.path == "/user/installations":
        return httpx.Response(
            200,
            json={
                "total_count": 1,
                "installations": [{"id": 777, "account": {"login": "octocat"}}],
            },
        )
    return httpx.Response(404)


def github_bad_code(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"error": "bad_verification_code"})


def override_github(handler) -> None:
    def _client():
        yield httpx.Client(transport=httpx.MockTransport(handler))

    app.dependency_overrides[get_http_client] = _client


@pytest.fixture
def client(db_session):
    def _db():
        yield db_session  # route writes share the test's rolled-back transaction

    app.dependency_overrides[get_db] = _db
    override_github(github_ok)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def start_login(client: TestClient) -> str:
    """Hit /auth/github and return the state GitHub would echo back."""
    response = client.get("/auth/github", follow_redirects=False)
    return parse_qs(urlparse(response.headers["location"]).query)["state"][0]


def complete_login(client: TestClient) -> httpx.Response:
    state = start_login(client)
    return client.get(
        "/auth/github/callback",
        params={"code": "abc", "state": state},
        follow_redirects=False,
    )


# /auth/github
def test_login_redirects_to_github_and_sets_state_cookie(client):
    response = client.get("/auth/github", follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["location"].startswith(
        "https://github.com/login/oauth/authorize"
    )
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "oauth_state" in client.cookies


# callback: state checks
def test_callback_rejects_mismatched_state(client):
    start_login(client)
    response = client.get(
        "/auth/github/callback",
        params={"code": "abc", "state": "forged"},
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_callback_rejects_missing_state_cookie(client):
    response = client.get(
        "/auth/github/callback",
        params={"code": "abc", "state": "x"},
        follow_redirects=False,
    )
    assert response.status_code == 400


def test_callback_user_cancelled_redirects_to_login_page(client):
    response = client.get(
        "/auth/github/callback",
        params={"error": "access_denied"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "error=access_denied" in response.headers["location"]


# callback: happy and failure paths
def test_callback_creates_user_and_sets_session_cookie(client, db_session):
    response = complete_login(client)

    assert response.status_code == 302
    assert response.headers["location"] == get_settings().frontend_url
    assert "session" in client.cookies
    user = db_session.scalar(select(User).where(User.github_id == 555))
    assert user is not None
    assert user.username == "octocat"


def test_logging_in_twice_does_not_duplicate_user(client, db_session):
    complete_login(client)
    complete_login(client)

    count = db_session.scalar(select(func.count()).select_from(User))
    assert count == 1


def test_callback_returns_401_when_github_rejects_code(client):
    override_github(github_bad_code)
    response = complete_login(client)
    assert response.status_code == 401
    assert "session" not in client.cookies


# /api/me
def test_me_requires_authentication(client):
    assert client.get("/api/me").status_code == 401


def test_me_returns_current_user_after_login(client):
    complete_login(client)

    response = client.get("/api/me")

    assert response.status_code == 200
    assert response.json()["username"] == "octocat"
    assert set(response.json()) == {"id", "username"}  # nothing extra leaks


def test_me_rejects_garbage_cookie(client):
    client.cookies.set("session", "garbage")
    assert client.get("/api/me").status_code == 401


def test_me_rejects_valid_token_for_deleted_user(client):
    client.cookies.set("session", create_session_token(uuid.uuid4()))  # no such user
    assert client.get("/api/me").status_code == 401


def test_logout_clears_session(client):
    complete_login(client)
    assert client.get("/api/me").status_code == 200

    assert client.post("/auth/logout").status_code == 204
    assert client.get("/api/me").status_code == 401


def test_callback_saves_installations_from_github(client, db_session):
    complete_login(client)

    ids = db_session.scalars(select(UserInstallation.installation_id)).all()
    assert ids == [777]


def test_install_redirect_works_without_state_n_ignores_url_installation_id(
    client, db_session
):
    response = client.get(
        "/auth/github/callback",
        params={"code": "abc", "setup_action": "install", "installation_id": "999"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    ids = db_session.scalars(select(UserInstallation.installation_id)).all()
    assert ids == [777]  # only what GitHub returned for this user; 999 was ignored


def test_install_redirect_still_requires_a_code(client):
    response = client.get(
        "/auth/github/callback",
        params={"setup_action": "install"},
        follow_redirects=False,
    )
    assert response.status_code == 400
