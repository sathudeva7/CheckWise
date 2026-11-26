"""Raw media storage (screenshots, voice notes). Deleted after 30 days (PDPA minimisation).

LocalMediaStore writes to a folder for development and the demo. A Cloud Storage
implementation can replace it later behind the same MediaStore interface.
"""

from __future__ import annotations

import secrets
import time
from pathlib import Path
from typing import Protocol

_DAY_S = 86_400


class MediaStore(Protocol):
    def save(self, data: bytes, suffix: str) -> str: ...
    def load(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def purge_older_than(self, days: int) -> int: ...


class LocalMediaStore:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if self._root.resolve() not in path.parents:
            raise ValueError("invalid media key")
        return path

    def save(self, data: bytes, suffix: str) -> str:
        if not suffix.startswith(".") or "/" in suffix or len(suffix) > 10:
            raise ValueError("suffix must look like '.jpg'")
        key = f"{secrets.token_hex(16)}{suffix}"
        self._path(key).write_bytes(data)
        return key

    def load(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def purge_older_than(self, days: int, *, now: float | None = None) -> int:
        cutoff = (now if now is not None else time.time()) - days * _DAY_S
        removed = 0
        for path in self._root.iterdir():
            if path.is_file() and path.stat().st_mtime < cutoff:
                path.unlink()
                removed += 1
        return removed
