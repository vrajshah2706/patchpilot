from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.exc import OperationalError

from app.db import get_db
from app.main import app


# wrapping test client in a fixture so that it can be used in multiple tests
# and in setup and teardown logic.
@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client
    # Runs after every test, even if it failed, so overrides never leak.
    app.dependency_overrides.clear()


@pytest.mark.integration
def test_health_ok(client: TestClient, migrated_engine: Engine):
    # Integration Test: needs the real postgres container running
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "message": "Database reachable"}


def test_health_returns_503_when_database_unavailable(client: TestClient):
    # creating a mock session that raises OperationalError when execute is called
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    # Override the get_db dependency to return the BrokenSession
    def broken_get_db():
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_get_db

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "message": "Database unavailable"}
