"""Пошук в Open Library і імпорт знайдених книжок на свою полицю."""
import re
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from .. import books, openlibrary
from ..auth import ApiKey, require_key
from ..db import get_db
from ..schemas import Book, Status

router = APIRouter(prefix="/v1", tags=["catalog (Open Library)"])


def clean_isbn(raw: str) -> str:
    isbn = re.sub(r"[\s-]", "", raw).upper()
    if not re.fullmatch(r"\d{9}[\dX]|\d{13}", isbn):
        raise HTTPException(status_code=422, detail="ISBN має бути з 10 або 13 цифр")
    return isbn


def call_external(fn, *args, **kwargs):
    """Переводить помилки зовнішнього джерела у відповіді HTTP."""
    try:
        return fn(*args, **kwargs)
    except openlibrary.NotFound:
        raise HTTPException(status_code=404, detail="В Open Library такого не знайдено")
    except openlibrary.ExternalUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/search", summary="Пошук книжок в Open Library за назвою чи автором")
def search(q: str | None = Query(None, min_length=2, max_length=100),
           author: str | None = Query(None, min_length=2, max_length=100),
           limit: int = Query(10, ge=1, le=30),
           key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    if not q and not author:
        raise HTTPException(status_code=422, detail="Потрібен параметр q або author")
    return call_external(openlibrary.search, conn, q=q, author=author, limit=limit)


@router.get("/isbn/{isbn}", summary="Дані видання за ISBN з Open Library")
def lookup_isbn(isbn: str, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    book, source = call_external(openlibrary.by_isbn, conn, clean_isbn(isbn))
    return {**book, "source": source}


class ImportRequest(BaseModel):
    isbn: str = Field(min_length=10, max_length=20)
    status: Status = "want"


@router.post("/books/import", response_model=Book, status_code=201,
             summary="Додати книжку на полицю за ISBN (дані з Open Library)")
def import_book(body: ImportRequest, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    isbn = clean_isbn(body.isbn)
    if conn.execute("SELECT 1 FROM books WHERE key_id = ? AND isbn = ?", (key.id, isbn)).fetchone():
        raise HTTPException(status_code=409, detail="Ця книжка вже на полиці")
    data, _ = call_external(openlibrary.by_isbn, conn, isbn)
    if not data.get("title"):
        raise HTTPException(status_code=404, detail="Open Library не має назви для цього ISBN")
    return books.insert(conn, key.id, {**data, "status": body.status})


@router.get("/books/{book_id}/similar", summary="Інші книжки того ж автора з Open Library, яких ще нема на полиці")
def similar(book_id: int, limit: int = Query(8, ge=1, le=20),
            key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    row = books.get_or_404(conn, key.id, book_id)
    author = (row["authors"] or "").split(",")[0].strip()
    if not author:
        raise HTTPException(status_code=422, detail="У книжки не вказано автора")
    found = call_external(openlibrary.search, conn, author=author, limit=limit + 10)
    have = {r[0].casefold() for r in conn.execute("SELECT title FROM books WHERE key_id = ?", (key.id,))}
    items = [b for b in found["items"] if b["title"] and b["title"].casefold() not in have][:limit]
    return {"author": author, "source": found["source"], "items": items}
