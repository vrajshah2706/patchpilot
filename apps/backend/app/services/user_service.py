from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import User


def upsert_user(
    db: Session, *, github_id: int, username: str, email: str | None
) -> User:

    stmt = (
        insert(User)
        .values(github_id=github_id, username=username, email=email)
        .on_conflict_do_update(
            index_elements=[User.github_id],
            set_={"username": username, "email": email},  # keep renamed users current
        )
        .returning(User)
    )
    user = db.execute(stmt).scalar_one()
    db.commit()
    return user
