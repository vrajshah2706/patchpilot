import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_github
from app.core.exceptions import RepositoryNotFound
from app.db import get_db
from app.models import PullRequest, Repository
from app.schemas import Page, PullRequestRead, RepositoryRead
from app.schemas.repository import RepositoryCreate
from app.services.github_service import GitHubClient
from app.services.pull_request_service import upsert_pull_requests
from app.services.repository_service import connect_repository, get_owned_repo

router = APIRouter(prefix="/api/repositories", tags=["repositories"])

DbSession = Annotated[Session, Depends(get_db)]
GitHub = Annotated[GitHubClient, Depends(get_github)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
def connect(body: RepositoryCreate, db: DbSession, user: CurrentUser, github: GitHub):
    return connect_repository(
        db,
        user,
        github,
        installation_id=body.installation_id,
        github_repo_id=body.github_repo_id,
    )


@router.get("", response_model=Page[RepositoryRead])
def list_repositories(
    db: DbSession, user: CurrentUser, limit: Limit = 20, offset: Offset = 0
):
    where = Repository.user_id == user.id
    total = db.scalar(select(func.count()).select_from(Repository).where(where))
    rows = db.scalars(
        select(Repository)
        .where(where)
        # id as tie-breaker keeps pages stable when created_at values collide
        .order_by(Repository.created_at.desc(), Repository.id)
        .limit(limit)
        .offset(offset)
    ).all()

    return Page[RepositoryRead](
        items=[RepositoryRead.model_validate(r) for r in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.get("/{repo_id}/pulls", response_model=Page[PullRequestRead])
def list_pulls(
    repo_id: uuid.UUID,
    db: DbSession,
    user: CurrentUser,
    github: GitHub,
    state: Literal["open", "closed"] = "open",
    limit: Limit = 20,
    offset: Offset = 0,
):
    repo = get_owned_repo(db, user, repo_id)
    if repo.installation_id is None:
        raise RepositoryNotFound

    # Refresh from GitHub, then show from out table
    upsert_pull_requests(
        db, repo.id, github.list_open_pulls(repo.installation_id, repo.full_name)
    )

    where = (PullRequest.repository_id == repo.id, PullRequest.state == state)
    total = db.scalar(select(func.count()).select_from(PullRequest).where(*where))
    rows = db.scalars(
        select(PullRequest)
        .where(*where)
        .order_by(PullRequest.number.desc())
        .limit(limit)
        .offset(offset)
    ).all()

    return Page[PullRequestRead](
        items=[PullRequestRead.model_validate(r) for r in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )
