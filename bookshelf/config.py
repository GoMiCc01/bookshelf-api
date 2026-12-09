"""Налаштування з змінних середовища, щоб той самий код працював локально і на сервері."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _list(name: str) -> list[str]:
    return [x.strip() for x in os.environ.get(name, "").split(",") if x.strip()]


@dataclass
class Settings:
    host: str = os.environ.get("BOOKSHELF_HOST", "127.0.0.1")
    port: int = int(os.environ.get("BOOKSHELF_PORT", "8001"))
    db_path: str = os.environ.get("BOOKSHELF_DB", str(ROOT / "data" / "bookshelf.db"))
    openlibrary_url: str = os.environ.get("OPENLIBRARY_URL", "https://openlibrary.org")
    openlibrary_timeout: float = float(os.environ.get("OPENLIBRARY_TIMEOUT", "15"))
    cache_ttl: int = int(os.environ.get("OPENLIBRARY_CACHE_TTL", str(24 * 3600)))
    default_rate_limit: int = int(os.environ.get("BOOKSHELF_RATE_LIMIT", "60"))   # запитів за хвилину
    cors_origins: list[str] = field(default_factory=lambda: _list("BOOKSHELF_CORS_ORIGINS"))


settings = Settings()
