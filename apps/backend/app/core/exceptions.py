class RepositoryNotFound(Exception):
    """Repo doesn't exist, isn't yours, or isn't reachable through your installations.
    Deliberately one error for all three, so responses never reveal which."""


class RepositoryAlreadyConnected(Exception):
    """Another PatchPilot user has already connected this GitHub repository."""
