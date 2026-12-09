"""Точка входу FastAPI-застосунку."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from . import db
from .reqlog import RequestLogMiddleware
from .routers import account, books, catalog, notes, service, stats
from .version import VERSION


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Bookshelf API",
    version=VERSION,
    description="Трекер прочитаних книжок з пошуком в Open Library. Курсовий проєкт МІТ, Коваль О. А., КІСК-11.",
)


app.include_router(service.router)
app.include_router(account.router)
app.include_router(catalog.router)  # до books: /v1/books/import не має сприйматися як /{book_id}
app.include_router(books.router)
app.include_router(notes.router)
app.include_router(stats.router)


app.add_middleware(RequestLogMiddleware)


@app.middleware("http")
async def rate_headers(request: Request, call_next):
    """Додає до відповіді заголовки з лімітом, щоб клієнт бачив, скільки запитів лишилось."""
    response = await call_next(request)
    rate = getattr(request.state, "rate", None)
    if rate:
        response.headers["X-RateLimit-Limit"] = str(rate[0])
        response.headers["X-RateLimit-Remaining"] = str(rate[1])
    return response
