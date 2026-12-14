import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import AnalysisJob, Finding, PullRequest, Repository, Review
from app.models.enums import ReviewStatus
from app.tests.helpers import make_finding, make_pr, make_repo, make_review, make_user


# Github id duplicate is rejected
def test_duplicate_github_id_is_rejected(db_session):
    make_user(db_session, github_id=1)

    with pytest.raises(IntegrityError):
        make_user(db_session, github_id=1)


# Deleting user should delete repository
def test_deleting_user_cascade_to_repositories(db_session):
    user = make_user(db_session)
    make_repo(db_session, user)

    db_session.delete(user)
    db_session.flush()
    db_session.expire_all()  # forget cached state so the query hits the DB

    count = db_session.scalar(select(func.count()).select_from(Repository))
    assert count == 0


# Two PRs in the same repository cannot have the same number.
# The same number in another repository is allowed.


def test_duplicate_pull_request_is_rejected(db_session):
    user = make_user(db_session)
    repo1 = make_repo(db_session, user, github_repo_id=100)
    repo2 = make_repo(db_session, user, github_repo_id=200)

    make_pr(db_session, repo1, number=1)

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            make_pr(db_session, repo1, number=1)

    # Same PR number in a different repository is allowed.
    pr = make_pr(db_session, repo2, number=1)

    assert pr.number == 1


def test_duplicate_reviews_are_rejected(db_session):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    pr = make_pr(db_session, repo)

    make_review(db_session, pr, commit_sha="abc")

    with pytest.raises(IntegrityError):
        make_review(db_session, pr, commit_sha="abc")


# Confidence > 1 and < 0 should be rejected


def test_confidence_out_of_range_is_rejected(db_session):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    pr = make_pr(db_session, repo)
    review = make_review(db_session, pr)

    with pytest.raises(IntegrityError):
        make_finding(db_session, review, confidence=1.5)

    db_session.rollback()

    with pytest.raises(IntegrityError):
        make_finding(db_session, review, confidence=-0.1)

    db_session.rollback()


# Duplicate idempotency_key should be rejected
def test_duplicate_idempotency_key_on_analysis_job_is_rejected(db_session):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    pr = make_pr(db_session, repo)
    review = make_review(db_session, pr)

    job1 = AnalysisJob(
        review_id=review.id,
        idempotency_key="repo:1:abc",
    )
    db_session.add(job1)
    db_session.flush()

    job2 = AnalysisJob(
        review_id=review.id,
        idempotency_key="repo:1:abc",
    )
    db_session.add(job2)

    with pytest.raises(IntegrityError):
        db_session.flush()


def test_deleting_repository_cascades_to_pull_requests_reviews_findings(
    db_session,
):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    pr = make_pr(db_session, repo)
    review = make_review(db_session, pr)
    make_finding(db_session, review)

    db_session.delete(repo)
    db_session.flush()
    db_session.expire_all()

    assert db_session.scalar(select(func.count()).select_from(PullRequest)) == 0

    assert db_session.scalar(select(func.count()).select_from(Review)) == 0

    assert db_session.scalar(select(func.count()).select_from(Finding)) == 0


# Check default of review status is Queued
def test_review_status_default_is_queued(db_session):
    user = make_user(db_session)
    repo = make_repo(db_session, user)
    pr = make_pr(db_session, repo)

    review = make_review(db_session, pr)

    assert review.status == ReviewStatus.QUEUED
