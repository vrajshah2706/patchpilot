"""
Decide which changed files are worth reviewing,
and record why the others aren't.
"""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePosixPath

from app.analysis.diff_parser import ChangedFile

# Limits live in named constant so benchmark can reference them
SUPPORTED_EXTENSIONS = frozenset({".py"})
MAX_CHANGED_LINES_PER_FILE = 500
MAX_FILES_PER_REVIEW = 20
EXCLUDED_DIR_PARTS = frozenset(
    {
        "migrations",
        "node_modules",
        "vendor",
        "venv",
        ".venv",
        "site-packages",
        "__pycache__",
        "dist",
        "build",
    }
)
EXCLUDED_SUFFIXES = (".min.js", "_pb2.py", "_pb2_grpc.py")  # generated code


class SkipReason(StrEnum):
    REMOVED = "removed"
    NO_PATCH = "no_patch"
    UNSUPPORTED_LANGUAGE = "unsupported_language"
    EXCLUDED_PATH = "excluded_path"
    TOO_LARGE = "too_large"
    OVER_FILE_LIMIT = "over_file_limit"
    PARSE_ERROR = "parse_error"  # recorded by the orchestrator when parse_patch raises
    CONTENT_TOO_LARGE = "content_too_large"
    NOT_TEXT = "not_text"
    FETCH_FAILED = "fetch_failed"
    SOURCE_MISMATCH = "source_mismatch"


@dataclass(frozen=True, slots=True)
class ReviewPlan:
    to_review: tuple[ChangedFile, ...]
    skipped: tuple[tuple[str, SkipReason], ...]  # (path, reason)
    truncated: bool  # True if the file cap cut files that were otherwise reviewable


def skip_reason(file: ChangedFile) -> SkipReason | None:
    """None means the file should be reviewed."""
    if file.status == "removed":
        return SkipReason.REMOVED
    if not file.has_patch:
        return SkipReason.NO_PATCH

    path = PurePosixPath(file.path)
    if path.suffix not in SUPPORTED_EXTENSIONS:
        return SkipReason.UNSUPPORTED_LANGUAGE
    if file.path.endswith(EXCLUDED_SUFFIXES) or EXCLUDED_DIR_PARTS & set(
        path.parts[:-1]
    ):
        return SkipReason.EXCLUDED_PATH
    if file.changed_lines > MAX_CHANGED_LINES_PER_FILE:
        return SkipReason.TOO_LARGE
    return None


def is_reviewable(file: ChangedFile) -> bool:
    return skip_reason(file) is None


def build_review_plan(
    files: list[ChangedFile], *, max_files: int = MAX_FILES_PER_REVIEW
) -> ReviewPlan:
    to_review: list[ChangedFile] = []
    skipped: list[tuple[str, SkipReason]] = []
    truncated = False

    for file in files:
        reason = skip_reason(file)
        if reason is None and len(to_review) >= max_files:
            reason, truncated = SkipReason.OVER_FILE_LIMIT, True
        if reason is None:
            to_review.append(file)
        else:
            skipped.append((file.path, reason))

    return ReviewPlan(tuple(to_review), tuple(skipped), truncated)
