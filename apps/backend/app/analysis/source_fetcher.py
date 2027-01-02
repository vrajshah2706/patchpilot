"""
Fetch full file contents at the PR head commit, recording files we can't read.
- What do we do when a file fails
"""

import logging
from dataclasses import dataclass
from typing import Protocol

from app.analysis.diff_parser import ChangedFile
from app.analysis.file_filter import SkipReason
from app.services.github_service import (
    GitHubFileError,
    GitHubFileNotText,
    GitHubFileTooLarge,
    GitHubNotFoundError,
)

logger = logging.getLogger(__name__)


# Every object that acts as a SourceProvider must have
# a method name get_file_content()
class SourceProvider(Protocol):
    def get_file_content(
        self, installation_id: int, full_name: str, path: str, ref: str
    ) -> str: ...


@dataclass(frozen=True, slots=True)
class SourceBundle:
    # Maps fetch file path to its full text content at head_sha
    sources: dict[str, str]  # path -> full file text at the head commit
    skipped: tuple[tuple[str, SkipReason], ...]


def fetch_sources(
    provider: SourceProvider,
    installation_id: int,
    full_name: str,
    head_sha: str,
    files: tuple[ChangedFile, ...],
) -> SourceBundle:
    sources: dict[str, str] = {}
    skipped: list[tuple[str, SkipReason]] = []

    for file in files:
        try:
            text = provider.get_file_content(
                installation_id, full_name, file.path, head_sha
            )
        except GitHubFileTooLarge:
            skipped.append((file.path, SkipReason.CONTENT_TOO_LARGE))
            continue
        except GitHubFileNotText:
            skipped.append((file.path, SkipReason.NOT_TEXT))
            continue
        except (GitHubNotFoundError, GitHubFileError):
            logger.warning("Could not fetch %s at %s", file.path, head_sha)
            skipped.append((file.path, SkipReason.FETCH_FAILED))
            continue

        if not verify_patch_matches_source(file, text):
            logger.warning(
                "Patch does not match source for %s at %s", file.path, head_sha
            )
            skipped.append((file.path, SkipReason.SOURCE_MISMATCH))
            continue

        sources[file.path] = text

    return SourceBundle(sources, tuple(skipped))


def verify_patch_matches_source(file: ChangedFile, source: str) -> bool:
    """Verify that the patch we got from GitHub matches the source
    we fetched from GitHub at the head commit."""

    source_lines = source.split("\n")

    for line in file.added_lines():
        number = line.new_number
        if number is None or not 1 <= number <= len(source_lines):
            return False
        if source_lines[number - 1] != line.text:  # 1 - based number -> 0 - based index
            return False
    return True
