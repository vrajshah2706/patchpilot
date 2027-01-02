import pytest

from app.analysis.diff_parser import parse_changed_file
from app.analysis.file_filter import SkipReason
from app.analysis.source_fetcher import fetch_sources, verify_patch_matches_source
from app.services.github_service import (
    GitHubFileNotText,
    GitHubFileTooLarge,
    GitHubNotFoundError,
    GitHubRateLimitError,
)
from app.tests.helpers import make_file

# new file content is: line 1 "a" (context), line 2 "b" (added)
PATCH = "@@ -1 +1,2 @@\n a\n+b"


class FakeProvider:
    def __init__(self, results: dict):
        self.results = results  # path -> text, or an exception to raise
        self.calls: list[tuple[str, str]] = []

    def get_file_content(self, installation_id, full_name, path, ref):
        self.calls.append((path, ref))
        result = self.results[path]
        if isinstance(result, Exception):
            raise result
        return result


def patched_file(path: str = "a.py"):
    return parse_changed_file(
        {
            "filename": path,
            "status": "modified",
            "additions": 1,
            "deletions": 0,
            "patch": PATCH,
        }
    )


def test_successful_files_are_returned_and_fetched_at_head_sha():
    provider = FakeProvider({"a.py": "x = 1"})

    bundle = fetch_sources(provider, 1, "o/r", "HEAD1", (make_file("a.py"),))

    assert bundle.sources == {"a.py": "x = 1"}
    assert bundle.skipped == ()
    assert provider.calls == [("a.py", "HEAD1")]


def test_unreadable_files_are_recorded_not_fatal():
    provider = FakeProvider(
        {
            "ok.py": "pass",
            "big.py": GitHubFileTooLarge("big"),
            "bin.py": GitHubFileNotText("bin"),
            "gone.py": GitHubNotFoundError("gone"),
        }
    )
    files = tuple(make_file(p) for p in provider.results)

    bundle = fetch_sources(provider, 1, "o/r", "h", files)

    assert list(bundle.sources) == ["ok.py"]
    assert dict(bundle.skipped) == {
        "big.py": SkipReason.CONTENT_TOO_LARGE,
        "bin.py": SkipReason.NOT_TEXT,
        "gone.py": SkipReason.FETCH_FAILED,
    }


def test_rate_limit_propagates():
    provider = FakeProvider({"a.py": GitHubRateLimitError("limit")})
    with pytest.raises(GitHubRateLimitError):
        fetch_sources(provider, 1, "o/r", "h", (make_file("a.py"),))


def test_verify_accepts_matching_source():
    assert verify_patch_matches_source(patched_file(), "a\nb")


def test_verify_accepts_trailing_newline():
    assert verify_patch_matches_source(patched_file(), "a\nb\n")


def test_verify_rejects_one_line_shift():
    assert not verify_patch_matches_source(patched_file(), "x\na\nb")


def test_verify_rejects_changed_text():
    assert not verify_patch_matches_source(patched_file(), "a\nDIFFERENT")


def test_verify_rejects_line_number_past_end():
    assert not verify_patch_matches_source(patched_file(), "a")


def test_verify_passes_when_there_are_no_added_lines():
    assert verify_patch_matches_source(make_file("a.py"), "anything")


def test_fetch_sources_skips_file_whose_source_does_not_match_patch():
    provider = FakeProvider({"a.py": "a\nDIFFERENT", "ok.py": "pass"})

    bundle = fetch_sources(
        provider, 1, "o/r", "h", (patched_file("a.py"), make_file("ok.py"))
    )

    assert list(bundle.sources) == ["ok.py"]
    assert bundle.skipped == (("a.py", SkipReason.SOURCE_MISMATCH),)
