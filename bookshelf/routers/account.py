"""Інформація про поточний ключ."""
import sqlite3

from fastapi import APIRouter, Depends, Query, Request

from ..auth import ApiKey, require_key
from ..db import get_db

router = APIRouter(prefix="/v1", tags=["account"])


@router.get("/me", summary="Поточний ключ: назва і ліміт запитів")
def me(request: Request, key: ApiKey = Depends(require_key), conn: sqlite3.Connection = Depends(get_db)):
    total = conn.execute("SELECT COUNT(*) FROM request_log WHERE key_id = ?", (key.id,)).fetchone()[0]
    return {"id": key.id, "name": key.name, "rate_limit_per_minute": key.rate_limit,
            "remaining_this_minute": request.state.rate[1], "requests_total": total}


@router.get("/logs", summary="Останні запити, зроблені поточним ключем")
def logs(limit: int = Query(20, ge=1, le=200), key: ApiKey = Depends(require_key),
         conn: sqlite3.Connection = Depends(get_db)):
    rows = conn.execute("SELECT ts, method, path, status, duration_ms, client_ip FROM request_log "
                        "WHERE key_id = ? ORDER BY id DESC LIMIT ?", (key.id, limit))
    return [dict(r) for r in rows]
