"""Shared file primitives: atomic writes, JSON reading, cross-process locking.

Stdlib only, no project imports — so every module (web app, CLIs, service) can
depend on it without import cycles.

Provides the single source for:
  * the write-temp + fsync + os.replace pattern (was duplicated in dev.py /
    cert_manager.py),
  * the PermissionError retry loop that bridges brief OneDrive/AV sharing
    violations (was duplicated across four readers in dev.py),
  * a cross-process advisory file lock so the web server, the admin console and
    the recovery CLI cannot lose updates to users.json when run concurrently.
"""
import contextlib
import json
import os
import tempfile
import time
from pathlib import Path

# Number of os.replace / open attempts before giving up (bridges OneDrive/AV locks).
ATOMIC_WRITE_MAX_RETRIES = 10
_RETRY_SLEEP = 0.05


def atomic_write_bytes(target, data):
    """Writes bytes atomically: first to a UNIQUE .tmp file, fsync, then
    os.replace. The target file stays intact if the process crashes mid-write.

    The temp name is unique per call (tempfile.mkstemp) so two writers targeting
    the same file never share a temp path and corrupt each other; only this
    call's own temp is ever removed."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent), prefix=target.name + ".", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as f:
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
                time.sleep(_RETRY_SLEEP)
    finally:
        # Remove only THIS call's temp if os.replace ultimately failed or the
        # write was interrupted. No-op on success (tmp was already renamed).
        try:
            tmp.unlink()
        except OSError:
            pass


def atomic_write_json(target, data):
    """Writes data as pretty-printed UTF-8 JSON atomically."""
    atomic_write_bytes(
        target, json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))


def read_json_retry(path, retries=ATOMIC_WRITE_MAX_RETRIES):
    """Opens + json.load with a PermissionError retry (brief Windows/OneDrive
    sharing violations). Lets the caller decide error handling:
      * missing file        -> raises FileNotFoundError
      * still locked         -> raises PermissionError after `retries`
      * invalid JSON         -> raises json.JSONDecodeError
    Use this on read-MODIFY-write paths, where swallowing corruption would let
    the following write clobber real data. For best-effort/diagnostic reads use
    read_json()."""
    path = Path(path)
    for attempt in range(retries):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(_RETRY_SLEEP)
    raise RuntimeError("unreachable")  # pragma: no cover


def read_json(path, default=None, *, retries=ATOMIC_WRITE_MAX_RETRIES):
    """Best-effort read for read-ONLY / diagnostic callers: returns `default`
    on a missing, still-locked or corrupt file and NEVER raises.

    Do NOT use on a read-modify-write path — a swallowed corruption would let the
    subsequent write replace real data with `default`. Use read_json_retry there."""
    try:
        return read_json_retry(path, retries=retries)
    except (OSError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Cross-process advisory file lock (sidecar <target>.lock)
# ---------------------------------------------------------------------------
# Serializes read-modify-write cycles on a shared JSON file ACROSS processes:
# the web server (dev.py), the admin console (admin_console.py) and the recovery
# CLI (manage_users.py) all acquire the same lock around load->mutate->save, so a
# concurrent edit can no longer overwrite another's change (lost update).

if os.name == "nt":
    import msvcrt

    def _acquire(handle, timeout):
        deadline = time.monotonic() + timeout
        while True:
            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("file_lock konnte nicht erworben werden")
                time.sleep(_RETRY_SLEEP)

    def _release(handle):
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
else:
    import fcntl

    def _acquire(handle, timeout):
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError:
                if time.monotonic() >= deadline:
                    raise TimeoutError("file_lock konnte nicht erworben werden")
                time.sleep(_RETRY_SLEEP)

    def _release(handle):
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass


@contextlib.contextmanager
def file_lock(target, timeout=15.0):
    """Cross-process exclusive lock keyed on `target`, held via a sidecar
    '<target>.lock' file (the data file itself is never locked, so atomic_write's
    os.replace stays free to swap it). Blocks until acquired or raises
    TimeoutError after `timeout` seconds."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = target.with_name(target.name + ".lock")
    handle = open(lock_path, "a+")
    try:
        _acquire(handle, timeout)
        try:
            yield
        finally:
            _release(handle)
    finally:
        handle.close()
