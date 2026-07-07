import os
import sys

import pytest
from fastapi.testclient import TestClient

# Make sure `app` package is importable regardless of where pytest is run from.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Use a dedicated SQLite file for tests, set BEFORE importing the app so
# app.config picks it up.
os.environ["DATABASE_URL"] = "sqlite:///./test_payments.db"
os.environ["WEBHOOK_SECRET"] = "test_secret"

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_database():
    """Give every test function a clean set of tables."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    return TestClient(app)
