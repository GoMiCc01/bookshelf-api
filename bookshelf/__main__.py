"""Запуск: python -m bookshelf (адреса і порт беруться з BOOKSHELF_HOST / BOOKSHELF_PORT)."""
import uvicorn

from .config import settings

if __name__ == "__main__":
    uvicorn.run("bookshelf.main:app", host=settings.host, port=settings.port,
                proxy_headers=True, forwarded_allow_ips="127.0.0.1")
