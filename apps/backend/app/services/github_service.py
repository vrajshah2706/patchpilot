"""
GitHub App client:
App JWT -> Installation token -> REST API calls.
"""

import base64
import logging
import threading
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import jwt

from app.config import get_settings

logger = logging.getLogger(__name__)

# GitHub REST API configuration
API_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
# Refresh cached tokens 60s early so requests do not use an almost  expired token
TOKEN_REFRESH_MARGIN_SECONDS = 60
# A 200KB is the max size that can be retreived from GitHub's API
MAX_FILE_BYTES = 200_000


# Custom exceptions let route handlers and workers map failures to clean responses
class GitHubError(Exception):
    """Base error for any failure communicating with GitHub."""


class GitHubAuthError(GitHubError):
    """401/403 (non-rate-limit): invalid credentials or insufficient permissions."""


class GitHubNotFoundError(GitHubError):
    """404: requested resource or installation does not exist or is inaccessible."""


class GitHubRateLimitError(GitHubError):
    """429 or 403 with zero remaining quota: GitHub rate limit reached."""


class GitHubFileError(GitHubError):
    """The path is not a regular file we can read (directory, submodule, symlink)."""


class GitHubFileTooLarge(GitHubFileError):
    """File exceeds our size limit"""


class GitHubFileNotText(GitHubFileError):
    """File is not valid UTF-8 text"""


def load_private_key(path: str | Path) -> bytes:
    """Read the GitHub App RSA private key bytes from disk."""
    try:
        return Path(path).read_bytes()
    except FileNotFoundError as exc:
        raise GitHubError(f"GitHub App private key not found at {path}") from exc


def create_app_jwt(
    issuer: str, private_key: bytes | str, *, now: int | None = None
) -> str:
    """Create a short lived RS256 JWT identifying this GitHub App."""
    issued_at = int(time.time()) if now is None else now
    payload = {
        # Backdate iat slightly to tolerate minor clock skew between servers
        "iat": issued_at - 60,
        # GitHub allows up to 10 minutes; 9 minutes gives safety margin
        "exp": issued_at + 9 * 60,
        "iss": issuer,
    }
    encoded = jwt.encode(payload, private_key, algorithm="RS256")
    # PyJWT returns str in modern versions, ensure str if bytes are ever returned
    return encoded if isinstance(encoded, str) else encoded.decode("utf-8")


