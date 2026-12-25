from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import decode_session_token
from app.db import get_db
from app.models import User


def get_http_client() -> Iterator[httpx.Client]:
    """One outbound HTTP client per request. Tests override this with a mock."""
    with httpx.Client(timeout=httpx.Timeout(10.0)) as client:
        yield client


def get_current_user(
    db: Annotated[Session, Depends(get_db)],
    session: Annotated[str | None, Cookie()] = None,  # reads the cookie named "session"
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")

    if session is None:
        raise unauthorized
    user_id = decode_session_token(session)
    if user_id is None:
        raise unauthorized
    user = db.get(User, user_id)
    if user is None:  # valid token, but the account was deleted
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
