import os

import pytest


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.fail("Set DATABASE_URL to an empty Postgres database. The tests clear its tables.")
    return url
