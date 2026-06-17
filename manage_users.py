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
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from io_utils import atomic_write_json
from user_management import (find_user, is_last_admin, new_user_entry,
                             read_password, set_password, validate_new_user,
                             MIN_PASSWORD_LEN)

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / "config.ini")
# Same logic as dev.py: DATA_DIR overrides the default directory
DATA_DIR = Path(os.environ.get("DATA_DIR") or (BASE_DIR / "data"))
USERS_FILE = DATA_DIR / "users.json"


def load_users():
    if USERS_FILE.exists():
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


def save_users(users):
    # Atomic write shared with the server (write temp + fsync + replace)
    atomic_write_json(USERS_FILE, users)


def prompt_password():
    pw = read_password("Passwort: ")
    if len(pw) < MIN_PASSWORD_LEN:
        sys.exit(f"Abbruch: Passwort muss mindestens {MIN_PASSWORD_LEN} Zeichen haben.")
    # Confirmation only in interactive mode. With pipe input (script/test)
    # there is no second line - a prompt would otherwise fail misleadingly.
    if sys.stdin.isatty():
        confirm = read_password("Passwort wiederholen: ")
        if pw != confirm:
            sys.exit("Abbruch: Passwörter stimmen nicht überein.")
    return pw


def cmd_add(name, make_admin=False):
    users = load_users()
    existing, _ = find_user(users, name)
    if existing:
        sys.exit(f"Abbruch: Benutzer „{existing}“ existiert bereits"
                 f" (Login ist nicht groß-/kleinschreibungssensitiv)."
                 f" Passwort ändern mit: python manage_users.py password {existing}")
    # The first user always becomes administrator (otherwise nobody could manage)
    is_admin = make_admin or len(users) == 0
    pw = prompt_password()
    error = validate_new_user(name, pw, users)
    if error:
        sys.exit(f"Abbruch: {error}")
    users[name] = new_user_entry(pw, is_admin)
    save_users(users)
    role = " (Administrator)" if is_admin else ""
    print(f"Benutzer „{name}“{role} angelegt. ({len(users)} Benutzer gesamt)")


def cmd_admin(name, revoke=False):
    users = load_users()
    name, _ = find_user(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    if revoke:
        if is_last_admin(users, name):
            sys.exit("Abbruch: Der letzte Administrator kann nicht herabgestuft werden.")
        users[name]["is_admin"] = False
        print(f"„{name}“ ist kein Administrator mehr.")
    else:
        users[name]["is_admin"] = True
        print(f"„{name}“ ist jetzt Administrator.")
    save_users(users)


def cmd_password(name):
    users = load_users()
    name, _ = find_user(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    pw = prompt_password()
    set_password(users[name], pw)
    save_users(users)
    print(f"Passwort für „{name}“ geändert. Bestehende Anmeldungen wurden beendet.")


def cmd_remove(name):
    users = load_users()
    name, _ = find_user(users, name)
    if name is None:
        sys.exit("Abbruch: Benutzer nicht gefunden.")
    if is_last_admin(users, name):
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
