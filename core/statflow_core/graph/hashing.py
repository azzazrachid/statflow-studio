"""Content hashing for reproducible caching (§8.2).

h(n) = SHA-256(type ‖ version ‖ canonical(params) ‖ fingerprints(file params) ‖ h(parents))
"""

from __future__ import annotations

import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

SEP = b"\x1f"


def canonical(value: Any) -> str:
    """Deterministic JSON: sorted keys, no whitespace, floats normalised."""

    def norm(v: Any) -> Any:
        if isinstance(v, float):
            if math.isnan(v):
                return "NaN"
            if math.isinf(v):
                return "Infinity" if v > 0 else "-Infinity"
            if v.is_integer():
                return int(v)
            return v
        if isinstance(v, dict):
            return {str(k): norm(x) for k, x in v.items()}
        if isinstance(v, list | tuple):
            return [norm(x) for x in v]
        return v

    return json.dumps(norm(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@lru_cache(maxsize=256)
def _file_digest(path: str, size: int, mtime_ns: int) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def file_fingerprint(path: str | Path) -> str:
    """SHA-256 of the file content (memoised on path, size and modification time)."""
    p = Path(path)
    if not p.is_file():
        return "missing:" + str(p)
    st = p.stat()
    return _file_digest(str(p.resolve()), st.st_size, st.st_mtime_ns)


def node_hash(
    node_type: str,
    version: str,
    params: dict[str, Any],
    file_fingerprints: list[str],
    parent_hashes: list[str],
) -> str:
    h = hashlib.sha256()
    for part in (node_type, version, canonical(params), *file_fingerprints, *parent_hashes):
        h.update(part.encode("utf-8"))
        h.update(SEP)
    return h.hexdigest()
