"""User management for the ticket dashboard (command line).

Normally users are managed conveniently via the web interface
(link „Benutzer verwalten" top right, or initial setup on the first
start). This script is the EMERGENCY/RECOVERY tool - e.g. when the
administrator password was forgotten or you locked yourself out.
On Azure App Service run it via the SSH/console of the instance.

Usage:
  python manage_users.py add <name> [--admin]   create user
  python manage_users.py password <name>         change password
  python manage_users.py admin <name> [--revoke] grant/revoke admin rights
  python manage_users.py remove <name>           delete user
  python manage_users.py list                    show all users

The first created user automatically becomes administrator.
The accounts are stored in users.json - passwords are only stored
as a hash (scrypt via werkzeug) and are not recoverable.

Every mutation runs inside a cross-process file lock (io_utils.file_lock), the
same lock the web server uses, so a concurrent edit can no longer overwrite this
tool's change (and vice versa).
"""
import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

import config
from io_utils import atomic_write_json, file_lock, read_json_retry
from user_management import (apply_remove, apply_set_admin, describe_user,
                             find_user, new_user_entry, prompt_new_password,
                             set_password, validate_new_user)

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / "config.ini")
# DATA_DIR resolution is shared with the web app (single source in config)
DATA_DIR = config.resolve_data_dir()
USERS_FILE = DATA_DIR / "users.json"


def load_users():
    """Fresh read of users.json. Raises on corruption (so a following write does
    NOT replace a corrupt-but-real file with {})."""
    if not USERS_FILE.exists():
        return {}
    return read_json_retry(USERS_FILE)


def save_users(users):
    # Atomic write shared with the server (write temp + fsync + replace)
    atomic_write_json(USERS_FILE, users)


def prompt_password():
    pw, error = prompt_new_password("Passwort: ")
    if error:
        sys.exit(f"Abbruch: {error}")
    return pw


def cmd_add(name, make_admin=False):
    # Prompt BEFORE taking the lock so the critical section is just
    # load -> validate -> save (no lock held during the human password input).
    pw = prompt_password()
    with file_lock(USERS_FILE):
        users = load_users()
        existing, _ = find_user(users, name)
        if existing:
            sys.exit(f"Abbruch: Benutzer „{existing}“ existiert bereits"
                     f" (Login ist nicht groß-/kleinschreibungssensitiv)."
                     f" Passwort ändern mit: python manage_users.py password {existing}")
        error = validate_new_user(name, pw, users)
        if error:
            sys.exit(f"Abbruch: {error}")
        # The first user always becomes administrator (otherwise nobody could manage)
        is_admin = make_admin or len(users) == 0
        users[name] = new_user_entry(pw, is_admin)
        save_users(users)
    role = " (Administrator)" if is_admin else ""
    print(f"Benutzer „{name}“{role} angelegt. ({len(users)} Benutzer gesamt)")


def cmd_admin(name, revoke=False):
    with file_lock(USERS_FILE):
        users = load_users()
        stored, error = apply_set_admin(users, name, revoke=revoke)
        if error:
            sys.exit(f"Abbruch: {error}")
        save_users(users)
    print(f"„{stored}“ ist "
          + ("kein Administrator mehr." if revoke else "jetzt Administrator."))


def cmd_password(name):
    pw = prompt_password()
    with file_lock(USERS_FILE):
        users = load_users()
        stored, _ = find_user(users, name)
        if stored is None:
            sys.exit("Abbruch: Benutzer nicht gefunden.")
        set_password(users[stored], pw)
        save_users(users)
    print(f"Passwort für „{stored}“ geändert. Bestehende Anmeldungen wurden beendet.")


def cmd_remove(name):
    with file_lock(USERS_FILE):
        users = load_users()
        stored, error = apply_remove(users, name)
        if error:
            sys.exit(f"Abbruch: {error}")
        save_users(users)
    print(f"Benutzer „{stored}“ gelöscht. ({len(users)} Benutzer verbleiben)"
          " Eine bestehende Anmeldung wird beim nächsten Aufruf beendet.")


def cmd_list():
    users = load_users()
    if not users:
        print("Keine Benutzer angelegt."
              " Ersten Benutzer anlegen mit: python manage_users.py add <name>")
        return
    print(f"{len(users)} Benutzer:")
    for name, info in sorted(users.items()):
        print(describe_user(name, info))


def main():
    parser = argparse.ArgumentParser(
        description="Benutzerverwaltung für das Ticket-Dashboard")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Benutzer anlegen")
    p_add.add_argument("name", help="Benutzername")
    p_add.add_argument("--admin", action="store_true", help="als Administrator anlegen")

    for cmd, help_text in (("password", "Passwort ändern"),
                       ("remove", "Benutzer löschen")):
        p = sub.add_parser(cmd, help=help_text)
        p.add_argument("name", help="Benutzername")

    p_admin = sub.add_parser("admin", help="Admin-Rechte geben/entziehen")
    p_admin.add_argument("name", help="Benutzername")
    p_admin.add_argument("--revoke", action="store_true", help="Rechte entziehen")

    sub.add_parser("list", help="Alle Benutzer anzeigen")

    args = parser.parse_args()
    if args.command == "add":
        cmd_add(args.name.strip(), make_admin=args.admin)
    elif args.command == "password":
        cmd_password(args.name.strip())
    elif args.command == "admin":
        cmd_admin(args.name.strip(), revoke=args.revoke)
    elif args.command == "remove":
        cmd_remove(args.name.strip())
    elif args.command == "list":
        cmd_list()


if __name__ == "__main__":
    main()
