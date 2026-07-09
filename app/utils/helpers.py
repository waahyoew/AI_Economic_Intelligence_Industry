"""
helpers.py — utilitas umum yang tidak masuk kategori text atau date.
"""

import hashlib
import json
import time
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, TypeVar

from app.core.logger import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


def hash_string(text: str) -> str:
    """SHA-256 hash dari string. Dipakai untuk URL deduplication."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def chunk_list(lst: List[Any], size: int) -> List[List[Any]]:
    """Bagi list menjadi chunks ukuran tertentu."""
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def safe_json_loads(text: str, default: Any = None) -> Any:
    """JSON parse tanpa raise exception. Return default jika gagal."""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return default


def clamp(value: float, min_val: float = 0.0, max_val: float = 1.0) -> float:
    """Pastikan nilai berada dalam rentang [min_val, max_val]."""
    return max(min_val, min(max_val, value))


def flatten(nested: List[List[Any]]) -> List[Any]:
    """Flatten list of lists menjadi satu list."""
    return [item for sublist in nested for item in sublist]


def deduplicate(items: List[Any], key: Optional[Callable] = None) -> List[Any]:
    """Hapus duplikat dari list, pertahankan urutan. Opsional: key function."""
    seen = set()
    result = []
    for item in items:
        k = key(item) if key else item
        if k not in seen:
            seen.add(k)
            result.append(item)
    return result


def timer(func: Callable) -> Callable:
    """Decorator: log waktu eksekusi fungsi."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = func(*args, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(f"{func.__qualname__} selesai dalam {elapsed:.1f}ms")
        return result
    return wrapper


def async_timer(func: Callable) -> Callable:
    """Decorator async: log waktu eksekusi coroutine."""
    @wraps(func)
    async def wrapper(*args, **kwargs):
        start = time.perf_counter()
        result = await func(*args, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        logger.debug(f"{func.__qualname__} selesai dalam {elapsed:.1f}ms")
        return result
    return wrapper


def build_response(
    data: Any = None,
    message: str = "OK",
    success: bool = True,
    meta: Optional[Dict] = None,
) -> Dict:
    """Buat response envelope standar untuk API."""
    resp: Dict[str, Any] = {"success": success, "message": message}
    if data is not None:
        resp["data"] = data
    if meta:
        resp["meta"] = meta
    return resp