"""CRUD книжок на полиці."""
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from .. import books
from ..auth import ApiKey, require_key
from ..db import get_db
from ..schemas import Book, BookCreate, BookList, BookUpdate, Progress, Status

router = APIRouter(prefix="/v1/books", tags=["books"])

SORTS = {"created": "created_at DESC", "title": "title COLLATE NOCASE", "rating": "rating DESC NULLS LAST",
         "finished": "finished_on DESC NULLS LAST"}


@router.get("", response_model=BookList, summary="Список книжок з фільтрами і пагінацією")
def list_books(status: Status | None = None,
               q: str | None = Query(None, max_length=100, description="пошук у назві чи автора"),
               sort: Literal["created", "title", "rating", "finished"] = "created",
               limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
               key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    where, args = ["key_id = ?"], [key.id]
    if status:
        where.append("status = ?")
        args.append(status)
    if q:
        where.append("(title LIKE ? OR authors LIKE ?)")
        args += [f"%{q}%", f"%{q}%"]
    cond = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM books WHERE {cond}", args).fetchone()[0]
    rows = conn.execute(f"SELECT * FROM books WHERE {cond} ORDER BY {SORTS[sort]}, id LIMIT ? OFFSET ?",
                        (*args, limit, offset)).fetchall()
    return {"total": total, "limit": limit, "offset": offset, "items": [books.to_dict(r) for r in rows]}


@router.post("", response_model=Book, status_code=201, summary="Додати книжку вручну")
def create_book(body: BookCreate, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    return books.insert(conn, key.id, body.model_dump())


@router.get("/{book_id}", response_model=Book, summary="Одна книжка")
def get_book(book_id: int, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    return books.to_dict(books.get_or_404(conn, key.id, book_id))


@router.patch("/{book_id}", response_model=Book, summary="Змінити поля книжки (статус, оцінку тощо)")
def update_book(book_id: int, body: BookUpdate, key: ApiKey = Depends(require_key),
                conn: sqlite3.Connection = Depends(get_db)):
    return books.update(conn, key.id, book_id, body.model_dump(exclude_unset=True))


@router.put("/{book_id}/progress", response_model=Book, summary="Записати, на якій сторінці зупинились")
def set_progress(book_id: int, body: Progress, key: ApiKey = Depends(require_key),
                 conn: sqlite3.Connection = Depends(get_db)):
    row = dict(books.get_or_404(conn, key.id, book_id))
    page = min(body.current_page, row["pages"]) if row["pages"] else body.current_page
    conn.execute("UPDATE books SET current_page = ?, updated_at = datetime('now') WHERE id = ?", (page, book_id))
    conn.commit()
    if row["status"] == "want" and page > 0:
        return books.update(conn, key.id, book_id, {"status": "reading"})
    if row["pages"] and page >= row["pages"] and row["status"] != "finished":
        return books.update(conn, key.id, book_id, {"status": "finished"})
    return books.to_dict(books.get_or_404(conn, key.id, book_id))


@router.delete("/{book_id}", status_code=204, summary="Видалити книжку з полиці")
def delete_book(book_id: int, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    books.get_or_404(conn, key.id, book_id)
    conn.execute("DELETE FROM books WHERE id = ? AND key_id = ?", (book_id, key.id))
    conn.commit()
    return Response(status_code=204)
