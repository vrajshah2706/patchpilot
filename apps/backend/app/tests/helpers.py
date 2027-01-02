"""
Defines Helper functions so each test doesnt't repeat
"""

from sqlalchemy.orm import Session

from app.analysis.diff_parser import ChangedFile
from app.models import Finding, PullRequest, Repository, Review, User
from app.models.enums import FindingCategory, FindingSeverity, FindingSource


def make_user(db: Session, github_id: int = 1) -> User:
    user = User(github_id=github_id, username=f"user{github_id}")
    db.add(user)
    db.flush()  # sends the INSERT now, so constraint errors surface here
    return user


def make_repo(db: Session, user: User, github_repo_id: int = 100) -> Repository:
    repo = Repository(user_id=user.id, github_repo_id=github_repo_id, full_name="o/r")
    db.add(repo)
    db.flush()
    return repo


def make_pr(db: Session, repo: Repository, number: int = 1) -> PullRequest:
    pr = PullRequest(
        repository_id=repo.id,
        number=number,
        title="t",
        head_sha="h",
        base_sha="b",
        state="open",
    )
    db.add(pr)
    db.flush()
    return pr


def make_review(db: Session, pr: PullRequest, commit_sha: str = "abc") -> Review:
    review = Review(
        pull_request_id=pr.id,
        commit_sha=commit_sha,
    )
    db.add(review)
    db.flush()
    return review


def make_finding(db: Session, review: Review, confidence: float = 0.8) -> Finding:
    finding = Finding(
        review_id=review.id,
        category=FindingCategory.BUG,
        severity=FindingSeverity.HIGH,
        confidence=confidence,
        file_path="a.py",
        line_number=1,
        title="t",
        explanation="e",
        source=FindingSource.LLM,
        evidence="x = 1",
    )
    db.add(finding)
    db.flush()
    return finding


def make_file(
    path: str = "app/service.py",
    status: str = "modified",
    additions: int = 3,
    deletions: int = 1,
    has_patch: bool = True,
) -> ChangedFile:
    return ChangedFile(
        path=path,
        status=status,
        previous_path=None,
        additions=additions,
        deletions=deletions,
        has_patch=has_patch,
        hunks=(),
    )
