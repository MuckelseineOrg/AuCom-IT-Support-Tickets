"""Vom Team im Dashboard angelegte Tickets: Ticketersteller (nutzer) ist das
Team-Mitglied, das das Ticket anlegt; der eingetippte Ansprechpartner bleibt
wörtlich Ansprechpartner. Altbestand wird einmalig aus dem Protokoll berichtigt."""
import base64
import json

import pytest

import db
import tickets

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
PRINCIPAL_CLAIMS = "X-MS-CLIENT-PRINCIPAL"
TEAM = "alex.neemann@aucom.com"


def _claims(name, upn):
    payload = {"auth_typ": "aad", "claims": [{"typ": "name", "val": name},
                                             {"typ": "preferred_username", "val": upn}]}
    return base64.b64encode(json.dumps(payload).encode()).decode()


@pytest.fixture()
def prod(prod_mode):
    prod_mode(team=[TEAM])


def test_ersteller_ist_angemeldet_als(client, prod):
    r = client.post("/api/tickets",
                    headers={PRINCIPAL: TEAM, PRINCIPAL_CLAIMS: _claims("Alex Neemann", TEAM)},
                    json={"user": "Tobi", "message": "AP aufbauen",
                          "ansprechpartner": "Dorle, Logistik"})
    assert r.status_code == 201
    t = r.get_json()
    assert t["nutzer"] == "Alex Neemann"
    assert t["ansprechpartner"] == "Dorle, Logistik"
    assert t["ersteller"] == TEAM


def test_ohne_ansprechpartner_erlaubt(client, prod):
    r = client.post("/api/tickets", headers={PRINCIPAL: TEAM},
                    json={"message": "Restwert Notebooks"})
    assert r.status_code == 201
    assert r.get_json()["ansprechpartner"] == ""


def _alt(id_, nutzer, ansprechpartner="", source="manual"):
    return {"id": id_, "nr": 1, "datum": "2026-12-09T09:54:00", "nutzer": nutzer,
            "ansprechpartner": ansprechpartner, "fehler": "x", "nachricht": "x",
            "typ": "Aufgabe", "status": "Offen", "source": source}


def _audit_erstellt(id_, upn):
    db.append_audit({"zeit": "2026-12-09T09:54:00", "benutzer": upn,
                     "aktion": "Ticket erstellt", "details": "", "ticket_id": id_}, 5000)


def test_altbestand_aus_protokoll(client):
    db.save_tickets([_alt("a", "Tobi"), _alt("b", "Dorle", "Stefka"),
                     _alt("c", "Max", source="mitarbeiter"), _alt("d", "Ohne Protokoll")])
    _audit_erstellt("a", TEAM)
    _audit_erstellt("b", TEAM)
    _audit_erstellt("c", "max.muster@aucom.com")

    tickets.migrate_team_reporters()
    tickets.migrate_team_reporters()  # second run changes nothing

    by_id = {t["id"]: t for t in db.get_tickets()}
    assert (by_id["a"]["nutzer"], by_id["a"]["ansprechpartner"]) == ("Alex Neemann", "Tobi")
    assert (by_id["b"]["nutzer"], by_id["b"]["ansprechpartner"]) == ("Alex Neemann", "Dorle, Stefka")
    assert by_id["a"]["ersteller"] == TEAM
    assert by_id["c"]["nutzer"] == "Max" and "ersteller" not in by_id["c"]
    assert by_id["d"]["nutzer"] == "Ohne Protokoll" and "ersteller" not in by_id["d"]
