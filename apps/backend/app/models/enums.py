"""
All enum type declaration 
"""
from enum import Enum

from sqlalchemy import Enum as SAEnum


class ReviewStatus(str,Enum):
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

def str_enum(enum_cls: type[Enum], name:str) -> SAEnum:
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




