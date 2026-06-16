"""User management for the ticket dashboard (command line).

Normally users are managed conveniently via the web interface
(link „Benutzer verwalten" top right, or initial setup on the first
start). This script is the EMERGENCY/RECOVERY tool - e.g. when the
administrator password was forgotten or you locked yourself out.

Usage:
  python manage_users.py add <name> [--admin]   create user
  python manage_users.py password <name>         change password
  python manage_users.py admin <name> [--revoke] grant/revoke admin rights
  python manage_users.py remove <name>           delete user
  python manage_users.py list                    show all users

The first created user automatically becomes administrator.
The accounts are stored in data/users.json - passwords are only stored
as a hash (scrypt via werkzeug) and are not recoverable.
"""
import argparse
import getpass
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / "config.ini")
# Same logic as dev.py: DATA_DIR overrides the default directory
DATA_DIR = Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data"))
USERS_FILE = DATA_DIR / "users.json"
MIN_PASSWORD_LEN = 8


def load_users():
    if USERS_FILE.exists():
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def find_name(users, name):
    """Case-insensitive search (login is not case sensitive);
    returns the stored name or None."""
    wanted = name.casefold()
    for existing in users:
        if existing.casefold() == wanted:
            return existing
    return None


def save_users(users):
    # Write atomically (like app.save_tickets): never a half-written file
    USERS_FILE.parent.mkdir(exist_ok=True)
    tmp = USERS_FILE.with_suffix(USERS_FILE.suffix + ".tmp")
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(users, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, USERS_FILE)


def _read_password(prompt):
    """Prompt for the password; when input comes via a pipe (no terminal)
    read one line from stdin instead (for scripts/tests)."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    return sys.stdin.readline().rstrip("\r\n")


def prompt_password():
    pw = _read_password("Passwort: ")
    if len(pw) < MIN_PASSWORD_LEN:
        sys.exit(f"Abbruch: Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben.")
    # Confirmation only in interactive mode. With pipe input (script/test)
    # there is no second line - a prompt would otherwise fail misleadingly.
    if sys.stdin.isatty():
        confirm = _read_password("Passwort wiederholen: ")
        if pw != confirm:
            sys.exit("Abbruch: Passwörter stimmen nicht überein.")
    return pw


def cmd_add(name, make_admin=False):
    users = load_users()
    existing = find_name(users, name)
    if existing:
        sys.exit(f"Abbruch: Benutzer „{existing}“ existiert bereits"
                 f" (Login ist nicht groß-/kleinschreibungssensitiv)."
                 f" Passwort ändern mit: python manage_users.py password {existing}")
    # The first user always becomes administrator (otherwise nobody could manage)
    is_admin = make_admin or len(users) == 0
    pw = prompt_password()
    users[name] = {
        "password_hash": generate_password_hash(pw),
        "is_admin": is_admin,
        "created": datetime.now().isoformat(),
        "session_epoch": 0,  # increases on password change -> invalidates old sessions
    }
    save_users(users)
    role = " (Administrator)" if is_admin else ""
    print(f"Benutzer „{name}“{role} angelegt. ({len(users)} Benutzer gesamt)")


def cmd_admin(name, revoke=False):
    users = load_users()
    name = find_name(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    if revoke:
        admins = [n for n, u in users.items() if u.get("is_admin")]
        if users[name].get("is_admin") and len(admins) <= 1:
            sys.exit("Abbruch: Der letzte Administrator kann nicht herabgestuft werden.")
        users[name]["is_admin"] = False
        print(f"„{name}“ ist kein Administrator mehr.")
    else:
        users[name]["is_admin"] = True
        print(f"„{name}“ ist jetzt Administrator.")
    save_users(users)


def cmd_password(name):
    users = load_users()
    name = find_name(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    pw = prompt_password()
    users[name]["password_hash"] = generate_password_hash(pw)
    users[name]["password_changed"] = datetime.now().isoformat()
    # Increase epoch -> all existing sessions of this user become invalid
    users[name]["session_epoch"] = users[name].get("session_epoch", 0) + 1
    save_users(users)
    print(f"Passwort für „{name}“ geändert. Bestehende Anmeldungen wurden beendet.")


def cmd_remove(name):
    users = load_users()
    name = find_name(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    admins = [n for n, u in users.items() if u.get("is_admin")]
    if users[name].get("is_admin") and len(admins) <= 1:
        sys.exit("Abbruch: Der letzte Administrator kann nicht gelöscht werden."
                 " Erst einen anderen Admin anlegen.")
    del users[name]
    save_users(users)
    print(f"Benutzer „{name}“ gelöscht. ({len(users)} Benutzer verbleiben)"
          " Eine bestehende Anmeldung wird beim nächsten Aufruf beendet.")


def cmd_list():
    users = load_users()
    if not users:
        print("Keine Benutzer angelegt."
              " Ersten Benutzer anlegen mit: python manage_users.py add <name>")
        return
    print(f"{len(users)} Benutzer:")
    for name, info in sorted(users.items()):
        created = (info.get("created") or "").split("T")[0]
        role = "Administrator" if info.get("is_admin") else "Benutzer"
        created_txt = f", angelegt {created}" if created else ""
        print(f"  - {name} [{role}{created_txt}]")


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
