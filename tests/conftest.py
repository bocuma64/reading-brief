import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

import config
import db


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "PROFILE_PATH", tmp_path / "profile.json")
    connection = db.get_connection()
    db.init_db(connection)
    yield connection
    connection.close()


@pytest.fixture
def client(conn, monkeypatch):
    import app as app_module

    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client
