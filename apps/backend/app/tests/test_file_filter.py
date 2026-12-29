import pytest

from app.analysis.diff_parser import ChangedFile
from app.analysis.file_filter import (
    MAX_CHANGED_LINES_PER_FILE,
    SkipReason,
    build_review_plan,
    is_reviewable,
    skip_reason,
)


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


def test_normal_python_file_is_reviewable():
    assert is_reviewable(make_file())
    assert skip_reason(make_file()) is None


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        (make_file(status="removed"), SkipReason.REMOVED),
        (make_file(path="logo.png", has_patch=False), SkipReason.NO_PATCH),
        (make_file(path="README.md"), SkipReason.UNSUPPORTED_LANGUAGE),
        (make_file(path="package-lock.json"), SkipReason.UNSUPPORTED_LANGUAGE),
        (make_file(path="alembic/migrations/001_init.py"), SkipReason.EXCLUDED_PATH),
        (make_file(path="node_modules/x/y.py"), SkipReason.EXCLUDED_PATH),
        (make_file(path="app/api_pb2.py"), SkipReason.EXCLUDED_PATH),
        (
            make_file(additions=MAX_CHANGED_LINES_PER_FILE, deletions=1),
            SkipReason.TOO_LARGE,
        ),
    ],
)
def test_skip_reasons(file, expected):
    assert skip_reason(file) is expected
    assert not is_reviewable(file)


def test_size_limit_is_inclusive_at_the_boundary():
    at_limit = make_file(additions=MAX_CHANGED_LINES_PER_FILE, deletions=0)
    assert is_reviewable(at_limit)


def test_directory_names_only_match_whole_path_parts():
    # "build" is excluded as a directory, but a file called build.py is fine
    assert is_reviewable(make_file(path="app/build.py"))
    assert not is_reviewable(make_file(path="build/app.py"))


def test_removed_wins_over_other_reasons():
    # reason ordering: the most fundamental reason is the one recorded
    file = make_file(path="README.md", status="removed")
    assert skip_reason(file) is SkipReason.REMOVED


def test_plan_splits_reviewed_and_skipped_and_records_reasons():
    files = [
        make_file("a.py"),
        make_file("logo.png", has_patch=False),
        make_file("b.py"),
    ]

    plan = build_review_plan(files)

    assert [f.path for f in plan.to_review] == ["a.py", "b.py"]
    assert plan.skipped == (("logo.png", SkipReason.NO_PATCH),)
    assert not plan.truncated


def test_plan_truncates_at_file_cap_and_says_so():
    files = [make_file(f"f{i}.py") for i in range(25)]

    plan = build_review_plan(files, max_files=20)

    assert len(plan.to_review) == 20
    assert plan.truncated
    assert len(plan.skipped) == 5
    assert all(reason is SkipReason.OVER_FILE_LIMIT for _, reason in plan.skipped)


def test_unreviewable_files_alone_do_not_count_as_truncation():
    files = [make_file(f"doc{i}.md") for i in range(30)]

    plan = build_review_plan(files, max_files=20)

    assert plan.to_review == ()
    assert not plan.truncated  # nothing reviewable was cut
