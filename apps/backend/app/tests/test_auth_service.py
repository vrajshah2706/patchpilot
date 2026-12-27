from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.services.auth_service import (
    build_authorize_url,
    exchange_code,
    fetch_github_user,
    fetch_user_installations,
)
from app.services.github_service import GitHubAuthError, GitHubError


def make_http(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_authorize_url_contains_required_params():
    url = urlparse(build_authorize_url("abc123"))
    query = parse_qs(url.query)

    assert url.netloc == "github.com"
    assert query["state"] == ["abc123"]
    assert query["redirect_uri"][0].endswith("/auth/github/callback")
    assert "client_id" in query


def test_exchange_code_returns_token():
    http = make_http(lambda r: httpx.Response(200, json={"access_token": "gho_x"}))
    assert exchange_code(http, "code") == "gho_x"


def test_exchange_code_error_in_200_body_raises():
    http = make_http(
        lambda r: httpx.Response(200, json={"error": "bad_verification_code"})
    )
    with pytest.raises(GitHubAuthError):
        exchange_code(http, "code")


def test_exchange_code_server_error_raises():
    http = make_http(lambda r: httpx.Response(500))
    with pytest.raises(GitHubError):
        exchange_code(http, "code")


def test_fetch_user_unauthorized_raises():
    http = make_http(lambda r: httpx.Response(401))
    with pytest.raises(GitHubAuthError):
        fetch_github_user(http, "bad")


def test_fetch_user_returns_profile():
    http = make_http(lambda r: httpx.Response(200, json={"id": 1, "login": "octocat"}))
    assert fetch_github_user(http, "tok")["login"] == "octocat"


def test_fetch_installations_follows_pagination():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("page") == "2":
            return httpx.Response(
                200, json={"total_count": 2, "installations": [{"id": 2}]}
            )
        link = (
            "<https://api.github.com/user/installations?per_page=100&page=2>; "
            'rel="next"'
        )
        return httpx.Response(
            200,
            json={"total_count": 2, "installations": [{"id": 1}]},
            headers={"Link": link},
        )

    result = fetch_user_installations(make_http(handler), "tok")
    assert [i["id"] for i in result] == [1, 2]


def test_fetch_installations_unauthorized_raises():
    with pytest.raises(GitHubAuthError):
        fetch_user_installations(make_http(lambda r: httpx.Response(401)), "bad")


def test_fetch_installations_unexpected_shape_raises():
    with pytest.raises(GitHubError):
        fetch_user_installations(
            make_http(lambda r: httpx.Response(200, json={"id": 1})), "tok"
        )
