"""
Parse GitHub's per-file 'patch' text into typed, immutable structured.
    - Pure: no I/O.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

# Hunk Regex
# "@@ -old_start[,old_count] +new_start[,new_count] @@ optional section text"
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@ ?(.*)$")


class DiffParseError(ValueError):
    """The patch text is not a valid unified diff."""


# Categorises each line inside a diff hunkclass LineKind(str, Enum):
class LineKind(StrEnum):
    ADDED = "added"
    DELETED = "deleted"
    CONTEXT = "context"


# Represents a single line in a hunk:
@dataclass(frozen=True, slots=True)
class DiffLine:
    kind: LineKind
    old_number: int | None  # None for added lines
    new_number: int | None  # None for deleted lines
    text: str  # without the leading +/-/space marker


# Represents a contiguous changed section
@dataclass(frozen=True, slots=True)
class Hunk:
    old_start: int
    old_count: int
    new_start: int
    new_count: int
    section: str  # text after the second @@, usually the enclosing function/class
    lines: tuple[DiffLine, ...]


# Summarises one file in a PR
@dataclass(frozen=True, slots=True)
class ChangedFile:
    path: str
    status: str  # added | modified | removed | renamed
    previous_path: str | None
    additions: int
    deletions: int
    has_patch: bool  # False for binary or oversized diffs
    hunks: tuple[Hunk, ...]

    @property
    def changed_lines(self) -> int:
        return self.additions + self.deletions

    def added_lines(self) -> list[DiffLine]:
        return [
            line
            for hunk in self.hunks
            for line in hunk.lines
            if line.kind is LineKind.ADDED
        ]

    def added_line_numbers(self) -> set[int]:
        """New file line numbers of added lines.
        The validator checks findings against this.
        """
        return {n.new_number for n in self.added_lines()}


def _build_hunk(header: re.Match[str], lines: list[DiffLine]) -> Hunk:
    # An omitted count means 1, not 0: "@@ -5 +5 @@" is a one-line hunk.
    old_count = int(header[2]) if header[2] is not None else 1
    new_count = int(header[4]) if header[4] is not None else 1

    seen_old = sum(1 for line in lines if line.kind is not LineKind.ADDED)
    seen_new = sum(1 for line in lines if line.kind is not LineKind.DELETED)

    if (seen_old, seen_new) != (old_count, new_count):
        raise DiffParseError(
            f"Hunk {header[0]!r} promises {old_count}/{new_count} lines "
            f"but contains {seen_old}/{seen_new}"
        )

    return Hunk(
        old_start=int(header[1]),
        old_count=old_count,
        new_start=int(header[3]),
        new_count=new_count,
        section=header[5].strip(),
        lines=tuple(lines),
    )


def parse_patch(patch: str | None) -> tuple[Hunk, ...]:
    """Parse one file's patch text. None or empty means no hunks"""
    if not patch:
        return ()

    raw_lines = patch.split("\n")
    if raw_lines[-1] == "":  # a trailing new line is not an extra blank line
        raw_lines.pop()

    hunks: list[Hunk] = []
    header: re.Match[str] | None = None
    lines: list[DiffLine] = []
    old_no = new_no = 0

    # Tracks old_no and new_no line counters as it walks through lines.
    for raw in raw_lines:
        # every content line start with +, - or space, never "@@"
        if raw.startswith("@@"):
            match = HUNK_RE.match(raw)
            if match is None:
                raise DiffParseError(f"Malformed hunk header: {raw!r}")
            if header is not None:
                hunks.append(_build_hunk(header, lines))
            header, lines = match, []
            old_no, new_no = int(match[1]), int(match[3])

            continue

        if header is None:
            raise DiffParseError("Patch content found before the first hunk header")

        marker, text = raw[:1], raw[1:]  # look at first character only
        if marker == "+":
            lines.append(DiffLine(LineKind.ADDED, None, new_no, text))
            new_no += 1
        elif marker == "-":
            lines.append(DiffLine(LineKind.DELETED, old_no, None, text))
            old_no += 1
        # "" = a context line whose trailing space was stripped
        elif marker in (" ", ""):
            lines.append(DiffLine(LineKind.CONTEXT, old_no, new_no, text))
            old_no += 1
            new_no += 1
        elif marker == "\\":  # "\ No newline at end of file": not a real line
            continue
        else:
            raise DiffParseError(f"Unexpected line in hunk: {raw!r}")

    if header is not None:
        hunks.append(_build_hunk(header, lines))

    return tuple(hunks)


def parse_changed_file(item: dict[str, Any]) -> ChangedFile:
    """Build a ChangedFile from one item of GitHub's `pulls/{n}/files` response."""
    patch = item.get("patch")

    return ChangedFile(
        path=item["filename"],
        status=item["status"],
        previous_path=item.get("previous_filename"),
        additions=item.get("additions", 0),
        deletions=item.get("deletions", 0),
        has_patch=bool(patch),
        hunks=parse_patch(patch),
    )
