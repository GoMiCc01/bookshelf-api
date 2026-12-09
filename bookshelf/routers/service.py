"""Службові ендпоінти: розповідають про сам сервіс, працюють без ключа і не входять до обов'язкових 10."""
from datetime import datetime, timezone

from fastapi import APIRouter, Request

from .. import version

router = APIRouter(tags=["service"])


@router.get("/health", summary="Чи працює сервіс")
def health():
    uptime = (datetime.now(timezone.utc) - version.STARTED_AT).total_seconds()
    return {"status": "ok", "uptime_seconds": int(uptime)}


@router.get("/version", summary="Версія застосунку і git-коміт")
def get_version():
    return version.version_info()


@router.get("/endpoints", summary="Карта всіх ендпоінтів з описом")
def endpoints(request: Request):
    """Список будується зі схеми OpenAPI самого застосунку, тож він завжди збігається з кодом."""
    items = []
    for path, ops in request.app.openapi().get("paths", {}).items():
        for method, op in ops.items():
            public = path in PUBLIC_PATHS
            items.append({"method": method.upper(), "path": path, "summary": op.get("summary", ""),
                          "auth": "none" if public else "X-API-Key"})
    items += [{"method": "GET", "path": p, "summary": s, "auth": "none"} for p, s in DOCS_PATHS.items()]
    items.sort(key=lambda e: (e["auth"] != "none", e["path"], e["method"]))
    service_count = sum(e["auth"] == "none" for e in items)
    return {"count": len(items), "service": service_count, "main": len(items) - service_count, "endpoints": items}


PUBLIC_PATHS = {"/health", "/version", "/endpoints"}
DOCS_PATHS = {"/docs": "Swagger UI: інтерактивна документація", "/openapi.json": "Специфікація OpenAPI 3"}
