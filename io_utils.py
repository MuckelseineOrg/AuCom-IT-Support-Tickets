"""Shared atomic file writes (stdlib only, no project imports).

Single source for the write-temp + fsync + os.replace pattern that was
previously duplicated in dev.py and cert_manager.py. The Windows retry bridges
brief sharing violations (OneDrive sync or another reader holding the target),
and a leftover .tmp is always cleaned up on failure.
"""
import json
import os
import time
from pathlib import Path

# Number of os.replace attempts before giving up (bridges OneDrive/AV locks).
ATOMIC_WRITE_MAX_RETRIES = 10


def atomic_write_bytes(target, data):
    """Writes bytes atomically: first to a .tmp file, fsync, then os.replace.
    The target file stays intact if the process crashes mid-write."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(ATOMIC_WRITE_MAX_RETRIES):
            try:
                os.replace(tmp, target)
                return
            except PermissionError:
                if attempt == ATOMIC_WRITE_MAX_RETRIES - 1:
                    raise
                time.sleep(0.05)
    finally:
        # Remove a leftover temp file if os.replace ultimately failed or the
        # write was interrupted. No-op on success (tmp was already renamed).
        try:
            tmp.unlink()
        except OSError:
            pass


def atomic_write_json(target, data):
    """Writes data as pretty-printed UTF-8 JSON atomically."""
    atomic_write_bytes(
        target, json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))