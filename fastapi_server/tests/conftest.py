"""Tests run against a TEST database only. They empty the tables first."""
import os

import psycopg2
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

load_dotenv()
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ADMIN_EMAIL", "admin@example.com")
os.environ.setdefault("ADMIN_PASSWORD", "Admin#12345")

from app.main import app  # noqa: E402
from scripts.create_admin import create_admin  # noqa: E402


@pytest.fixture(scope="session")
def client():
    url = os.environ["DATABASE_URL"]
    assert "test" in url.rsplit("/", 1)[-1], "Refusing to run tests on a database whose name does not contain 'test'."
    conn = psycopg2.connect(url)
    with conn, conn.cursor() as cur:
        cur.execute("TRUNCATE demand_predictions, ride_requests, queue_entries, drivers, users RESTART IDENTITY CASCADE")
    conn.close()
    create_admin()
    return TestClient(app)
