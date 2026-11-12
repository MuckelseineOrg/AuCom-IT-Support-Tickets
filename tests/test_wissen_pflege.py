"""Tests fuer den Pflegepfad der Wissensdatenbank: Loesung korrigieren, Ticket
wieder oeffnen, Archiveintraege aendern und loeschen (nur Admins).

Die Datenbank wird von allen Tests geteilt, darum hat jeder Test ein eigenes
Kunstwort im Betreff.
"""
from datetime import datetime, timedelta

import db
import dev
import jobs
import core

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
ADMIN = "admin@aucom.com"
TEAM = "team@aucom.com"


def _solved(client, fehler, loesung):
    r = client.post("/api/tickets", json={"user": "Max", "fehler": fehler,
                                          "message": fehler})
    assert r.status_code == 201
    r = client.patch(f"/api/tickets/{r.get_json()['id']}",
                     json={"status": "Erledigt", "loesung": loesung})
    assert r.status_code == 200
    return r.get_json()


def _swept(client, fehler, loesung):
    """Eintrag, der samt einem Bild im Langzeitarchiv liegt."""
    t = _solved(client, fehler, loesung)
    att_id = "att-" + t["id"]
    db.insert_attachment({"id": att_id, "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"abc"})
    alt = (datetime.now() - timedelta(days=jobs.SWEEP_AFTER_DAYS + 1)).isoformat()
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == t["id"]).update(
            geloest_am=alt, bilder=[att_id])
        db.save_tickets(tickets)
    jobs.run_sweep()
    return t, att_id


def _entry(client, q, ticket_id):
    hits = client.get("/api/wissen", query_string={"q": q}).get_json()
    return next((h for h in hits if h["id"] == ticket_id), None)


def _audit_actions(client, ticket_id):
    return [e["aktion"] for e in client.get("/api/audit").get_json()
            if e.get("ticket_id") == ticket_id]


# --- Eintrag im laufenden Bestand (W3) ---

def test_loesung_eines_eintrags_laesst_sich_korrigieren(client):
    t = _solved(client, "Amethystpflege", "falsche Loesung")
    r = client.patch(f"/api/tickets/{t['id']}", json={"loesung": "richtige Loesung"})
    assert r.status_code == 200
    assert _entry(client, "Amethystpflege", t["id"])["loesung"] == "richtige Loesung"


def test_wieder_oeffnen_bringt_das_ticket_zurueck_ins_dashboard(client):
    t = _solved(client, "Turmalinpflege", "war doch nicht behoben")
    r = client.patch(f"/api/tickets/{t['id']}", json={"status": "Offen"})
    assert r.status_code == 200
    assert r.get_json()["geloest_am"] is None
    assert _entry(client, "Turmalinpflege", t["id"]) is None
    board = {x["id"] for day in client.get("/api/tickets").get_json().values()
             for x in day}
    assert t["id"] in board


# --- Eintrag im Langzeitarchiv (W4) ---

def test_admin_korrigiert_eine_loesung_im_archiv(client):
    t, _ = _swept(client, "Citrinpflege", "falsche Loesung")
    r = client.patch(f"/api/archiv/tickets/{t['id']}",
                     json={"loesung": "  richtige Loesung  "})
    assert r.status_code == 200
    hit = _entry(client, "Citrinpflege", t["id"])
    assert hit["archiviert"] is True
    assert hit["loesung"] == "richtige Loesung"
    assert "Archiveintrag geändert" in _audit_actions(client, t["id"])


def test_archivloesung_eines_erledigten_tickets_darf_nicht_leer_werden(client):
    t, _ = _swept(client, "Granatpflege", "bleibt stehen")
    for body in ({"loesung": "   "}, {"loesung": 5}, {"loesung": "x" * 2001}, {}):
        r = client.patch(f"/api/archiv/tickets/{t['id']}", json=body)
        assert r.status_code == 400, body
    assert _entry(client, "Granatpflege", t["id"])["loesung"] == "bleibt stehen"


def test_admin_loescht_einen_archiveintrag_samt_bildern(client):
    t, att_id = _swept(client, "Peridotpflege", "enthaelt ein Kennwort")
    assert client.get(f"/api/archiv/bilder/{att_id}").status_code == 200
    assert client.delete(f"/api/archiv/tickets/{t['id']}").status_code == 204
    assert _entry(client, "Peridotpflege", t["id"]) is None
    assert client.get(f"/api/archiv/bilder/{att_id}").status_code == 404
    assert "Archiveintrag gelöscht" in _audit_actions(client, t["id"])


def test_archiv_aendern_und_loeschen_nur_fuer_admins(client, prod_mode):
    t, _ = _swept(client, "Zirkonpflege", "bleibt stehen")
    prod_mode(admins=[ADMIN], team=[TEAM])
    path = f"/api/archiv/tickets/{t['id']}"
    for call in (lambda h: client.patch(path, json={"loesung": "neu"}, headers=h),
                 lambda h: client.delete(path, headers=h)):
        assert call({}).status_code == 401
        assert call({PRINCIPAL: TEAM}).status_code == 403
    hit = _entry_as(client, "Zirkonpflege", t["id"], TEAM)
    assert hit["loesung"] == "bleibt stehen"
    r = client.patch(path, json={"loesung": "neu"}, headers={PRINCIPAL: ADMIN})
    assert r.status_code == 200


def _entry_as(client, q, ticket_id, upn):
    hits = client.get("/api/wissen", query_string={"q": q},
                      headers={PRINCIPAL: upn}).get_json()
    return next((h for h in hits if h["id"] == ticket_id), None)


def test_seiten_zeigen_die_archivpflege_nur_admins(client, prod_mode):
    """Die Schaltflaechen haengen in beiden Seiten am Schalter IS_ADMIN."""
    prod_mode(admins=[ADMIN], team=[TEAM])
    for page in ("/wissen", "/langzeitarchiv"):
        team = client.get(page, headers={PRINCIPAL: TEAM}).get_data(as_text=True)
        admin = client.get(page, headers={PRINCIPAL: ADMIN}).get_data(as_text=True)
        assert "const IS_ADMIN = false;" in team, page
        assert "const IS_ADMIN = true;" in admin, page


def test_archiv_unbekannter_eintrag_404(client):
    assert client.patch("/api/archiv/tickets/gibt-es-nicht",
                        json={"loesung": "x"}).status_code == 404
    assert client.delete("/api/archiv/tickets/gibt-es-nicht").status_code == 404
