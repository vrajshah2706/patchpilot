"""
Within the app authentication
- Creating and validating user sesssion token (cookies)
"""

import time
import uuid

import jwt

from app.config import get_settings

ALGORITHM = "HS256"  # Uses same secret key to sign and verify a token


# Creating JWT
def create_session_token(user_id: uuid.UUID, *, now: int | None = None) -> str:
    settings = get_settings()
    issued_at = int(time.time()) if now is None else now
    claims = {
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + settings.session_max_age_seconds,
    }

    return jwt.encode(
        claims, settings.secret_key.get_secret_value(), algorithm=ALGORITHM
    )


# Decoding/Validating JWT
def decode_session_token(token: str) -> uuid.UUID | None:
    """Return the user id, or None if the token is
    invalid or expired.
    """

    try:
        claims = jwt.decode(
            token,
            get_settings().secret_key.get_secret_value(),
            algorithms=[ALGORITHM],  # always pin the algorithm list
            options={"require": ["exp", "sub"]},
        )
        return uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, ValueError):
        return None
