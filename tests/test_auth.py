"""Tests fuer die Easy-Auth-Identitaet und die Zugriffsgrenzen.

Modell: Vor der App sitzt Azure Easy Auth (nur AuCom-Entra-Konten). Die App
liest die Identitaet aus X-MS-CLIENT-PRINCIPAL-NAME (von App Service gesetzt,
clientseitige Kopien werden am Edge entfernt) - aber NUR bei REQUIRE_LOGIN=true.
Rollen kommen aus den App-Settings ADMIN_USERS/TEAM_USERS (UPN-Listen,
case-insensitiv). Ein Passwort gibt es nicht mehr: jeder Tenant-Nutzer meldet
Tickets direkt über die Entra-Identität (v0.10.0).
"""
import base64
import json

import pytest

import dev

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
PRINCIPAL_CLAIMS = "X-MS-CLIENT-PRINCIPAL"
ADMIN = "moritz.fleuter@aucom.com"
TEAM = "tobias.tester@aucom.com"
STRANGER = "max.mustermann@aucom.com"


def _principal_header(name, upn):
    """Baut den X-MS-CLIENT-PRINCIPAL-Header, wie Easy Auth ihn liefert
    (Base64-JSON mit Claims)."""
    payload = {"auth_typ": "aad", "claims": [
        {"typ": "name", "val": name},
        {"typ": "preferred_username", "val": upn},
    ]}
    return base64.b64encode(json.dumps(payload).encode()).decode()


def _all_tickets(client):
    """Alle Tickets (flach) über die Team-API, unabhängig von der Datums-
    Gruppierung."""
    grouped = client.get("/api/tickets", headers={PRINCIPAL: ADMIN}).get_json()
    return [t for day in grouped.values() for t in day]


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
# Melder-Flow (Identität statt Passwort)
# ---------------------------------------------------------------------------

def test_old_gast_url_redirects_to_mitarbeiter(client):
    resp = client.get("/gast")
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith("/mitarbeiter")


def test_landing_has_no_password_prompt(client):
    landing = client.get("/").get_data(as_text=True)
    assert "Passwort" not in landing
    assert "Gast" not in landing


# ---------------------------------------------------------------------------
# MS-Login für alle (v0.10.0): Identität statt Mitarbeiter-Passwort
# ---------------------------------------------------------------------------

def test_display_name_from_claims(client, prod):
    with dev.app.test_request_context(headers={
            PRINCIPAL: ADMIN,
            PRINCIPAL_CLAIMS: _principal_header("Moritz Fleuter", ADMIN)}):
        assert dev.principal_display_name() == "Moritz Fleuter"


def test_display_name_falls_back_to_upn(client, prod):
    with dev.app.test_request_context(headers={PRINCIPAL: ADMIN}):
        assert dev.principal_display_name() == ADMIN


def test_any_identity_can_create_ticket_without_password(client, prod):
    resp = client.post("/api/mitarbeiter/tickets", headers={PRINCIPAL: STRANGER},
                       json={"message": "Maus defekt"})
    assert resp.status_code == 201


def test_reporter_name_comes_from_identity(client, prod):
    client.post("/api/mitarbeiter/tickets",
                headers={PRINCIPAL: ADMIN,
                         PRINCIPAL_CLAIMS: _principal_header("Moritz Fleuter", ADMIN)},
                json={"user": "Fremder Name", "message": "Bildschirm schwarz"})
    ticket = next(t for t in _all_tickets(client)
                  if t["nachricht"] == "Bildschirm schwarz")
    assert ticket["nutzer"] == "Moritz Fleuter"


def test_ansprechpartner_stored_via_reporter_form(client, prod):
    client.post("/api/mitarbeiter/tickets", headers={PRINCIPAL: STRANGER},
                json={"message": "Telefon klingelt nicht",
                      "ansprechpartner": "Anna, Buchhaltung, -123"})
    ticket = next(t for t in _all_tickets(client)
                  if t["nachricht"] == "Telefon klingelt nicht")
    assert ticket["ansprechpartner"] == "Anna, Buchhaltung, -123"


def test_ansprechpartner_stored_via_team_form(client, prod):
    resp = client.post("/api/tickets", headers={PRINCIPAL: ADMIN},
                       json={"user": "Max", "message": "Drucker offline",
                             "ansprechpartner": "Tom, IT, -456"})
    assert resp.status_code == 201
    assert resp.get_json()["ansprechpartner"] == "Tom, IT, -456"


def test_staff_admin_endpoints_removed(client, prod):
    assert client.get("/api/mitarbeiter", headers={PRINCIPAL: ADMIN}).status_code == 404
    assert client.post("/api/mitarbeiter/password", headers={PRINCIPAL: ADMIN},
                       json={"password": "x" * 8}).status_code == 404
    assert client.delete("/api/mitarbeiter", headers={PRINCIPAL: ADMIN}).status_code == 404
    assert client.get("/mitarbeiter/logout", headers={PRINCIPAL: ADMIN}).status_code == 404


def test_mitarbeiter_page_shows_form_without_password(client, prod):
    html = client.get("/mitarbeiter", headers={PRINCIPAL: STRANGER}).get_data(as_text=True)
    assert "Ticket erstellen" in html
    assert "Passwort" not in html
