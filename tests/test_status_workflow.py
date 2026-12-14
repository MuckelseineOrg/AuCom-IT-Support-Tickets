"""Tests fuer das erweiterte Statusmodell (v0.9.0).

Neu: "In Arbeit" und "Wartet" als offene Status. Beide zaehlen zum
offen-Bucket, setzen KEIN geloest_am (kein Archiv-Sweep) und der Wechsel
auf "In Arbeit" weist das Ticket automatisch dem handelnden Supporter zu,
wenn noch kein Bearbeiter gesetzt ist und sein Anzeigename in der
Bearbeiter-Liste steht.
"""
from datetime import datetime, timezone

import pytest

import db

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
ADMIN = "moritz.fleuter@aucom.com"   # -> Bearbeiter "Moritz Fleuter"
TEAM = "sandra.sonstwer@aucom.com"   # -> Bearbeiter "Sandra Sonstwer"


@pytest.fixture()
def prod(prod_mode):
    """Produktionsmodus wie in test_auth: Header wird vertraut. Die
    Bearbeiter-Liste wird - wie beim App-Start - aus den Rollenlisten
    abgeleitet."""
    prod_mode(admins=[ADMIN], team=[TEAM], derive_assignees=True)


def make_ticket(client, headers=None, **overrides):
    payload = {"user": "Melder", "message": "Drucker druckt nicht"}
    payload.update(overrides)
    resp = client.post("/api/tickets", json=payload, headers=headers or {})
    assert resp.status_code == 201
    return resp.get_json()


def patch_ticket(client, ticket_id, payload, headers=None):
    resp = client.patch(f"/api/tickets/{ticket_id}", json=payload,
                        headers=headers or {})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()


def ids_in_bucket(client, bucket, headers=None):
    resp = client.get(f"/api/tickets?bucket={bucket}", headers=headers or {})
    assert resp.status_code == 200
    grouped = resp.get_json()
    return {t["id"] for day in grouped.values() for t in day}


# ---------------------------------------------------------------------------
# Statusliste / Buckets
# ---------------------------------------------------------------------------

def test_config_contains_all_status(client):
    resp = client.get("/api/config")
    assert resp.get_json()["status"] == [
        "Offen", "In Arbeit", "Wartet", "Erledigt", "Nicht lösbar"]


def test_open_bucket_contains_in_arbeit_and_wartet(client):
    t1 = make_ticket(client)
    t2 = make_ticket(client)
    patch_ticket(client, t1["id"], {"status": "In Arbeit"})
    patch_ticket(client, t2["id"], {"status": "Wartet"})

    offen = ids_in_bucket(client, "offen")
    assert t1["id"] in offen and t2["id"] in offen
    archiv = ids_in_bucket(client, "archiv")
    assert t1["id"] not in archiv and t2["id"] not in archiv


def test_unknown_status_is_rejected(client):
    t = make_ticket(client)
    resp = client.patch(f"/api/tickets/{t['id']}", json={"status": "Quatsch"})
    assert resp.status_code == 400


def test_summary_counts_new_status(client):
    t = make_ticket(client)
    patch_ticket(client, t["id"], {"status": "In Arbeit"})
    summary = client.get("/api/tickets/summary?bucket=offen").get_json()
    assert summary["by_status"].get("In Arbeit", 0) >= 1


def test_summary_total_zaehlt_den_bucket(client):
    make_ticket(client)
    erledigt = make_ticket(client)
    patch_ticket(client, erledigt["id"], {"status": "Erledigt", "loesung": "fertig"})
    summary = client.get("/api/tickets/summary?bucket=offen").get_json()
    assert summary["total"] == sum(summary["by_status"].values()) == 1
    assert "by_date" not in summary


# ---------------------------------------------------------------------------
# geloest_am bleibt eine reine Archiv-Angelegenheit
# ---------------------------------------------------------------------------

def test_open_status_do_not_set_geloest_am(client):
    t = make_ticket(client)
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"})
    assert updated["geloest_am"] is None
    updated = patch_ticket(client, t["id"], {"status": "Wartet"})
    assert updated["geloest_am"] is None


