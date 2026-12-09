"""Middleware журналу: після кожного запиту пише в request_log ключ, метод, шлях, статус, час і IP клієнта.

IP береться з X-Real-IP, який ставить Nginx (сам застосунок бачить лише 127.0.0.1).
Самі ключі в журнал не потрапляють, лише id ключа.
"""
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from . import db


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        if request.method != "OPTIONS":
            key = getattr(request.state, "api_key", None)
            ip = request.headers.get("x-real-ip") or (request.client.host if request.client else None)
            conn = db.connect()
            try:
                conn.execute(
                    "INSERT INTO request_log (key_id, method, path, status, duration_ms, client_ip) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (key.id if key else None, request.method, request.url.path[:300], response.status_code,
                     round((time.perf_counter() - start) * 1000, 2), ip),
                )
                conn.commit()
            finally:
                conn.close()
        return response
