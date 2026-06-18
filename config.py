"""Shared configuration helpers (stdlib only, no Flask/server imports).

The app is a pure WSGI application (dev:app) served by Azure App Service. There
is no in-repo server, Windows service or installer any more; this module only
resolves the data directory so the web app (dev.py) and the recovery CLI
(manage_users.py) agree on where tickets/users/audit live.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _default_data_dir():
    """Default data directory when DATA_DIR is not set.
    On Windows use ProgramData; otherwise a local 'data' folder next to the code.
    On Azure App Service set DATA_DIR explicitly (e.g. to persistent storage)."""
    if os.name == "nt":
        base = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        return Path(base) / "IT-Support-Tickets"
    return BASE_DIR / "data"


def resolve_data_dir():
    """Single source of truth for the data directory: DATA_DIR from the
    environment, else the platform default. Read fresh so an env change is
    honoured."""
    return Path(os.environ.get("DATA_DIR") or _default_data_dir())
