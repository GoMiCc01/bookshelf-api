"""Версія застосунку: статична з файлу VERSION і git-коміт, який визначається автоматично.

Коміт береться командою git rev-parse у каталозі репозиторію під час запуску сервісу,
тому після git pull і перезапуску /version одразу показує новий хеш без жодних ручних правок.
Якщо git недоступний (наприклад, код скопійовано без .git), використовується змінна GIT_COMMIT.
"""
import os
import subprocess
from datetime import datetime, timezone

from .config import ROOT


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else None


def _read_version() -> str:
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


VERSION = _read_version()
GIT_COMMIT = _git("rev-parse", "HEAD") or os.environ.get("GIT_COMMIT") or "unknown"
GIT_COMMIT_SHORT = GIT_COMMIT[:7] if GIT_COMMIT != "unknown" else "unknown"
GIT_COMMIT_DATE = _git("log", "-1", "--format=%cI")
GIT_BRANCH = _git("rev-parse", "--abbrev-ref", "HEAD")
STARTED_AT = datetime.now(timezone.utc)


def version_info() -> dict:
    return {
        "version": VERSION,
        "git_commit": GIT_COMMIT,
        "git_commit_short": GIT_COMMIT_SHORT,
        "git_commit_date": GIT_COMMIT_DATE,
        "git_branch": GIT_BRANCH,
    }
