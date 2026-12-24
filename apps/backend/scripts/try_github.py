"""Manual smoke test against real GitHub. Not part of the test suite.

Usage (from apps/backend):
    python -m scripts.try_github <installation_id> <owner/repo>
"""

import sys

from app.services.github_service import get_github_client


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: python -m scripts.try_github <installation_id> <owner/repo>")

    installation_id, full_name = int(sys.argv[1]), sys.argv[2]
    client = get_github_client()

    repos = client.list_installation_repos(installation_id)
    print("Repos this installation can see:", [r["full_name"] for r in repos])

    for pr in client.list_open_pulls(installation_id, full_name):
        print(f"#{pr['number']}  {pr['title']}  (head {pr['head']['sha'][:7]})")



if __name__ == "__main__":
    main()