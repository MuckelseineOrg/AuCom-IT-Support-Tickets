"""Tests fuer erledigte Aufgaben: Tickets der Art 'Aufgabe' brauchen fuer
'Erledigt' keinen Loesungstext und stehen in einer eigenen Ansicht
(/aufgaben), getrennt von der Wissensdatenbank (geloeste Fehler)."""
from datetime import datetime, timedelta

import core
import db
import jobs


def _create(client, typ, **kw):
    body = {"user": "Max", "message": "Testnachricht", "typ": typ}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def _ids(client, url):
    data = client.get(url).get_json()
    return {t["id"] for t in (sum(data.values(), []) if isinstance(data, dict) else data)}


AUFGABEN = "/api/tickets?bucket=aufgaben"


def test_aufgabe_ohne_loesung_erledigen_ok(client):
    t = _create(client, "Aufgabe")
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert r.status_code == 200
    assert r.get_json()["status"] == "Erledigt"


def test_fehler_ohne_loesung_bleibt_abgelehnt(client):
    t = _create(client, "Fehler")
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert r.status_code == 400


def test_erledigte_aufgabe_steht_unter_aufgaben_nicht_im_wissen(client):
    ohne = _create(client, "Aufgabe", fehler="Laptop einrichten")
    mit = _create(client, "Aufgabe", fehler="Konto anlegen")
    fehler = _create(client, "Fehler", fehler="Drucker offline")
    client.patch(f"/api/tickets/{ohne['id']}", json={"status": "Erledigt"})
    client.patch(f"/api/tickets/{mit['id']}",
                 json={"status": "Erledigt", "loesung": "Angelegt und Lizenz zugewiesen."})
    client.patch(f"/api/tickets/{fehler['id']}",
                 json={"status": "Erledigt", "loesung": "Neu gestartet."})

    aufgaben, wissen = _ids(client, AUFGABEN), _ids(client, "/api/wissen")
    assert {ohne["id"], mit["id"]} <= aufgaben and fehler["id"] not in aufgaben
    assert fehler["id"] in wissen and not {ohne["id"], mit["id"]} & wissen


def test_aufgaben_aus_dem_langzeitarchiv_einmal_und_markiert(client):
    alt = _create(client, "Aufgabe", fehler="Alter Laptop")
    neu = _create(client, "Aufgabe", fehler="Neuer Laptop")
    for t in (alt, neu):
        client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == alt["id"])["geloest_am"] = (
            datetime.now() - timedelta(days=91)).isoformat()
        db.save_tickets(tickets)
    jobs.run_sweep()
    db.copy_to_archive([neu])  # an archived copy of a live ticket stays hidden

    rows = sum(client.get(AUFGABEN).get_json().values(), [])
    by_id = {}
    for r in rows:
        by_id.setdefault(r["id"], []).append(r)
    assert len(by_id[alt["id"]]) == 1 and by_id[alt["id"]][0]["archiviert"] is True
    assert len(by_id[neu["id"]]) == 1 and "archiviert" not in by_id[neu["id"]][0]
    summary = client.get("/api/tickets/summary?bucket=aufgaben").get_json()
    assert summary["by_status"] == {"Erledigt": 2}


def test_offene_aufgabe_steht_nicht_unter_aufgaben(client):
    t = _create(client, "Aufgabe")
    assert t["id"] not in _ids(client, AUFGABEN)


def test_erledigte_aufgabe_ohne_loesung_wird_nicht_zum_fehler(client):
    t = _create(client, "Aufgabe")
    client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    r = client.patch(f"/api/tickets/{t['id']}", json={"typ": "Fehler"})
    assert r.status_code == 400


def test_aufgaben_seite_ist_wie_das_dashboard_gebaut(client):
    html = client.get("/aufgaben").get_data(as_text=True)
    assert "<h1>Erledigte Aufgaben</h1>" in html
    assert 'const PAGE = "aufgaben"' in html and 'id="ticketModal"' in html
    wissen = client.get("/wissen").get_data(as_text=True)
    assert "<h1>Wissensdatenbank</h1>" in wissen and "'/api/wissen'" in wissen
