"""Tiny JSON file cache with TTL. One file per key under backend/cache/."""
import hashlib
import json
import time
from typing import Any, Optional

from backend.config import CACHE_DIR, CACHE_TTL_SECONDS


def _path(namespace: str, key: str):
    digest = hashlib.sha256(key.lower().strip().encode()).hexdigest()[:16]
    return CACHE_DIR / f"{namespace}-{digest}.json"


def get(namespace: str, key: str, ttl: int = CACHE_TTL_SECONDS) -> Optional[Any]:
    p = _path(namespace, key)
    if not p.exists():
        return None
    try:
        entry = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    if time.time() - entry.get("ts", 0) > ttl:
        return None
    return entry.get("value")


def put(namespace: str, key: str, value: Any) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _path(namespace, key).write_text(json.dumps({"ts": time.time(), "key": key, "value": value}, ensure_ascii=False))
