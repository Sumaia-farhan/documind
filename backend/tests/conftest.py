import os
import tempfile

os.environ["APP_ENV"] = "test"
os.environ.setdefault("MONGODB_DB", "documind_test")
os.environ["UPLOAD_ROOT"] = tempfile.mkdtemp(prefix="documind-test-")
os.environ.setdefault("JWT_SECRET", "test-only-secret-" + "x" * 40)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.connection import get_client, get_db  # noqa: E402
from app.database.indexes import create_indexes  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"
PASSWORD = "correct-horse-1"


@pytest.fixture(autouse=True)
def no_real_ai():
    # Default: no provider configured, exactly like a fresh checkout without an API key.
    from app.ai.providers.base import set_provider_override
    from tests.fakes import FakeProvider

    set_provider_override(FakeProvider(available=False))
    yield
    set_provider_override(None)


@pytest.fixture
def fake_ai():
    from app.ai.providers.base import set_provider_override
    from tests.fakes import FakeProvider

    provider = FakeProvider()
    set_provider_override(provider)
    return provider


@pytest.fixture(autouse=True)
def clean_db():
    db = get_db()
    assert db.name.endswith("_test"), "tests must never run against a real database"
    get_client().drop_database(db.name)
    create_indexes(db)
    yield


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def signup(client):
    """Register + log in a user; returns the Authorization header."""

    def _signup(email: str, name: str = "Test User") -> dict:
        r = client.post(f"{API}/auth/register", json={"email": email, "password": PASSWORD, "fullName": name})
        assert r.status_code == 201, r.text
        r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['data']['accessToken']}"}

    return _signup
