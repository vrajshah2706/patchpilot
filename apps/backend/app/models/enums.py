"""
- all enum type declaration
- Status transition function
"""

from enum import Enum

from sqlalchemy import Enum as SAEnum


class ReviewStatus(str, Enum):
    QUEUED = "queued"
    FETCHING = "fetching"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class FindingCategory(str, Enum):
    BUG = "bug"
    SECURITY = "security"
    PERFORMANCE = "performance"
    MAINTAINABILITY = "maintainability"


class FindingSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingSource(str, Enum):
    SEMGREP = "semgrep"
    LLM = "llm"


def str_enum(enum_cls: type[Enum], name: str) -> SAEnum:
    """Store an Enum as VARCHAR + CHECK constraint (not a native Postgres enum).

    - native_enum=False: native enums are painful to alter in migrations.
    - create_constraint=True: the DB rejects values outside the enum.
    - values_callable: store "queued", not "QUEUED".
    - length=32: headroom so a longer future value doesn't need a column change.
    """
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda e: [member.value for member in e],
    )


# Every state is a key; terminal states map to an empty set.
ALLOWED_TRANSITIONS: dict[ReviewStatus, frozenset[ReviewStatus]] = {
    ReviewStatus.QUEUED: frozenset({ReviewStatus.FETCHING, ReviewStatus.FAILED}),
    ReviewStatus.FETCHING: frozenset({ReviewStatus.ANALYZING, ReviewStatus.FAILED}),
    ReviewStatus.ANALYZING: frozenset({ReviewStatus.COMPLETED, ReviewStatus.FAILED}),
    ReviewStatus.COMPLETED: frozenset(),
    ReviewStatus.FAILED: frozenset(),
}


class InvalidStatusTransition(Exception):
    def __init__(self, current: ReviewStatus, target: ReviewStatus) -> None:
        super().__init__(
            f"Cannot move review from '{current.value}' to '{target.value}'"
        )
        self.current = current
        self.target = target


def can_transition(current: ReviewStatus, target: ReviewStatus) -> bool:
    return target in ALLOWED_TRANSITIONS[current]


# Review Status transition should go through this functions
def ensure_transition(current: ReviewStatus, target: ReviewStatus) -> ReviewStatus:
    """
    Return 'target' if the move is legal, otherwise raise.
    Usage: review.status = ensure_transition(review.status, ReviewStatus.FETCHING)
    """
    if not can_transition(current, target):
        raise InvalidStatusTransition(current, target)
    return target
