import logging
import secrets
from typing import Annotated

import httpx
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.dependencies import get_http_client
from app.config import get_settings
from app.core.security import create_session_token
from app.db import get_db
from app.services.auth_service import (
    build_authorize_url,
    exchange_code,
    fetch_github_user,
    fetch_user_installations,
)
from app.services.github_service import GitHubAuthError, GitHubError
from app.services.installation_service import sync_user_installations
from app.services.user_service import upsert_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])

STATE_COOKIE = "oauth_state"
SESSION_COOKIE = "session"
STATE_MAX_AGE_SECONDS = 600


# Orchestrator for GitHub login
@router.get("/github")
def github_login() -> RedirectResponse:
    settings = get_settings()
    # Generates random state token to prevent CSRF
    state = secrets.token_urlsafe(32)
    response = RedirectResponse(
        build_authorize_url(state), status_code=status.HTTP_302_FOUND
    )
    response.set_cookie(
        STATE_COOKIE,
        state,
        max_age=STATE_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return response


# GitHub redirects user back here with query parameters
@router.get("/github/callback")
def github_callback(
    db: Annotated[Session, Depends(get_db)],
    http: Annotated[httpx.Client, Depends(get_http_client)],
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    setup_action: str | None = None,  # present when GitHub redirects after an install
    oauth_state: Annotated[str | None, Cookie()] = None,
) -> RedirectResponse:
    settings = get_settings()

    if error:
        return RedirectResponse(
            f"{settings.frontend_url}/login?error=access_denied",
            status_code=status.HTTP_302_FOUND,
        )

    if not code:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Missing authorization code")

    is_install_redirect = setup_action is not None
    # Prevents malicious craft link with own code.
    if not is_install_redirect and (
        not state
        or not oauth_state
        or not secrets.compare_digest(state.encode(), oauth_state.encode())
    ):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid OAuth state")

    try:
        github_token = exchange_code(http, code)
        github_user = fetch_github_user(http, github_token)
        installations = fetch_user_installations(http, github_token)
    except GitHubAuthError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "GitHub login failed"
        ) from None
    except GitHubError:
        logger.exception("GitHub login failed")
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "Could not reach GitHub"
        ) from None

    # Creates a new user or updates the user
    user = upsert_user(
        db,
        github_id=github_user["id"],
        username=github_user["login"],
        email=github_user.get("email"),
    )

    sync_user_installations(db, user.id, installations)

    response = RedirectResponse(
        settings.frontend_url, status_code=status.HTTP_302_FOUND
    )
    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id),
        max_age=settings.session_max_age_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    response.delete_cookie(STATE_COOKIE)
    return response


# Deletes session cookie
@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout() -> Response:
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(SESSION_COOKIE)
    return response
