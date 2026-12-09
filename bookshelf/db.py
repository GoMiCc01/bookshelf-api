"""SQLite: схема і з'єднання. Одне з'єднання на запит, закривається після відповіді."""
import sqlite3
from pathlib import Path

from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS api_keys (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    key_hash    TEXT NOT NULL UNIQUE,          -- SHA-256 від ключа, сам ключ не зберігається
    prefix      TEXT NOT NULL,                 -- перші символи, щоб відрізняти ключі в списку
    rate_limit  INTEGER NOT NULL,              -- запитів за хвилину
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    revoked_at  TEXT
);

CREATE TABLE IF NOT EXISTS books (
    id           INTEGER PRIMARY KEY,
    key_id       INTEGER NOT NULL REFERENCES api_keys(id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    authors      TEXT NOT NULL DEFAULT '',
    isbn         TEXT,
    olid         TEXT,                          -- ідентифікатор твору в Open Library, напр. /works/OL45804W
    cover_url    TEXT,
    pages        INTEGER,
    publish_year INTEGER,
    status       TEXT NOT NULL DEFAULT 'want' CHECK (status IN ('want','reading','finished','abandoned')),
    rating       INTEGER CHECK (rating BETWEEN 1 AND 5),
    current_page INTEGER NOT NULL DEFAULT 0,
    started_on   TEXT,
    finished_on  TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at   TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_books_key ON books(key_id, status);

CREATE TABLE IF NOT EXISTS notes (
    id          INTEGER PRIMARY KEY,
    book_id     INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL DEFAULT 'note' CHECK (kind IN ('note','quote')),
    text        TEXT NOT NULL,
    page        INTEGER,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS idx_notes_book ON notes(book_id);

-- журнал запитів: хто (ключ), коли, куди і з яким результатом
CREATE TABLE IF NOT EXISTS request_log (
    id          INTEGER PRIMARY KEY,
    ts          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    key_id      INTEGER,                       -- NULL: службовий ендпоінт або запит без валідного ключа
    method      TEXT NOT NULL,
    path        TEXT NOT NULL,
    status      INTEGER NOT NULL,
    duration_ms REAL NOT NULL,
    client_ip   TEXT
);
CREATE INDEX IF NOT EXISTS idx_log_key ON request_log(key_id, id);

-- кеш відповідей Open Library: ключ = шлях запиту з параметрами
CREATE TABLE IF NOT EXISTS ol_cache (
    url         TEXT PRIMARY KEY,
    body        TEXT NOT NULL,
    fetched_at  REAL NOT NULL
);
"""


def init_db(path: str | None = None) -> None:
    path = path or settings.db_path
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or settings.db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    """Залежність FastAPI: з'єднання живе рівно один запит."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()
