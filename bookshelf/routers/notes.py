"""Нотатки й цитати до книжки."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import books
from ..auth import ApiKey, require_key
from ..db import get_db
from ..schemas import Note, NoteCreate

router = APIRouter(prefix="/v1", tags=["notes"])


@router.get("/books/{book_id}/notes", response_model=list[Note], summary="Нотатки й цитати до книжки")
def list_notes(book_id: int, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    books.get_or_404(conn, key.id, book_id)
    rows = conn.execute("SELECT * FROM notes WHERE book_id = ? ORDER BY page IS NULL, page, id", (book_id,))
    return [dict(r) for r in rows]


@router.post("/books/{book_id}/notes", response_model=Note, status_code=201, summary="Додати нотатку або цитату")
def add_note(book_id: int, body: NoteCreate, key: ApiKey = Depends(require_key),
             conn: sqlite3.Connection = Depends(get_db)):
    books.get_or_404(conn, key.id, book_id)
    cur = conn.execute("INSERT INTO notes (book_id, kind, text, page) VALUES (?, ?, ?, ?)",
                       (book_id, body.kind, body.text, body.page))
    conn.commit()
    return dict(conn.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone())


@router.delete("/notes/{note_id}", status_code=204, summary="Видалити нотатку")
def delete_note(note_id: int, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    n = conn.execute("DELETE FROM notes WHERE id = ? AND book_id IN (SELECT id FROM books WHERE key_id = ?)",
                     (note_id, key.id)).rowcount
    conn.commit()
    if not n:
        raise HTTPException(status_code=404, detail="Нотатку не знайдено")
    return Response(status_code=204)
