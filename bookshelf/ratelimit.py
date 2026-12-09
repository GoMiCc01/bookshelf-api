"""Обмеження частоти запитів для кожного ключа: не більше N запитів за 60 секунд (N з api_keys.rate_limit).

Алгоритм ковзного вікна: для ключа зберігаються часи останніх запитів; старші за 60 с відкидаються.
Якщо в вікні вже N запитів, відповідь 429 і заголовок Retry-After (через скільки секунд звільниться місце).
Лічильники живуть у пам'яті процесу: сервіс працює одним процесом, тож цього достатньо;
після перезапуску вони обнуляються, що для хвилинного ліміту не страшно.
"""
import threading
import time
from collections import defaultdict, deque

WINDOW = 60.0


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()   # синхронні ендпоінти FastAPI виконуються в кількох потоках

    def hit(self, key_id: int, limit: int) -> tuple[bool, int, int]:
        """Повертає (дозволено, скільки лишилось, через скільки секунд можна знову)."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key_id]
            while q and now - q[0] >= WINDOW:
                q.popleft()
            if len(q) >= limit:
                return False, 0, int(WINDOW - (now - q[0])) + 1
            q.append(now)
            return True, limit - len(q), 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()
