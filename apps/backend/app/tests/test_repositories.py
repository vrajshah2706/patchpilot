import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.dependencies import get_github
from app.core.security import create_session_token
from app.db import get_db
from app.main import app
from app.models import Repository, UserInstallation
from app.services.github_service import GitHubRateLimitError
from app.tests.helpers import make_repo, make_user


class FakeGitHub:
    """Stands in for GitHubClient: the HTTP layer already has its own tests."""

    def __init__(self):
        self.repos: list[dict] = []
        self.pulls: list[dict] = []
        self.error: Exception | None = None

    def list_installation_repos(self, installation_id):
        if self.error:
            raise self.error
        return self.repos

    def list_open_pulls(self, installation_id, full_name):
        if self.error:
            raise self.error
        return self.pulls


def gh_repo(id_: int, full_name: str = "o/r") -> dict:
    return {"id": id_, "full_name": full_name}


def gh_pull(number: int, sha: str = "h1") -> dict:
    return {
        "number": number,
        "title": f"PR {number}",
        "state": "open",
        "head": {"sha": sha},
        "base": {"sha": "b"},
    }


@pytest.fixture
def github() -> FakeGitHub:
    return FakeGitHub()


@pytest.fixture
def client(db_session, github):
    def _db():
        yield db_session

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_github] = lambda: github
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def login_as(client: TestClient, user) -> None:
    client.cookies.set("session", create_session_token(user.id))


def link(db, user, installation_id: int = 1) -> None:
    db.add(
        UserInstallation(
            user_id=user.id, installation_id=installation_id, account_login="x"
        )
    )
    db.flush()


def connect(client: TestClient, installation_id: int = 1, repo_id: int = 100):
    return client.post(
        "/api/repositories",
        json={"installation_id": installation_id, "github_repo_id": repo_id},
    )


def connected_repo(db, user):
    """A repo owned by `user` that has an installation, as POST would create."""
    repo = make_repo(db, user)
    repo.installation_id = 1
    db.flush()
    return repo


# auth
def test_endpoints_require_authentication(client):
    assert client.get("/api/repositories").status_code == 401
    assert connect(client).status_code == 401
    assert client.get(f"/api/repositories/{uuid.uuid4()}/pulls").status_code == 401


# POST /api/repositories
def test_connect_without_installation_link_is_404(client, db_session, github):
    user = make_user(db_session)
    github.repos = [gh_repo(100)]
    login_as(client, user)

    assert connect(client).status_code == 404


def test_connect_repo_not_in_installation_is_404(client, db_session, github):
    user = make_user(db_session)
    link(db_session, user)
    github.repos = [gh_repo(999)]
    login_as(client, user)

    assert connect(client, repo_id=100).status_code == 404


def test_connect_uses_name_from_github_and_hides_internal_fields(
    client, db_session, github
):
    user = make_user(db_session)
    link(db_session, user)
    github.repos = [gh_repo(100, "octo/real-name")]
    login_as(client, user)

    response = connect(client)

    assert response.status_code == 201
    assert response.json()["full_name"] == "octo/real-name"
    assert set(response.json()) == {"id", "github_repo_id", "full_name", "created_at"}


def test_connecting_twice_does_not_duplicate(client, db_session, github):
    user = make_user(db_session)
    link(db_session, user)
    github.repos = [gh_repo(100)]
    login_as(client, user)

    assert connect(client).status_code == 201
    assert connect(client).status_code == 201

    assert db_session.scalar(select(func.count()).select_from(Repository)) == 1


def test_repo_connected_by_another_user_is_409(client, db_session, github):
    a, b = make_user(db_session, github_id=1), make_user(db_session, github_id=2)
    link(db_session, a)
    link(db_session, b)  # e.g. both belong to the same GitHub org installation
    github.repos = [gh_repo(100)]

    login_as(client, a)
    assert connect(client).status_code == 201
    login_as(client, b)
    assert connect(client).status_code == 409

    owner_ids = db_session.scalars(select(Repository.user_id)).all()
    assert owner_ids == [a.id]  # ownership did not change


# GET /api/repositories
def test_list_returns_only_own_repos_with_pagination(client, db_session):
    a, b = make_user(db_session, github_id=1), make_user(db_session, github_id=2)
    for n in (100, 101, 102):
        make_repo(db_session, a, github_repo_id=n)
    make_repo(db_session, b, github_repo_id=200)
    login_as(client, a)

    body = client.get("/api/repositories", params={"limit": 2}).json()

    assert body["total"] == 3  # b's repo is not counted
    assert len(body["items"]) == 2
    assert body["limit"] == 2


@pytest.mark.parametrize("limit", [0, 101])
def test_list_rejects_invalid_limit(client, db_session, limit):
    login_as(client, make_user(db_session))
    assert client.get("/api/repositories", params={"limit": limit}).status_code == 422


# GET /api/repositories/{id}/pulls
def test_other_users_repo_is_404_and_indistinguishable_from_missing(client, db_session):
    a, b = make_user(db_session, github_id=1), make_user(db_session, github_id=2)
    repo = connected_repo(db_session, a)
    login_as(client, b)

    other = client.get(f"/api/repositories/{repo.id}/pulls")
    missing = client.get(f"/api/repositories/{uuid.uuid4()}/pulls")

    assert other.status_code == 404
    assert missing.status_code == 404
    assert other.json() == missing.json()  # existence is not leaked


def test_pulls_are_fetched_stored_and_paginated(client, db_session, github):
    user = make_user(db_session)
    repo = connected_repo(db_session, user)
    github.pulls = [gh_pull(1), gh_pull(2), gh_pull(3)]
    login_as(client, user)

    body = client.get(f"/api/repositories/{repo.id}/pulls", params={"limit": 2}).json()

    assert body["total"] == 3
    assert [p["number"] for p in body["items"]] == [3, 2]  # newest first


def test_pr_that_disappears_from_github_shows_as_closed(client, db_session, github):
    user = make_user(db_session)
    repo = connected_repo(db_session, user)
    login_as(client, user)

    github.pulls = [gh_pull(1), gh_pull(2)]
    client.get(f"/api/repositories/{repo.id}/pulls")
    github.pulls = [gh_pull(2)]
    open_prs = client.get(f"/api/repositories/{repo.id}/pulls").json()
    closed_prs = client.get(
        f"/api/repositories/{repo.id}/pulls", params={"state": "closed"}
    ).json()

    assert [p["number"] for p in open_prs["items"]] == [2]
    assert [p["number"] for p in closed_prs["items"]] == [1]


def test_github_rate_limit_becomes_503(client, db_session, github):
    user = make_user(db_session)
    repo = connected_repo(db_session, user)
    github.error = GitHubRateLimitError("limit")
    login_as(client, user)

    assert client.get(f"/api/repositories/{repo.id}/pulls").status_code == 503