class GitHubClient:
    """Client for authenticating as a GitHub App and querying installation resources."""

    def __init__(self, http: httpx.Client, issuer: str, private_key: bytes) -> None:
        # Injectable client makes unit testing with MockTransport easy
        self._http = http
        self._issuer = issuer
        self._private_key = private_key
        # Cache installation_id -> (token, expiry)
        self._tokens: dict[int, tuple[str, float]] = {}
        # Guard token cache reads/writes across threads
        self._lock = threading.Lock()

    # low level request handling- dynamically adds method, url, auth headers and params.
    def _request(
        self,
        method: str,
        url: str,
        *,
        token: str,
        params: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Send an authenticated HTTP request and translate transport/status errors."""
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
        }

        try:
            response = self._http.request(method, url, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise GitHubError("Could not reach GitHub") from exc

        self._raise_for_status(response)
        return response

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        """Raise domain specific exceptions"""
        if response.is_success:
            return

        status = response.status_code
        remaining = response.headers.get("x-ratelimit-remaining")

        if status == 429 or (status == 403 and remaining == "0"):
            raise GitHubRateLimitError("GitHub rate limit exceeded")
        if status in (401, 403):
            raise GitHubAuthError(f"GitHub rejected credentials ({status})")
        if status == 404:
            raise GitHubNotFoundError("GitHub resource not found")

        raise GitHubError(f"Unexpected GitHub response: {status}")

    # Gets Pages from GitHub
    def _get_paginated(
        self,
        path: str,
        *,
        token: str,
        params: dict[str, Any] | None = None,
        items_key: str | None = None,
        max_pages: int = 10,
    ) -> list[dict[str, Any]]:
        """Follow GitHub's 'next' pagination link up to
        max_pages to collect items (Pages)"""

        items: list[dict[str, Any]] = []
        url = path
        query: dict[str, Any] | None = {"per_page": 100, **(params or {})}

        for _ in range(max_pages):
            response = self._request("GET", url, token=token, params=query)
            data = response.json()

            # Some endpoints return a top level list, others wrap items under a key
            page_items = data[items_key] if items_key else data
            items.extend(page_items)

            # GitHub includes pagination URLs in the Link header
            # (parsed into response.links)
            next_url = response.links.get("next", {}).get("url")
            if not next_url:
                break

            # next_url already carries query params, so clear query to avoid duplicates
            url, query = next_url, None

        return items

    def get_installation_token(self, installation_id: int) -> str:
        """Return a valid cached installation token or mint a fresh one."""
        # Self lock to avoid 2 or more threads from modifying
        # shared data at the same time
        # One request/thread at at time, others are queued/waiting.
        with self._lock:
            cached = self._tokens.get(installation_id)
            if cached is not None:
                cached_token, expires_at = cached
                # if within the 60 seconds return, else generate a new one
                if expires_at - time.time() > TOKEN_REFRESH_MARGIN_SECONDS:
                    return cached_token

            # Generating new JWT
            app_jwt = create_app_jwt(self._issuer, self._private_key)
            response = self._request(
                "POST",
                f"/app/installations/{installation_id}/access_tokens",
                token=app_jwt,
            )
            data = response.json()
            expires_at = datetime.fromisoformat(data["expires_at"]).timestamp()

            # Store (token, expiry) as a two element tuple
            self._tokens[installation_id] = (data["token"], expires_at)
            logger.info(
                "Minted installation token for installation %s", installation_id
            )

            return data["token"]

    def get_pull(self, installation_id: int, full_name: str, number: int):
        """Fetch metadata for a single pull request
        (title, state, head/base SHAs, etc.)."""
        token = self.get_installation_token(installation_id)
        return self._request(
            "GET", f"/repos/{full_name}/pulls/{number}", token=token
        ).json()

    def get_file_content(
        self,
        installation_id: int,
        full_name: str,
        path: str,
        ref: str,
        *,
        max_bytes: int = MAX_FILE_BYTES,
    ) -> str:
        """Fetch and decode one file's UTF-8 text at a specific ref
        (branch, tag, or commit SHA)."""
        token = self.get_installation_token(installation_id)
        response = self._request(
            "GET",
            f"/repos/{full_name}/contents/{quote(path, safe='/')}",
            token=token,
            params={"ref": ref},
        )

        data = response.json()

        # Reject non-regular files (directories return a list,
        #  symlinks/submodules have other types)
        if not isinstance(data, dict) or data.get("type") != "file":
            raise GitHubFileError(f"{path} is not a regular file")
        if data.get("size", 0) > max_bytes:
            raise GitHubFileTooLarge(f"{path} is larger than {max_bytes} bytes")
        if data.get("encoding") != "base64":
            raise GitHubFileError(
                f"{path} has unexpected encoding {data.get('encoding')!r}"
            )

        try:
            # b64decode ignores the newlines GitHub puts inside the content
            return base64.b64decode(data["content"]).decode("utf-8")
        except ValueError as exc:
            raise GitHubFileNotText(f"{path} is not valid UTF-8 text") from exc

    def list_installation_repos(self, installation_id: int) -> list[dict[str, Any]]:
        """List repositories accessible to a given GitHub App installation."""
        token = self.get_installation_token(installation_id)
        return self._get_paginated(
            "/installation/repositories",
            token=token,
            items_key="repositories",
        )

    def list_open_pulls(
        self, installation_id: int, full_name: str
    ) -> list[dict[str, Any]]:
        """List open pull requests for a repository ('owner/repo')."""
        token = self.get_installation_token(installation_id)
        return self._get_paginated(
            f"/repos/{full_name}/pulls",
            token=token,
            params={"state": "open"},
        )

    def list_pull_files(
        self, installation_id: int, full_name: str, number: int
    ) -> list[dict[str, Any]]:
        """Files changed in a PR.Items may lack `patch` (binary or very large diffs)."""
        token = self.get_installation_token(installation_id)
        return self._get_paginated(
            f"/repos/{full_name}/pulls/{number}/files", token=token
        )


@lru_cache
def get_github_client() -> GitHubClient:
    """Process-wide singleton client; loads settings and private key on first call."""
    settings = get_settings()
    return GitHubClient(
        http=httpx.Client(base_url=API_URL, timeout=httpx.Timeout(10.0)),
        issuer=settings.github_client_id,
        private_key=load_private_key(settings.github_private_key_path),
    )
