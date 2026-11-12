"""Startpruefungen (I3, D8, I4).

Auf App Service (WEBSITE_SITE_NAME gesetzt) bricht der Import ab, wenn
REQUIRE_LOGIN aus oder falsch geschrieben ist oder DATA_DIR fehlt - statt
still ohne Rollenschutz zu laufen bzw. Daten an einen Ort zu schreiben, den
der naechste Deploy ersetzt. Eine Session-Konfiguration gibt es nicht mehr:
SECRET_KEY und SESSION_HOURS spielen fuer den Start keine Rolle.

Jeder Fall laeuft in einem eigenen Prozess, weil die Pruefungen beim Import
von dev greifen.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
_SETTINGS = ("REQUIRE_LOGIN", "DATA_DIR", "WEBSITE_SITE_NAME", "SECRET_KEY",
             "SESSION_HOURS", "DATABASE_URL", "ADMIN_USERS", "TEAM_USERS")


def _import_dev(**env):
    full = {k: v for k, v in os.environ.items() if k not in _SETTINGS}
    full.update(env)
    return subprocess.run(
        [sys.executable, "-c", "import dev; print('REQUIRE_LOGIN', dev.REQUIRE_LOGIN)"],
        cwd=REPO, env=full, capture_output=True, text=True)


def test_app_service_mit_korrekten_settings_startet_ohne_secret_key(tmp_path):
    r = _import_dev(WEBSITE_SITE_NAME="aucom-it-tickets", REQUIRE_LOGIN="true",
                    DATA_DIR=str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "REQUIRE_LOGIN True" in r.stdout


def test_app_service_ohne_require_login_ist_trotzdem_geschuetzt(tmp_path):
    r = _import_dev(WEBSITE_SITE_NAME="aucom-it-tickets", DATA_DIR=str(tmp_path))
    assert r.returncode == 0, r.stderr
    assert "REQUIRE_LOGIN True" in r.stdout


@pytest.mark.parametrize("wert", ["ture", "wahr", "enabled", "false"])
def test_app_service_bricht_ab_wenn_require_login_nicht_an_ist(tmp_path, wert):
    r = _import_dev(WEBSITE_SITE_NAME="aucom-it-tickets", REQUIRE_LOGIN=wert,
                    DATA_DIR=str(tmp_path))
    assert r.returncode != 0
    assert "REQUIRE_LOGIN" in r.stderr


def test_app_service_bricht_ab_wenn_data_dir_fehlt():
    r = _import_dev(WEBSITE_SITE_NAME="aucom-it-tickets", REQUIRE_LOGIN="true")
    assert r.returncode != 0
    assert "DATA_DIR" in r.stderr


def test_lokal_startet_die_app_ohne_login_und_ignoriert_session_settings(tmp_path):
    r = _import_dev(DATA_DIR=str(tmp_path), SESSION_HOURS="12h")
    assert r.returncode == 0, r.stderr
    assert "REQUIRE_LOGIN False" in r.stdout
