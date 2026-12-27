"""
This is the main entry point for the PatchPilot backend application.
It defines the FastAPI app and its routes
"""

import logging
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.routes import auth, repositories, users
from app.core.exceptions import RepositoryAlreadyConnected, RepositoryNotFound
from app.db import get_db
from app.services.github_service import (
    GitHubError,
    GitHubNotFoundError,
    GitHubRateLimitError,
)

logger = logging.getLogger(__name__)
app = FastAPI(title="PatchPilot")

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(repositories.router)


@app.get("/")
def read_root():
    return {"message": "Welcome to the PatchPilot"}


@app.get("/health")
def health_check(db: Annotated[Session, Depends(get_db)]):
    """Readiness check: returns 200 if the database is reachable, 503 otherwise."""

    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Full traceback goes to the server logs, the client gets a generic message.
        logger.exception("Database health check failed")
        return JSONResponse(
            status_code=503,
            content={"status": "error", "message": "Database unavailable"},
        )

    return {"status": "ok", "message": "Database reachable"}


# Exception handlers
@app.exception_handler(RepositoryNotFound)
async def _repo_not_found(request: Request, exc: RepositoryNotFound):
    return JSONResponse(status_code=404, content={"detail": "Repository not found"})


@app.exception_handler(RepositoryAlreadyConnected)
async def _repo_conflict(request: Request, exc: RepositoryAlreadyConnected):
    return JSONResponse(
        status_code=409, content={"detail": "Repository already connected"}
    )


@app.exception_handler(GitHubRateLimitError)
async def _rate_limited(request: Request, exc: GitHubRateLimitError):
    logger.warning("GitHub rate limit hit", exc_info=exc)
    return JSONResponse(
        status_code=503, content={"detail": "GitHub rate limit reached, try later"}
    )


@app.exception_handler(GitHubNotFoundError)
async def _gh_not_found(request: Request, exc: GitHubNotFoundError):
    logger.warning("GitHub resource not found", exc_info=exc)
    return JSONResponse(status_code=404, content={"detail": "Not found on GitHub"})


@app.exception_handler(GitHubError)
async def _gh_error(request: Request, exc: GitHubError):
    # an upstream problem, not the user's
    logger.error("GitHub request failed", exc_info=exc)
    return JSONResponse(status_code=502, content={"detail": "GitHub request failed"})
