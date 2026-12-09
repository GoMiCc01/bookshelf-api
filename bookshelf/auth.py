"""Автентифікація ключем API у заголовку X-API-Key.

У базі зберігається лише SHA-256 від ключа: навіть якщо файл бази витече, самі ключі з нього не дістати.
Під час запиту ключ із заголовка хешується і шукається за хешем. Немає ключа або ключ невірний чи
відкликаний: відповідь 401. Кожен ключ бачить тільки свої книжки (поле key_id).
"""
import hashlib
import secrets
import sqlite3
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from fastapi.security import APIKeyHeader

from .config import settings
from .ratelimit import limiter
from .db import get_db

KEY_PREFIX = "bks_"
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Ключ API")


@dataclass
class ApiKey:
    id: int
    name: str
    rate_limit: int


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(24)


def create_key(conn: sqlite3.Connection, name: str, rate_limit: int | None = None) -> tuple[int, str]:
    """Створює ключ і повертає (id, ключ). Ключ показується один раз і більше ніде не зберігається."""
    raw = generate_key()
    cur = conn.execute(
        "INSERT INTO api_keys (name, key_hash, prefix, rate_limit) VALUES (?, ?, ?, ?)",
        (name, hash_key(raw), raw[:8], rate_limit or settings.default_rate_limit),
    )
    conn.commit()
    return cur.lastrowid, raw


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "API-Key"})


def require_key(request: Request, raw: str | None = Depends(api_key_header),
                conn: sqlite3.Connection = Depends(get_db)) -> ApiKey:
    if not raw:
        raise unauthorized("Потрібен ключ API в заголовку X-API-Key")
    row = conn.execute(
        "SELECT id, name, rate_limit FROM api_keys WHERE key_hash = ? AND revoked_at IS NULL",
        (hash_key(raw),),
    ).fetchone()
    if row is None:
        raise unauthorized("Невірний або відкликаний ключ API")
    key = ApiKey(id=row["id"], name=row["name"], rate_limit=row["rate_limit"])
    request.state.api_key = key          # для журналу запитів
    allowed, remaining, retry_after = limiter.hit(key.id, key.rate_limit)
    request.state.rate = (key.rate_limit, remaining)
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Перевищено ліміт {key.rate_limit} запитів за хвилину",
                            headers={"Retry-After": str(retry_after), "X-RateLimit-Limit": str(key.rate_limit),
                                     "X-RateLimit-Remaining": "0"})
    return key
