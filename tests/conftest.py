"""Кожен тест отримує свіжу базу у тимчасовому каталозі і два ключі (щоб перевірити ізоляцію даних).
Open Library підміняється локальною заглушкою, тож тести не ходять в інтернет."""
import os
import tempfile

os.environ["BOOKSHELF_DB"] = os.path.join(tempfile.mkdtemp(prefix="bookshelf-test-"), "test.db")
os.environ["BOOKSHELF_CORS_ORIGINS"] = "https://example.test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from bookshelf import db  # noqa: E402
from bookshelf.auth import create_key  # noqa: E402
from bookshelf.config import settings  # noqa: E402
from bookshelf.main import app  # noqa: E402
from bookshelf.ratelimit import limiter  # noqa: E402


@pytest.fixture()
def client():
    if os.path.exists(settings.db_path):
        os.remove(settings.db_path)
    db.init_db()
    limiter.reset()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def keys(client):
    conn = db.connect()
    _, a = create_key(conn, "alice", 100)
    _, b = create_key(conn, "bob", 3)
    conn.close()
    return {"X-API-Key": a}, {"X-API-Key": b}
