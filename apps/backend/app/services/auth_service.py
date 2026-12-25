"""GitHub user authorisation (login) calls."""

import logging
from urllib.parse import urlencode

import httpx

from app.config import get_settings
from app.services.github_service import GitHubAuthError, GitHubError

logger = logging.getLogger(__name__)

AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
TOKEN_URL = "https://github.com/login/oauth/access_token"
USER_URL = "https://api.github.com/user"


def callback_url() -> str:
    return f"{get_settings().base_url}/auth/github/callback"


def build_authorize_url(state: str) -> str:
    params = {
        "client_id": get_settings().github_client_id,
        "redirect_uri": callback_url(),
        "state": state,
    }
    # urlencode escapes special characters
    return f"{AUTHORIZE_URL}?{urlencode(params)}"


def exchange_code(http: httpx.Client, code: str) -> str:
    """Trade the one time code for a GitHub user access token."""
    settings = get_settings()
    try:
        response = http.post(
            TOKEN_URL,
            data={
                "client_id": settings.github_client_id,
                "client_secret": settings.github_client_secret.get_secret_value(),
                "code": code,
                "redirect_uri": callback_url(),
            },
            # otherwise GitHub replies form encoded
            headers={"Accept": "application/json"},
        )
    except httpx.HTTPError as exc:
        raise GitHubError("Could not reach GitHub") from exc

    if not response.is_success:
        raise GitHubError(f"Token exchange failed with status {response.status_code}")

    data = response.json()

    if "error" in data or not data.get("access_token"):
        logger.warning("GitHub rejected the OAuth code: %s", data.get("error"))
        raise GitHubAuthError("GitHub rejected the authorization code")
    return data["access_token"]


def fetch_github_user(http: httpx.Client, token: str) -> dict:
    try:
        response = http.get(
            USER_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
            },
        )
    except httpx.HTTPError as exc:
        raise GitHubError("Could not reach GitHub") from exc

    if response.status_code in (401, 403):
        raise GitHubAuthError("GitHub rejected the user token")
    if not response.is_success:
        raise GitHubError(
            f"Fetching the GitHub user failed with {response.status_code}"
        )

    data = response.json()
    if "id" not in data or "login" not in data:
        raise GitHubError("Unexpected response from GitHub /user")
    return data
