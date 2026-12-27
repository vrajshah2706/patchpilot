from sqlalchemy import select

from app.models import UserInstallation
from app.services.installation_service import sync_user_installations
from app.tests.helpers import make_user


def inst(id_: int, login: str = "acct") -> dict:
    return {"id": id_, "account": {"login": login}}


def rows(db, user):
    stmt = select(
        UserInstallation.installation_id, UserInstallation.account_login
    ).where(UserInstallation.user_id == user.id)
    # column select: always reads the DB, never a stale object
    return dict(db.execute(stmt).all())


def test_sync_creates_updates_and_revokes(db_session):
    user = make_user(db_session)

    sync_user_installations(db_session, user.id, [inst(1, "a"), inst(2, "b")])
    assert rows(db_session, user) == {1: "a", 2: "b"}

    sync_user_installations(db_session, user.id, [inst(2, "renamed")])
    assert rows(db_session, user) == {2: "renamed"}  # 1 revoked, 2 updated

    sync_user_installations(db_session, user.id, [])
    assert rows(db_session, user) == {}


def test_sync_does_not_touch_other_users(db_session):
    a, b = make_user(db_session, github_id=1), make_user(db_session, github_id=2)
    sync_user_installations(db_session, a.id, [inst(1)])
    sync_user_installations(db_session, b.id, [inst(1)])

    sync_user_installations(db_session, a.id, [])

    assert rows(db_session, a) == {}
    assert rows(db_session, b) == {1: "acct"}
