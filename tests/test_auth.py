"""Tests fuer die Easy-Auth-Identitaet und die Zugriffsgrenzen.

Modell: Vor der App sitzt Azure Easy Auth (nur AuCom-Entra-Konten). Die App
liest die Identitaet aus X-MS-CLIENT-PRINCIPAL-NAME (von App Service gesetzt,
clientseitige Kopien werden am Edge entfernt) - aber NUR bei REQUIRE_LOGIN=true.
Rollen kommen aus den App-Settings ADMIN_USERS/TEAM_USERS (UPN-Listen,
case-insensitiv). Einen lokalen Passwort-Login gibt es nicht mehr; das einzige
verbleibende Passwort ist das Mitarbeiter-Passwort.
"""
import pytest

import dev

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
ADMIN = "moritz.fleuter@aucom.com"
TEAM = "tobias.tester@aucom.com"
STRANGER = "max.mustermann@aucom.com"


@pytest.fixture()
def prod(monkeypatch):
    """Produktionsmodus: Easy-Auth-Header wird vertraut, Rollen aus Listen."""
    monkeypatch.setattr(dev, "REQUIRE_LOGIN", True)
    monkeypatch.setattr(dev, "ADMIN_USERS", frozenset({ADMIN}))
    monkeypatch.setattr(dev, "TEAM_USERS", frozenset({TEAM}))


# ---------------------------------------------------------------------------
# Identitaet / Zugriffsgrenze
# ---------------------------------------------------------------------------

def test_api_without_identity_is_rejected(client, prod):
    resp = client.get("/api/tickets")
    assert resp.status_code == 401


def test_page_without_identity_redirects_to_landing(client, prod):
    resp = client.get("/dashboard")
    assert resp.status_code == 302
    assert resp.headers["Location"].rstrip("/") in ("", "http://localhost")


def test_team_member_can_list_tickets(client, prod):
    resp = client.get("/api/tickets", headers={PRINCIPAL: TEAM})
    assert resp.status_code == 200


def test_admin_counts_as_team(client, prod):
    resp = client.get("/api/tickets", headers={PRINCIPAL: ADMIN})
    assert resp.status_code == 200


def test_non_team_employee_gets_403(client, prod):
    resp = client.get("/api/tickets", headers={PRINCIPAL: STRANGER})
    assert resp.status_code == 403


def test_non_team_employee_page_redirects_to_landing(client, prod):
    resp = client.get("/dashboard", headers={PRINCIPAL: STRANGER})
    assert resp.status_code == 302


def test_backup_requires_admin(client, prod):
    assert client.get("/api/backup",
                      headers={PRINCIPAL: TEAM}).status_code == 403
    assert client.get("/api/backup",
                      headers={PRINCIPAL: ADMIN}).status_code == 200


def test_principal_match_is_case_insensitive(client, prod):
    resp = client.get("/api/backup",
                      headers={PRINCIPAL: "Moritz.Fleuter@AuCom.com"})
    assert resp.status_code == 200


def test_header_is_ignored_in_dev_mode(client):
    """Ohne REQUIRE_LOGIN (lokal) ist der Header bedeutungslos - Dev-Modus
    bleibt voll nutzbar, der Header wird nicht faelschlich vertraut."""
    resp = client.get("/api/tickets", headers={PRINCIPAL: STRANGER})
    assert resp.status_code == 200


def test_audit_actor_is_principal(client, prod):
    client.post("/api/tickets", headers={PRINCIPAL: ADMIN},
                json={"user": "Melder", "message": "Drucker brennt"})
    resp = client.get("/api/audit", headers={PRINCIPAL: ADMIN})
    assert resp.status_code == 200
    entry = resp.get_json()[0]
    assert entry["benutzer"] == ADMIN


def test_parse_userlist_accepts_commas_semicolons_and_case():
    parsed = dev._parse_userlist(" A@x.com, b@X.com ;c@x.com;;")
    assert parsed == frozenset({"a@x.com", "b@x.com", "c@x.com"})


# ---------------------------------------------------------------------------
# Lokaler Passwort-Login ist entfernt
# ---------------------------------------------------------------------------

def test_local_login_routes_are_gone(client):
    assert client.get("/login").status_code == 404
    assert client.get("/setup").status_code == 404
    assert client.get("/logout").status_code == 404
    assert client.get("/api/users").status_code == 404
    assert client.post("/api/users/self/password", json={}).status_code == 404


def test_landing_has_no_local_login_link(client):
    html = client.get("/").get_data(as_text=True)
    assert "/login" not in html


# ---------------------------------------------------------------------------
# Mitarbeiter-Flow (das einzige Passwort der App)
# ---------------------------------------------------------------------------

def test_staff_flow_with_staff_password(client, prod):
    with dev.app.test_request_context():
        dev.set_staff_password("streng-geheim")

    resp = client.post("/mitarbeiter", data={"password": "streng-geheim"},
                       headers={PRINCIPAL: STRANGER})
    assert resp.status_code == 302  # eingeloggt -> Ticketformular

    resp = client.post("/api/mitarbeiter/tickets", headers={PRINCIPAL: STRANGER},
                       json={"user": "Max", "message": "Maus defekt"})
    assert resp.status_code == 201


def test_staff_wrong_password_rejected(client, prod):
    with dev.app.test_request_context():
        dev.set_staff_password("streng-geheim")

    resp = client.post("/mitarbeiter", data={"password": "falsch"},
                       headers={PRINCIPAL: STRANGER})
    assert resp.status_code == 200
    assert "Passwort falsch" in resp.get_data(as_text=True)

    resp = client.post("/api/mitarbeiter/tickets", headers={PRINCIPAL: STRANGER},
                       json={"user": "Max", "message": "Maus defekt"})
    assert resp.status_code == 401


def test_old_gast_url_redirects_to_mitarbeiter(client):
    resp = client.get("/gast")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/mitarbeiter")


def test_ui_texts_say_mitarbeiter_not_gast(client):
    landing = client.get("/").get_data(as_text=True)
    assert "Mitarbeiter-Passwort" in landing
    assert "Gast-Passwort" not in landing

    login = client.get("/mitarbeiter").get_data(as_text=True)
    assert "Mitarbeiter-Passwort" in login
    assert "Gast" not in login
