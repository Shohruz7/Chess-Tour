import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db  # noqa: E402
import seed  # noqa: E402
from app import app as flask_app  # noqa: E402

PASSWORD = seed.PASSWORD
TOKEN = "test-csrf-token"


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    """Every test gets its own freshly seeded database file."""
    path = str(tmp_path / "test.db")
    monkeypatch.setattr(db, "DB_PATH", path)
    seed.seed(path)
    return path


@pytest.fixture
def app():
    flask_app.config.update(TESTING=True)
    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(app):
    """login('player1') -> a test client logged in through the JSON API."""
    def _login(username):
        c = app.test_client()
        r = c.post("/api/login", json={"username": username, "password": PASSWORD})
        assert r.status_code == 200, r.get_json()
        return c
    return _login


def form_post(client, url, **data):
    """POST an HTML form with a valid CSRF token."""
    with client.session_transaction() as s:
        s["csrf_token"] = TOKEN
    return client.post(url, data={**data, "csrf_token": TOKEN})


def games(client, tournament_id):
    return client.get(f"/api/tournaments/{tournament_id}/games").get_json()
