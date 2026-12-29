import pytest

from app.analysis.diff_parser import (
    DiffParseError,
    LineKind,
    parse_changed_file,
    parse_patch,
)

SAMPLE = "\n".join(
    [
        "@@ -1,4 +1,5 @@",
        " import os",
        "-x = 1",
        "+x = 2",
        "+y = 3",
        " print(x)",
        " print(os)",
    ]
)


def lines_of(patch: str, kind: LineKind):
    return [
        line for hunk in parse_patch(patch) for line in hunk.lines if line.kind is kind
    ]


def test_sample_diff_gets_correct_line_numbers():
    hunks = parse_patch(SAMPLE)

    assert len(hunks) == 1
    added = lines_of(SAMPLE, LineKind.ADDED)
    deleted = lines_of(SAMPLE, LineKind.DELETED)
    context = lines_of(SAMPLE, LineKind.CONTEXT)
    assert [(line.new_number, line.text) for line in added] == [
        (2, "x = 2"),
        (3, "y = 3"),
    ]
    assert [(line.old_number, line.text) for line in deleted] == [(2, "x = 1")]
    assert [line.new_number for line in context] == [1, 4, 5]


def test_added_lines_have_no_old_number_and_deleted_have_no_new_number():
    assert all(line.old_number is None for line in lines_of(SAMPLE, LineKind.ADDED))
    assert all(line.new_number is None for line in lines_of(SAMPLE, LineKind.DELETED))


def test_new_file():
    patch = "@@ -0,0 +1,2 @@\n+a\n+b"
    hunk = parse_patch(patch)[0]

    assert (hunk.old_start, hunk.old_count) == (0, 0)
    assert [line.new_number for line in hunk.lines] == [1, 2]


def test_deleted_file():
    patch = "@@ -1,2 +0,0 @@\n-a\n-b"
    hunk = parse_patch(patch)[0]

    assert (hunk.new_start, hunk.new_count) == (0, 0)
    assert [line.old_number for line in hunk.lines] == [1, 2]
    assert all(line.kind is LineKind.DELETED for line in hunk.lines)


def test_counters_reset_for_each_hunk():
    patch = "\n".join(
        [
            "@@ -1,2 +1,2 @@",
            " a",
            "-b",
            "+B",
            "@@ -10,2 +10,3 @@",
            " x",
            "+new",
            " y",
        ]
    )

    added = lines_of(patch, LineKind.ADDED)

    assert [line.new_number for line in added] == [2, 11]
    assert len(parse_patch(patch)) == 2


def test_no_newline_marker_is_ignored():
    patch = (
        "@@ -1 +1 @@\n"
        "-a\n"
        "\\ No newline at end of file\n"
        "+b\n"
        "\\ No newline at end of file"
    )
    hunk = parse_patch(patch)[0]

    assert len(hunk.lines) == 2
    assert [line.text for line in hunk.lines] == ["a", "b"]


def test_content_starting_with_plus_or_minus_is_judged_by_first_char_only():
    patch = "@@ -1 +1 @@\n--- a\n+++ b"
    deleted = lines_of(patch, LineKind.DELETED)
    added = lines_of(patch, LineKind.ADDED)

    assert deleted[0].text == "-- a"
    assert added[0].text == "++ b"


def test_omitted_count_means_one():
    hunk = parse_patch("@@ -5 +5 @@\n-a\n+b")[0]
    assert (hunk.old_count, hunk.new_count) == (1, 1)


def test_section_text_after_header_is_kept():
    hunk = parse_patch("@@ -1,2 +1,2 @@ def foo():\n a\n b")[0]
    assert hunk.section == "def foo():"


def test_blank_context_line_and_trailing_newline():
    patch = "@@ -1,3 +1,3 @@\n a\n \n b\n"  # the " " line is an empty source line
    lines = parse_patch(patch)[0].lines

    assert len(lines) == 3  # trailing newline did not add a fourth
    assert lines[1].text == ""
    assert lines[1].kind is LineKind.CONTEXT


@pytest.mark.parametrize("patch", [None, ""])
def test_missing_patch_has_no_hunks(patch):
    assert parse_patch(patch) == ()


@pytest.mark.parametrize(
    "patch",
    [
        "@@ nonsense @@\n+a",  # malformed header
        "+a\n+b",  # content before any header
        "@@ -1,3 +1,3 @@\n a\n b",  # header promises 3 lines, only 2 present
        "@@ -1 +1 @@\n?weird",  # unknown marker
    ],
)
def test_malformed_patches_raise(patch):
    with pytest.raises(DiffParseError):
        parse_patch(patch)


def test_parse_changed_file_from_github_item():
    item = {
        "filename": "app/x.py",
        "status": "modified",
        "additions": 2,
        "deletions": 1,
        "patch": SAMPLE,
    }
    changed = parse_changed_file(item)

    assert changed.path == "app/x.py"
    assert changed.has_patch
    assert changed.changed_lines == 3
    assert changed.added_line_numbers() == {2, 3}
    assert changed.previous_path is None


def test_parse_changed_file_without_patch():
    changed = parse_changed_file({"filename": "logo.png", "status": "added"})

    assert not changed.has_patch
    assert changed.hunks == ()
    assert changed.added_line_numbers() == set()
