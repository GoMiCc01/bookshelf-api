"""Робота з таблицею books. Усі запити фільтруються за key_id, тож кожен ключ бачить тільки свою полицю."""
import sqlite3
from datetime import date

from fastapi import HTTPException

FIELDS = ("title", "authors", "isbn", "olid", "cover_url", "pages", "publish_year", "status", "rating")


def to_dict(row: sqlite3.Row) -> dict:
    d = dict(row)
    d.pop("key_id", None)
    pages, cur = d.get("pages"), d.get("current_page") or 0
    d["progress_percent"] = round(min(cur, pages) * 100 / pages, 1) if pages else None
    return d


def get_or_404(conn: sqlite3.Connection, key_id: int, book_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM books WHERE id = ? AND key_id = ?", (book_id, key_id)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Книжку не знайдено")
    return row


def status_dates(old_status: str | None, new_status: str, row: dict | None = None) -> dict:
    """Дати початку й завершення ставляться автоматично, коли змінюється статус."""
    today = date.today().isoformat()
    out = {}
    if new_status == old_status:
        return out
    if new_status == "reading" and not (row or {}).get("started_on"):
        out["started_on"] = today
    if new_status == "finished":
        out["finished_on"] = today
        if not (row or {}).get("started_on"):
            out["started_on"] = today
        if row and row.get("pages"):
            out["current_page"] = row["pages"]
    elif old_status == "finished":
        out["finished_on"] = None
    return out


def insert(conn: sqlite3.Connection, key_id: int, data: dict) -> dict:
    data = {k: data.get(k) for k in FIELDS if data.get(k) is not None}
    data.update(status_dates(None, data.get("status", "want"), data))
    cols = ["key_id", *data]
    cur = conn.execute(
        f"INSERT INTO books ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        (key_id, *data.values()),
    )
    conn.commit()
    return to_dict(get_or_404(conn, key_id, cur.lastrowid))


def update(conn: sqlite3.Connection, key_id: int, book_id: int, changes: dict) -> dict:
    row = dict(get_or_404(conn, key_id, book_id))
    dates = {k: v.isoformat() if v else None for k, v in changes.items() if k in ("started_on", "finished_on")}
    changes = {k: v for k, v in changes.items() if k in FIELDS}
    if "status" in changes and changes["status"] is not None:
        merged = {**row, **changes}
        changes.update(status_dates(row["status"], changes["status"], merged))
    changes.update(dates)   # дати, передані явно (книжку прочитано раніше), мають перевагу над автоматичними
    if changes.get("started_on") and changes.get("finished_on") and changes["finished_on"] < changes["started_on"]:
        raise HTTPException(status_code=422, detail="finished_on не може бути раніше за started_on")
    if changes:
        sets = ", ".join(f"{k} = ?" for k in changes)
        conn.execute(f"UPDATE books SET {sets}, updated_at = datetime('now') WHERE id = ? AND key_id = ?",
                     (*changes.values(), book_id, key_id))
        conn.commit()
    return to_dict(get_or_404(conn, key_id, book_id))