def test_reopen_to_in_arbeit_clears_geloest_am(client):
    t = make_ticket(client)
    updated = patch_ticket(client, t["id"], {"status": "Erledigt", "loesung": "erledigt"})
    assert updated["geloest_am"] is not None
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"})
    assert updated["geloest_am"] is None
    assert t["id"] in ids_in_bucket(client, "offen")


def test_reopen_nicht_loesbar_setzt_datum_auf_heute(client):
    t = make_ticket(client)
    patch_ticket(client, t["id"], {"status": "Nicht lösbar"})
    tickets = db.get_tickets()
    for x in tickets:
        x["datum"] = "2020-01-01T10:00:00"
    db.save_tickets(tickets)
    updated = patch_ticket(client, t["id"], {"status": "Offen"})
    assert updated["datum"][:10] == datetime.now(timezone.utc).date().isoformat()


# ---------------------------------------------------------------------------
# Auto-Zuweisung beim Wechsel auf "In Arbeit"
# ---------------------------------------------------------------------------

def test_in_arbeit_autoassigns_acting_supporter(client, prod):
    t = make_ticket(client, headers={PRINCIPAL: ADMIN})
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"},
                           headers={PRINCIPAL: ADMIN})
    assert updated["bearbeiter"] == "Moritz Fleuter"


def test_in_arbeit_autoassigns_acting_team_member(client, prod):
    """Team-Mitglieder sind jetzt selbst Bearbeiter - auch sie beanspruchen
    das Ticket beim Wechsel auf 'In Arbeit'."""
    t = make_ticket(client, headers={PRINCIPAL: TEAM})
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"},
                           headers={PRINCIPAL: TEAM})
    assert updated["bearbeiter"] == "Sandra Sonstwer"


def test_in_arbeit_keeps_existing_bearbeiter(client, prod):
    t = make_ticket(client, headers={PRINCIPAL: ADMIN},
                    bearbeiter="Sandra Sonstwer")
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"},
                           headers={PRINCIPAL: ADMIN})
    assert updated["bearbeiter"] == "Sandra Sonstwer"


def test_in_arbeit_explicit_bearbeiter_in_same_patch_wins(client, prod):
    t = make_ticket(client, headers={PRINCIPAL: ADMIN})
    updated = patch_ticket(client, t["id"],
                           {"status": "In Arbeit",
                            "bearbeiter": "Sandra Sonstwer"},
                           headers={PRINCIPAL: ADMIN})
    assert updated["bearbeiter"] == "Sandra Sonstwer"


def test_in_arbeit_no_autoassign_in_dev_mode(client):
    """Dev-Modus: Actor ist 'lokal' - kein Eintrag der Bearbeiter-Liste."""
    t = make_ticket(client)
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"})
    assert updated["bearbeiter"] == ""


def test_in_arbeit_no_autoassign_when_already_in_arbeit(client, prod):
    """Erneutes Senden desselben Status ist kein Statuswechsel."""
    t = make_ticket(client, headers={PRINCIPAL: ADMIN})
    patch_ticket(client, t["id"], {"status": "In Arbeit"},
                 headers={PRINCIPAL: ADMIN})
    # Bearbeiter wieder entfernen, Status erneut "In Arbeit" senden
    patch_ticket(client, t["id"], {"bearbeiter": ""},
                 headers={PRINCIPAL: ADMIN})
    updated = patch_ticket(client, t["id"], {"status": "In Arbeit"},
                           headers={PRINCIPAL: ADMIN})
    assert updated["bearbeiter"] == ""


def test_autoassign_lands_in_audit(client, prod):
    t = make_ticket(client, headers={PRINCIPAL: ADMIN})
    patch_ticket(client, t["id"], {"status": "In Arbeit"},
                 headers={PRINCIPAL: ADMIN})
    entries = client.get("/api/audit",
                         headers={PRINCIPAL: ADMIN}).get_json()
    latest = entries[0]["details"]
    assert "automatisch" in latest and "Moritz Fleuter" in latest
