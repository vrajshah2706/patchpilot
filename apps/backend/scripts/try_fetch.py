"""
Manual smoke test: fetch a PR's reviewable files at its head commit.
Not part of the test suite.

Usage (from apps/backend):
    python -m scripts.try_fetch <installation_id> <owner/repo> <pr_number>
"""

import sys

from app.analysis.diff_parser import DiffParseError, parse_changed_file
from app.analysis.file_filter import SkipReason, build_review_plan
from app.analysis.source_fetcher import fetch_sources
from app.services.github_service import get_github_client


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(
            "usage: python -m scripts.try_fetch "
            "<installation_id> <owner/repo> <pr_number>"
        )

    installation_id, full_name, number = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    client = get_github_client()

    pull = client.get_pull(installation_id, full_name, number)
    head_sha = pull["head"]["sha"]
    print(f"PR #{number}: {pull['title']}  (head {head_sha[:7]})")

    files, skipped = [], []
    for item in client.list_pull_files(installation_id, full_name, number):
        try:
            files.append(parse_changed_file(item))
        except DiffParseError:
            skipped.append((item["filename"], SkipReason.PARSE_ERROR))

    plan = build_review_plan(files)
    bundle = fetch_sources(client, installation_id, full_name, head_sha, plan.to_review)

    print("\nFetched:")
    for path, text in bundle.sources.items():
        print(f"  {path}: {len(text.splitlines())} lines")

    print("\nSkipped:")
    for path, reason in [*skipped, *plan.skipped, *bundle.skipped]:
        print(f"  {path}: {reason.value}")
    if plan.truncated:
        print(
            f"\n(truncated: only the first "
            f"{len(plan.to_review)} "
            "reviewable files were kept)"
        )


if __name__ == "__main__":
    main()
