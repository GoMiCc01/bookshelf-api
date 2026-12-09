"""Статистика читання по полиці поточного ключа."""
import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Query

from ..auth import ApiKey, require_key
from ..db import get_db

router = APIRouter(prefix="/v1/stats", tags=["stats"])


@router.get("/summary", summary="Підсумок: книжки за статусами, сторінки, середня оцінка, топ авторів")
def summary(key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    by_status = {s: 0 for s in ("want", "reading", "finished", "abandoned")}
    for r in conn.execute("SELECT status, COUNT(*) n FROM books WHERE key_id = ? GROUP BY status", (key.id,)):
        by_status[r["status"]] = r["n"]
    agg = conn.execute(
        """SELECT COUNT(*) total,
                  COALESCE(SUM(CASE WHEN status = 'finished' THEN pages END), 0) pages_finished,
                  COALESCE(SUM(MIN(current_page, COALESCE(pages, current_page))), 0) pages_read,
                  ROUND(AVG(rating), 2) avg_rating
           FROM books WHERE key_id = ?""", (key.id,)).fetchone()
    authors: dict[str, int] = {}
    for (names,) in conn.execute("SELECT authors FROM books WHERE key_id = ? AND authors != ''", (key.id,)):
        for a in names.split(","):
            a = a.strip()
            if a:
                authors[a] = authors.get(a, 0) + 1
    top = sorted(authors.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    notes = conn.execute("SELECT COUNT(*) FROM notes JOIN books ON books.id = notes.book_id WHERE key_id = ?",
                         (key.id,)).fetchone()[0]
    return {"total_books": agg["total"], "by_status": by_status, "pages_read": agg["pages_read"],
            "pages_in_finished_books": agg["pages_finished"], "average_rating": agg["avg_rating"],
            "notes": notes, "top_authors": [{"author": a, "books": n} for a, n in top]}


@router.get("/yearly", summary="Прочитане по місяцях за рік і прогрес до річної мети")
def yearly(year: int = Query(None, ge=1900, le=2100), goal: int = Query(None, ge=1, le=1000,
           description="скільки книжок плануєте прочитати за рік"),
           key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    year = year or date.today().year
    months = {f"{m:02d}": {"books": 0, "pages": 0} for m in range(1, 13)}
    rows = conn.execute(
        """SELECT strftime('%m', finished_on) m, COUNT(*) n, COALESCE(SUM(pages), 0) p FROM books
           WHERE key_id = ? AND status = 'finished' AND strftime('%Y', finished_on) = ? GROUP BY m""",
        (key.id, str(year)))
    for r in rows:
        months[r["m"]] = {"books": r["n"], "pages": r["p"]}
    total = sum(v["books"] for v in months.values())
    out = {"year": year, "finished": total, "pages": sum(v["pages"] for v in months.values()), "months": months}
    if goal:
        out["goal"] = {"target": goal, "done": total, "percent": round(min(total, goal) * 100 / goal, 1)}
    return out
