"""
Sync stored PRs with GitHub's current list of OPEN pull requests.
"""

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import PullRequest

# Updates and Inserts pull requests into the db


def upsert_pull_requests(db: Session, repository_id, pulls: list[dict]) -> None:
    if pulls:
        # Insert
        rows = [
            {
                "repository_id": repository_id,
                "number": p["number"],
                "title": p["title"],
                "head_sha": p["head"]["sha"],
                "base_sha": p["base"]["sha"],
                "state": p["state"],
            }
            for p in pulls
        ]
        stmt = insert(PullRequest).values(rows)
        # Update
        stmt = stmt.on_conflict_do_update(
            constraint="uq_pull_requests_repository_id_number",
            set_={
                c: stmt.excluded[c] for c in ("title", "head_sha", "base_sha", "state")
            },
        )
        db.execute(stmt)

    # Anything we stored as open that GitHub no longer lists is closed (or merged).
    # This runs even when `pulls` is empty: "no open PRs" is a valid answer.
    # NOTE: list_open_pulls stops at 1000 PRs, so on a repo bigger than that this
    # would wrongly close the rest. Acceptable for an MVP.
    db.execute(
        update(PullRequest)
        .where(
            PullRequest.repository_id == repository_id,
            PullRequest.state == "open",
            PullRequest.number.not_in([p["number"] for p in pulls]),
        )
        .values(state="closed")
    )
    db.commit()
