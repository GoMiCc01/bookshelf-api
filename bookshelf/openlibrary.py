"""Клієнт Open Library (https://openlibrary.org/developers/api): зовнішнє джерело даних про книжки.

Ключ для Open Library не потрібен. Кожна відповідь кешується в таблиці ol_cache на OPENLIBRARY_CACHE_TTL
(типово добу), щоб не смикати чужий сервіс тими самими запитами.

Що буде, якщо Open Library недоступна (таймаут, помилка мережі, відповідь 5xx):
  * є запис у кеші, навіть застарілий: віддаємо його і позначаємо source="stale-cache";
  * кешу немає: ExternalUnavailable, яке API перетворює на 503 з поясненням.
Решта API (полиця, нотатки, статистика) від Open Library не залежить і працює далі.
"""
import json
import sqlite3
import time
from urllib.parse import urlencode

import httpx

from .config import settings
from .version import VERSION

USER_AGENT = f"BookshelfAPI/{VERSION} (course project; +https://github.com/GoMiCc01/bookshelf-api)"
COVER_URL = "https://covers.openlibrary.org/b/id/{}-M.jpg"


class ExternalUnavailable(Exception):
    pass


class NotFound(Exception):
    pass


def fetch(conn: sqlite3.Connection, path: str, params: dict | None = None) -> tuple[dict, str]:
    """Повертає (json, джерело), де джерело: cache | live | stale-cache."""
    url = path + ("?" + urlencode(params) if params else "")
    row = conn.execute("SELECT body, fetched_at FROM ol_cache WHERE url = ?", (url,)).fetchone()
    if row and time.time() - row["fetched_at"] < settings.cache_ttl:
        return json.loads(row["body"]), "cache"
    try:
        r = httpx.get(settings.openlibrary_url + url, timeout=settings.openlibrary_timeout,
                      headers={"User-Agent": USER_AGENT}, follow_redirects=True)
        if r.status_code == 404:
            raise NotFound(url)
        r.raise_for_status()
        data = r.json()
    except NotFound:
        raise
    except (httpx.HTTPError, ValueError) as e:
        if row:
            return json.loads(row["body"]), "stale-cache"
        raise ExternalUnavailable(f"Open Library недоступна: {type(e).__name__}") from e
    conn.execute("INSERT OR REPLACE INTO ol_cache (url, body, fetched_at) VALUES (?, ?, ?)",
                 (url, json.dumps(data), time.time()))
    conn.commit()
    return data, "live"


def _doc_to_book(doc: dict) -> dict:
    isbns = doc.get("isbn") or []
    isbn13 = next((i for i in isbns if len(i) == 13), isbns[0] if isbns else None)
    return {
        "olid": doc.get("key"),
        "title": doc.get("title"),
        "authors": ", ".join(doc.get("author_name") or []),
        "publish_year": doc.get("first_publish_year"),
        "pages": doc.get("number_of_pages_median"),
        "isbn": isbn13,
        "cover_url": COVER_URL.format(doc["cover_i"]) if doc.get("cover_i") else None,
        "editions": doc.get("edition_count"),
    }


SEARCH_FIELDS = "key,title,author_name,first_publish_year,cover_i,isbn,number_of_pages_median,edition_count"


def search(conn: sqlite3.Connection, q: str | None = None, author: str | None = None, limit: int = 10):
    params = {"fields": SEARCH_FIELDS, "limit": limit}
    if q:
        params["q"] = q
    if author:
        params["author"] = author
    data, source = fetch(conn, "/search.json", params)
    return {"total": data.get("numFound", 0), "source": source,
            "items": [_doc_to_book(d) for d in data.get("docs", [])]}


def by_isbn(conn: sqlite3.Connection, isbn: str) -> tuple[dict, str]:
    """Видання за ISBN; імена авторів дотягуються окремими запитами (теж через кеш)."""
    ed, source = fetch(conn, f"/isbn/{isbn}.json")
    works = ed.get("works") or [{}]
    author_keys = [a["key"] for a in ed.get("authors", []) if a.get("key")]
    if not author_keys and works[0].get("key"):
        # у частини видань автори вказані лише в описі твору (work), а не видання
        try:
            work = fetch(conn, works[0]["key"] + ".json")[0]
            author_keys = [a["author"]["key"] for a in work.get("authors", []) if a.get("author", {}).get("key")]
        except (NotFound, ExternalUnavailable):
            pass
    names = []
    for a in [{"key": k} for k in author_keys][:5]:
        try:
            names.append(fetch(conn, a["key"] + ".json")[0].get("name", ""))
        except (NotFound, ExternalUnavailable):
            pass
    year = None
    for token in str(ed.get("publish_date", "")).replace(",", " ").split():
        if token.isdigit() and len(token) == 4:
            year = int(token)
    covers = [c for c in ed.get("covers", []) if c and c > 0]
    return {
        "olid": works[0].get("key"),
        "title": ed.get("title"),
        "authors": ", ".join(n for n in names if n),
        "publish_year": year,
        "pages": ed.get("number_of_pages"),
        "isbn": isbn,
        "cover_url": COVER_URL.format(covers[0]) if covers else None,
    }, source
