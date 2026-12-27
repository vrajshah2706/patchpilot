import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.exceptions import RepositoryAlreadyConnected, RepositoryNotFound
from app.models import Repository, User, UserInstallation


def get_owned_repo(db: Session, user: User, repo_id: uuid.UUID) -> Repository:
    repo = db.scalar(
        select(Repository).where(
            Repository.id == repo_id, Repository.user_id == user.id
        )
    )
    if repo is None:
        raise RepositoryNotFound
    return repo


def connect_repository(
    db: Session, user: User, github, *, installation_id: int, github_repo_id: int
) -> Repository:
    # 1. Is this installation one GitHub told us (at login) that this user can use?
    link = db.get(UserInstallation, (user.id, installation_id))
    if link is None:
        raise RepositoryNotFound

    # 2. Is the repo really inside that installation? Take its name from GitHub,
    #    never from the client.
    gh_repo = next(
        (
            r
            for r in github.list_installation_repos(installation_id)
            if r["id"] == github_repo_id
        ),
        None,
    )
    if gh_repo is None:
        raise RepositoryNotFound

    # 3. Atomic upsert.
    # if someone else owns it, nothing is returned and we raise 409.
    stmt = insert(Repository).values(
        user_id=user.id,
        github_repo_id=github_repo_id,
        full_name=gh_repo["full_name"],
        installation_id=installation_id,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["github_repo_id"],
        set_={
            "full_name": stmt.excluded.full_name,
            "installation_id": stmt.excluded.installation_id,
        },
        where=(Repository.user_id == user.id),
    ).returning(Repository)
    repo = db.execute(stmt).scalar_one_or_none()
    if repo is None:
        raise RepositoryAlreadyConnected
    db.commit()
    return repo
