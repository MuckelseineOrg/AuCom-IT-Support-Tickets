"""Tests fuer die Wissensdatenbank (v1.0.0): Loesungs-Pflichtfeld bei
'Erledigt' und die Suche ueber geloeste Tickets (inkl. Langzeitarchiv)."""
import dev
import tickets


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
                     json={"loesung": "x" * (tickets.MAX_LOESUNG_LEN + 1)})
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


def test_wissen_findet_per_ansprechpartner(client):
    t = _create(client, ansprechpartner="Sondermelder", message="Drucker klemmt")
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "Papierstau entfernt."})
    hits = client.get("/api/wissen?q=Sondermelder").get_json()
    assert any(h["id"] == t["id"] for h in hits)


def test_wissen_findet_per_bearbeiter(client):
    t = _create(client, message="Drucker klemmt")
    client.patch(f"/api/tickets/{t['id']}", json={"bearbeiter": "Moritz"})
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "Papierstau entfernt."})
    hits = client.get("/api/wissen?q=Moritz").get_json()
    assert any(h["id"] == t["id"] for h in hits)


def test_wissen_findet_per_mitbearbeiter(client):
    t = _create(client, message="Drucker klemmt")
    client.patch(f"/api/tickets/{t['id']}", json={"mitbearbeiter": ["Tobias"]})
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "Papierstau entfernt."})
    hits = client.get("/api/wissen?q=Tobias").get_json()
    assert any(h["id"] == t["id"] for h in hits)


def test_wissen_liefert_volle_ticketdaten(client):
    t = _create(client, message="Drucker klemmt hinten")
    client.patch(f"/api/tickets/{t['id']}",
                 json={"bearbeiter": "Moritz", "mitbearbeiter": ["Tobias"]})
    client.patch(f"/api/tickets/{t['id']}",
                 json={"status": "Erledigt", "loesung": "Papierstau entfernt."})
    hit = next(h for h in client.get("/api/wissen").get_json() if h["id"] == t["id"])
    assert hit["nachricht"] == "Drucker klemmt hinten"
    assert hit["bearbeiter"] == "Moritz"
    assert hit["mitbearbeiter"] == ["Tobias"]
    assert hit["status"] == "Erledigt"
    for f in ("bilder", "schritte", "kommentare"):
        assert f in hit
    assert hit["archiviert"] is False


def test_wissen_archiv_hit_ist_markiert(client):
    archived = {
        "id": "arch-wissen-2", "nr": 9998, "status": "Erledigt",
        "fehler": "VPN weg", "nachricht": "VPN bricht ab",
        "loesung": "Split-Tunnel deaktiviert.", "nutzer": "Erika",
        "datum": "2026-01-01T10:00:00", "typ": "Fehler",
    }
    dev.db.copy_to_archive([archived])
    hit = next(h for h in client.get("/api/wissen?q=Split-Tunnel").get_json()
               if h["id"] == "arch-wissen-2")
    assert hit["archiviert"] is True
