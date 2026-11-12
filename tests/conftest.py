"""Test-Fixtures.

DATA_DIR wird auf ein Wegwerf-Verzeichnis gesetzt, BEVOR dev importiert wird
(der Modul-Import von dev ruft db.init_db() auf und legt dort die SQLite-DB
an). REQUIRE_LOGIN bleibt aus -> Dev-Modus: user_is_admin() ist True, alle
Endpoints sind ohne Login-Session testbar.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="tickets-test-")
os.environ.pop("REQUIRE_LOGIN", None)
# Kein App-Service-Kontext im Test: WEBSITE_SITE_NAME wuerde REQUIRE_LOGIN
# per Fail-Safe-Default aktivieren; Rollenlisten sauber leer halten.
os.environ.pop("WEBSITE_SITE_NAME", None)
os.environ.pop("ADMIN_USERS", None)
os.environ.pop("TEAM_USERS", None)

import dev  # noqa: E402,F401  # laedt die App samt allen Routen, erst NACH dem Setzen von DATA_DIR
import auth
import core


@pytest.fixture()
def prod_mode(monkeypatch):
    """Schaltet fuer einen Test den Produktionsmodus ein:
    prod_mode(admins=[...], team=[...], heads=[...], hr=[...]). Einzige
    Stelle, die weiss, wo die Schalter liegen. derive_assignees=True leitet
    die Bearbeiter-Liste wie beim App-Start aus den Rollenlisten ab."""
    def enable(admins=(), team=(), heads=(), hr=(), derive_assignees=False):
        admins, team, heads, hr = (frozenset(u.casefold() for u in group)
                                   for group in (admins, team, heads, hr))
        monkeypatch.setattr(core, "REQUIRE_LOGIN", True)
        monkeypatch.setattr(auth, "ADMIN_USERS", admins)
        monkeypatch.setattr(auth, "TEAM_USERS", team)
        monkeypatch.setattr(auth, "DEPARTMENT_HEAD_USERS", heads)
        monkeypatch.setattr(auth, "HR_USERS", hr)
        if derive_assignees:
            names, upn_map = auth._derive_assignees(admins | team,
                                                   auth._ASSIGNEE_FALLBACK)
            monkeypatch.setattr(auth, "ASSIGNEES", names)
            monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME", upn_map)
    return enable


@pytest.fixture()
def client():
    core.app.config["TESTING"] = True
    with core.app.test_client() as c:
        yield c
