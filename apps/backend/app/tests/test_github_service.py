import time
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.services.github_service import (
    API_URL,
    GitHubAuthError,
    GitHubClient,
    GitHubNotFoundError,
    GitHubRateLimitError,
    create_app_jwt,
)


# --- Helper functions --
# Generating keys - public & private
@pytest.fixture(scope="session")
def rsa_keys() -> tuple[bytes, bytes]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )

    return private_pem, public_pem


def token_response(expires_in_seconds: int = 3600) -> httpx.Response:
    expires_at = datetime.now(UTC) + timedelta(seconds=expires_in_seconds)
    return httpx.Response(
        201,
        json={
            "token": "ghs_fake",
            "expires_at": expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    )


def build_client(handler, private_pem: bytes) -> GitHubClient:
    http = httpx.Client(transport=httpx.MockTransport(handler), base_url=API_URL)
    return GitHubClient(http=http, issuer="client-id", private_key=private_pem)


# --- Test ----


# JWT
def test_app_jwt_has_expected_payloads(rsa_keys):
    private_pem, public_pem = rsa_keys
    token = create_app_jwt("client-id", private_pem, now=1_000_000)

    payload = jwt.decode(
        token,
        public_pem,
        algorithms=["RS256"],
        options={"verify_exp": False, "verify_iat": False},  # fixed fake time
    )

    assert payload == {"iss": "client-id", "iat": 999_940, "exp": 1_000_540}


def test_app_jwt_is_currently_valid_by_default(rsa_keys):
    private_pem, public_pem = rsa_keys
    token = create_app_jwt("client-id", private_pem)

    payload = jwt.decode(token, public_pem, algorithms=["RS256"])  # verifies exp/iat

    assert payload["exp"] > time.time()


# Installation token caching
def test_installation_token_is_cached(rsa_keys):
    private_pem, public_pem = rsa_keys
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return token_response()

    client = build_client(handler, private_pem)

    first = client.get_installation_token(42)
    second = client.get_installation_token(42)

    assert first == second == "ghs_fake"
    assert len(calls) == 1
    assert calls[0].url.path == "/app/installations/42/access_tokens"
    # Request must be authenticated with a valid app jwt.
    bearer = calls[0].headers["authorization"].removeprefix("Bearer ")
    assert jwt.decode(bearer, public_pem, algorithms=["RS256"])["iss"] == "client-id"


def test_expiring_token_is_refreshed(rsa_keys):
    private_pem, _ = rsa_keys
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return token_response(expires_in_seconds=30)  # inside the 60s refresh margin

    client = build_client(handler, private_pem)
    client.get_installation_token(42)
    client.get_installation_token(42)

    assert len(calls) == 2


def test_tokens_are_cached_per_installation(rsa_keys):
    private_pem, _ = rsa_keys
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return token_response()

    client = build_client(handler, private_pem)
    client.get_installation_token(1)
    client.get_installation_token(2)

    assert len(calls) == 2


# Pagination
def test_list_open_pulls_follows_pagination(rsa_keys):
    private_pem, _ = rsa_keys

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return token_response()
        if request.url.params.get("page") == "2":
            return httpx.Response(200, json=[{"number": 3}])
        next_link = (
            "<https://api.github.com/repos/o/r/pulls?per_page=100&state=open&page=2>; "
            'rel="next"'
        )

        return httpx.Response(
            200, json=[{"number": 1}, {"number": 2}], headers={"Link": next_link}
        )

    client = build_client(handler, private_pem)
    pulls = client.list_open_pulls(42, "o/r")

    assert [p["number"] for p in pulls] == [1, 2, 3]


def test_list_installation_repos_unwraps_items_key(rsa_keys):
    private_pem, _ = rsa_keys

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return token_response()
        return httpx.Response(200, json={"total_count": 1, "repositories": [{"id": 7}]})

    client = build_client(handler, private_pem)

    assert client.list_installation_repos(42) == [{"id": 7}]


def test_list_pull_files_keeps_files_without_patch(rsa_keys):
    private_pem, _ = rsa_keys

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return token_response()
        assert request.url.path == "/repos/o/r/pulls/5/files"
        return httpx.Response(
            200,
            json=[
                {
                    "filename": "a.py",
                    "status": "modified",
                    "patch": "@@ -1 +1 @@\n-a\n+b",
                },
                {"filename": "logo.png", "status": "added"},  # binary: no "patch" key
            ],
        )

    files = build_client(handler, private_pem).list_pull_files(42, "o/r", 5)

    assert [f["filename"] for f in files] == ["a.py", "logo.png"]
    assert "patch" not in files[1]


# error mapping
@pytest.mark.parametrize(
    ("status", "headers", "expected"),
    [
        (404, {}, GitHubNotFoundError),
        (401, {}, GitHubAuthError),
        (403, {}, GitHubAuthError),
        (403, {"x-ratelimit-remaining": "0"}, GitHubRateLimitError),
        (429, {}, GitHubRateLimitError),
    ],
)
def test_github_errors_are_translated(rsa_keys, status, headers, expected):
    private_pem, _ = rsa_keys

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return token_response()
        return httpx.Response(status, headers=headers, json={"message": "nope"})

    client = build_client(handler, private_pem)

    with pytest.raises(expected):
        client.list_open_pulls(42, "o/r")
