"""Tests fuer die Wissensdatenbank (v1.0.0): Loesungs-Pflichtfeld bei
'Erledigt' und die Suche ueber geloeste Tickets (inkl. Langzeitarchiv)."""
import dev


def _create(client, **kw):
    body = {"user": "Max", "message": "Testnachricht"}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


# --- Loesungs-Pflichtfeld bei "Erledigt" ---

def test_erledigt_ohne_loesung_wird_abgelehnt(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert r.status_code == 400


def test_erledigt_mit_loesung_im_selben_patch_ok(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"status": "Erledigt", "loesung": "Neu gestartet, laeuft."})
    assert r.status_code == 200
    body = r.get_json()
    assert body["status"] == "Erledigt"
    assert body["loesung"] == "Neu gestartet, laeuft."


def test_erledigt_mit_bereits_gespeicherter_loesung_ok(client):
    t = _create(client)
    client.patch(f"/api/tickets/{t['id']}", json={"loesung": "Kabel getauscht."})
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert r.status_code == 200


def test_nicht_loesbar_ohne_loesung_ok(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Nicht lösbar"})
    assert r.status_code == 200


def test_loesung_zu_lang_wird_abgelehnt(client):
    t = _create(client)
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"loesung": "x" * (dev.MAX_LOESUNG_LEN + 1)})
    assert r.status_code == 400


# --- Wissenssuche ---

def test_wissen_findet_geloestes_ticket_per_loesungstext(client):
    t = _create(client, message="Drucker klemmt")
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt",
                       "loesung": "Papierstau entfernt hinten rechts."})
    hits = client.get("/api/wissen?q=Papierstau").get_json()
    assert any(h["id"] == t["id"] for h in hits)


def test_wissen_ignoriert_offene_tickets(client):
    t = _create(client, message="Irgendwas Sonderstichwort offen")
    hits = client.get("/api/wissen?q=Sonderstichwort").get_json()
    assert all(h["id"] != t["id"] for h in hits)


def test_wissen_durchsucht_langzeitarchiv(client):
    archived = {
        "id": "arch-wissen-1", "nr": 9999, "status": "Erledigt",
        "fehler": "VPN weg", "nachricht": "VPN bricht ab",
        "loesung": "Split-Tunnel deaktiviert.", "nutzer": "Erika",
        "datum": "2026-01-01T10:00:00", "typ": "Fehler",
    }
    dev.db.copy_to_archive([archived])
    hits = client.get("/api/wissen?q=Split-Tunnel").get_json()
    assert any(h["id"] == "arch-wissen-1" for h in hits)
