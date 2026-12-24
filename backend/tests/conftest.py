"""Pytest fixtures: isolated temporary SQLite DB with official dataset seeded once per session."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = BACKEND_DIR.parent / "scripts"
for p in (str(BACKEND_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

# Configure test env BEFORE importing app
_TMP_DB = Path(tempfile.gettempdir()) / f"twiggy_genie_test_{os.getpid()}.db"
os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-twiggy-genie-2026"
os.environ["MCP_ALLOWED_HOSTS"] = "twiggy-genie-api-t63u.onrender.com"
os.environ["SIM_ACCEPTED_AFTER_SECONDS"] = "15"
os.environ["SIM_PREPARING_AFTER_SECONDS"] = "35"
os.environ["SIM_OUT_FOR_DELIVERY_AFTER_SECONDS"] = "65"
os.environ["SIM_DELIVERED_AFTER_SECONDS"] = "105"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database import Base, engine  # noqa: E402
from app.guardrails.rate_limit import rate_limiter  # noqa: E402
from app.main import app  # noqa: E402
from seed_database import seed_database  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database(create_demo_user=True)
    yield
    engine.dispose()
    if _TMP_DB.exists():
        try:
            _TMP_DB.unlink()
        except OSError:
            pass


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    rate_limiter.reset()
    yield


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_eval_token(client: TestClient, *, diet="veg", allergens=None, city="Bengaluru", budget=None) -> str:
    payload = {"diet": diet, "allergens": allergens or [], "city": city}
    if budget is not None:
        payload["budget"] = budget
    resp = client.post("/api/eval/token", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "token" in data and isinstance(data["token"], str)
    return data["token"]
