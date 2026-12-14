from app.models.enums import ReviewStatus
from app.schemas import FindingRead, PullRequestRead, RepositoryRead, ReviewRead
from app.tests.helpers import make_finding, make_pr, make_repo, make_review, make_user


def test_finding_schema_serializes_enums(db_session):
    user = make_user(db_session)
    review = make_review(db_session, make_pr(db_session, make_repo(db_session, user)))
    finding = make_finding(db_session, review)

    data = FindingRead.model_validate(finding).model_dump(mode="json")

    assert data["severity"] == "high"
    assert data["category"] == "bug"
    assert data["source"] == "llm"
    assert data["confidence"] == 0.8


def test_review_schema_uses_uuid_and_defaults_to_queued(db_session):
    user = make_user(db_session)
    pr = make_pr(db_session, make_repo(db_session, user))
    review = make_review(db_session, pr)
    db_session.refresh(review)  # loads created_at, which the database sets

    schema = ReviewRead.model_validate(review)
    data = schema.model_dump(mode="json")

    assert schema.status is ReviewStatus.QUEUED
    assert data["status"] == "queued"
    assert data["pull_request_id"] == str(pr.id)  # would fail with the old `int` type
    assert data["started_at"] is None
    assert data["completed_at"] is None
    assert data["created_at"] is not None


def test_pull_request_schema_fields(db_session):
    user = make_user(db_session)
    pr = make_pr(db_session, make_repo(db_session, user), number=7)

    data = PullRequestRead.model_validate(pr).model_dump(mode="json")

    assert data["number"] == 7
    assert data["state"] == "open"
    assert set(data) == {"id", "number", "title", "head_sha", "state"}


def test_repository_schema_hides_internal_fields(db_session):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    db_session.refresh(repo)

    data = RepositoryRead.model_validate(repo).model_dump(mode="json")

    assert data["full_name"] == "o/r"
    assert data["github_repo_id"] == 100
    assert "installation_id" not in data
    assert "user_id" not in data
