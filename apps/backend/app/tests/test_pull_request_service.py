from sqlalchemy import select

from app.models import PullRequest
from app.services.pull_request_service import upsert_pull_requests
from app.tests.helpers import make_repo, make_user


def pull(number: int, sha: str = "h1") -> dict:
    return {
        "number": number,
        "title": f"PR {number}",
        "state": "open",
        "head": {"sha": sha},
        "base": {"sha": "b"},
    }


def stored(db, repo) -> dict[int, tuple[str, str]]:
    stmt = select(PullRequest.number, PullRequest.state, PullRequest.head_sha).where(
        PullRequest.repository_id == repo.id
    )
    return {n: (state, sha) for n, state, sha in db.execute(stmt).all()}


def test_multi_row_insert_gives_each_row_its_own_id(db_session):
    repo = make_repo(db_session, make_user(db_session))
    upsert_pull_requests(db_session, repo.id, [pull(1), pull(2), pull(3)])

    ids = db_session.scalars(
        select(PullRequest.id).where(PullRequest.repository_id == repo.id)
    ).all()
    assert len(ids) == len(set(ids)) == 3


def test_second_sync_updates_head_sha_without_duplicating(db_session):
    repo = make_repo(db_session, make_user(db_session))
    upsert_pull_requests(db_session, repo.id, [pull(1, "old")])
    upsert_pull_requests(db_session, repo.id, [pull(1, "new")])

    assert stored(db_session, repo) == {1: ("open", "new")}


def test_pr_missing_from_github_is_marked_closed(db_session):
    repo = make_repo(db_session, make_user(db_session))
    upsert_pull_requests(db_session, repo.id, [pull(1), pull(2)])
    upsert_pull_requests(db_session, repo.id, [pull(2)])

    assert stored(db_session, repo) == {1: ("closed", "h1"), 2: ("open", "h1")}


def test_empty_list_closes_everything(db_session):
    repo = make_repo(db_session, make_user(db_session))
    upsert_pull_requests(db_session, repo.id, [pull(1)])
    upsert_pull_requests(db_session, repo.id, [])

    assert stored(db_session, repo) == {1: ("closed", "h1")}


def test_sync_only_affects_its_own_repository(db_session):
    user = make_user(db_session)
    repo_a = make_repo(db_session, user, github_repo_id=100)
    repo_b = make_repo(db_session, user, github_repo_id=101)
    upsert_pull_requests(db_session, repo_a.id, [pull(1)])
    upsert_pull_requests(db_session, repo_b.id, [pull(1)])

    upsert_pull_requests(db_session, repo_a.id, [])

    assert stored(db_session, repo_a) == {1: ("closed", "h1")}
    assert stored(db_session, repo_b) == {1: ("open", "h1")}
