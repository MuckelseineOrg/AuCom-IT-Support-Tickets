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
os.environ.pop("DATABASE_URL", None)
# Kein App-Service-Kontext im Test: WEBSITE_SITE_NAME wuerde REQUIRE_LOGIN
# per Fail-Safe-Default aktivieren; Rollenlisten sauber leer halten.
os.environ.pop("WEBSITE_SITE_NAME", None)
os.environ.pop("ADMIN_USERS", None)
os.environ.pop("TEAM_USERS", None)

import dev  # noqa: E402  # Import erst NACH dem Setzen von DATA_DIR


@pytest.fixture()
def client():
    dev.app.config["TESTING"] = True
    with dev.app.test_client() as c:
        yield c
