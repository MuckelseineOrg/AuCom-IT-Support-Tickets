"""Shared user-account rules (no Flask, no file I/O, no audit).

Operates on a plain users dict ``{name: {password_hash, is_admin, created,
session_epoch, ...}}``. The callers own loading, atomic saving, auditing and
the user-facing output; this module only enforces the rules so a fix (e.g. the
password length or the last-admin protection) lands in exactly one place.

Used by the web API (dev.py), the recovery CLI (manage_users.py) and the admin
console (admin_console.py).
"""
import getpass
import sys
from datetime import datetime

from werkzeug.security import generate_password_hash

MIN_PASSWORD_LEN = 8
USERNAME_MAX_LEN = 64


def find_user(users, username):
    """Looks up a user case-insensitively (the login is not case sensitive).
    Returns (stored_name, data) or (None, None). The stored name keeps its
    original casing."""
    if not username:
        return None, None
    wanted = username.casefold()
    for name, u in users.items():
        if name.casefold() == wanted:
            return name, u
    return None, None


def validate_new_user(username, password, existing=None):
    """Checks name + password; returns a German error message or None (= ok)."""
    if not username or not username.strip():
        return "Benutzername fehlt."
    if len(username) > USERNAME_MAX_LEN:
        return f"Benutzername zu lang (max. {USERNAME_MAX_LEN} Zeichen)."
    if any(ord(c) < 32 for c in username):
        return "Benutzername enthält ungültige Zeichen."
    # Uniqueness case-insensitive: "moritz" and "Moritz" would be the same login
    if existing is not None and find_user(existing, username)[0] is not None:
        return f"Benutzer „{username}“ existiert bereits."
    if len(password) < MIN_PASSWORD_LEN:
        return f"Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben."
    return None


def count_admins(users):
    """Number of accounts with administrator rights."""
    return sum(1 for u in users.values() if u.get("is_admin"))


def is_last_admin(users, stored_name):
    """True if 'stored_name' is an admin and the only remaining one - then
    demoting/deleting must be refused (otherwise nobody could manage)."""
    return bool(users.get(stored_name, {}).get("is_admin")) and count_admins(users) <= 1


def new_user_entry(password, is_admin=False):
    """Builds a fresh account record. session_epoch starts at 0 and is bumped
    on every later password change to invalidate old sessions."""
    return {
        "password_hash": generate_password_hash(password),
        "is_admin": bool(is_admin),
        "created": datetime.now().isoformat(),
        "session_epoch": 0,
    }


def set_password(entry, password):
    """Sets a new password hash on an existing account record and invalidates
    its existing sessions (epoch bump). Mutates 'entry' in place."""
    entry["password_hash"] = generate_password_hash(password)
    entry["password_changed"] = datetime.now().isoformat()
    entry["session_epoch"] = entry.get("session_epoch", 0) + 1


def read_password(prompt):
    """Prompt for a password; on piped input (script/test) read one line from
    stdin instead (so automated callers do not hang on getpass)."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")