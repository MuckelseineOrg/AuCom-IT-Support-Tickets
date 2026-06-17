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


def prompt_new_password(prompt="Neues Passwort: ", min_len=MIN_PASSWORD_LEN):
    """Reads a password (with a confirmation prompt on a TTY) and enforces the
    minimum length. Returns (password, error_message); error_message is None on
    success and the password is None on failure. Shared by the recovery CLI and
    the admin console so the prompt/length/confirm flow lives in one place."""
    pw = read_password(prompt)
    if len(pw) < min_len:
        return None, f"Passwort muss mindestens {min_len} Zeichen haben."
    # Confirmation only in interactive mode. With piped input (script/test)
    # there is no second line - a prompt would otherwise fail misleadingly.
    if sys.stdin.isatty() and pw != read_password("Passwort wiederholen: "):
        return None, "Passwörter stimmen nicht überein."
    return pw, None


# ---------------------------------------------------------------------------
# Command orchestration (shared by manage_users.py CLI and the admin console)
# ---------------------------------------------------------------------------
# Pure rules over a users dict: the caller owns load/lock/save and the success
# output; the last-admin protection and the abort messages live here ONCE.

def apply_set_admin(users, name, revoke=False):
    """Grants/revokes admin on an existing user (case-insensitive). Mutates
    `users` in place. Returns (stored_name, error_message): on success
    error_message is None and stored_name is the canonical name; on failure
    stored_name is None."""
    stored, _ = find_user(users, name)
    if stored is None:
        return None, "Benutzer nicht gefunden."
    if revoke and is_last_admin(users, stored):
        return None, "Der letzte Administrator kann nicht herabgestuft werden."
    users[stored]["is_admin"] = not revoke
    return stored, None


def apply_remove(users, name):
    """Deletes a user (case-insensitive), refusing the last admin. Mutates
    `users` in place. Returns (stored_name, error_message) like apply_set_admin."""
    stored, _ = find_user(users, name)
    if stored is None:
        return None, "Benutzer nicht gefunden."
    if is_last_admin(users, stored):
        return None, ("Der letzte Administrator kann nicht gelöscht werden."
                      " Erst einen anderen Admin anlegen.")
    del users[stored]
    return stored, None


def describe_user(name, info):
    """One-line listing of a user account (shared by CLI and console)."""
    created = (info.get("created") or "").split("T")[0]
    role = "Administrator" if info.get("is_admin") else "Benutzer"
    extra = f", angelegt {created}" if created else ""
    return f"  - {name} [{role}{extra}]"