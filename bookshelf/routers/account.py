"""Інформація про поточний ключ."""
from fastapi import APIRouter, Depends

from ..auth import ApiKey, require_key

router = APIRouter(prefix="/v1", tags=["account"])


@router.get("/me", summary="Поточний ключ: назва і ліміт запитів")
def me(key: ApiKey = Depends(require_key)):
    return {"id": key.id, "name": key.name, "rate_limit_per_minute": key.rate_limit}
