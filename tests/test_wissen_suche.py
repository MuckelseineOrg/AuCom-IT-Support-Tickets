"""Tests fuer Stichwortsuche, Vorschlaege und Begrenzung der Wissensdatenbank.

Die Datenbank wird von allen Tests geteilt, darum arbeitet jeder Test mit
eigenen Kunstwoertern (Quarzdrucker, Rubinscanner, ...).
"""
import db
import core

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"


def _solved(client, fehler, loesung, message=None):
    """Erledigtes Ticket mit festem Betreff und Loesung (Dev-Modus)."""
    r = client.post("/api/tickets", json={"user": "Max", "fehler": fehler,
                                          "message": message or fehler})
    assert r.status_code == 201
    t = r.get_json()
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"status": "Erledigt", "loesung": loesung})
    assert r.status_code == 200
    return r.get_json()


def _open(client, message):
    r = client.post("/api/tickets", json={"user": "Max", "message": message})
    assert r.status_code == 201
    return r.get_json()


def _set(ticket_id, **fields):
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == ticket_id).update(fields)
        db.save_tickets(tickets)


def _ids(client, q=""):
    return [h["id"] for h in
            client.get("/api/wissen", query_string={"q": q}).get_json()]


def _suggested(client, ticket_id):
    r = client.get(f"/api/tickets/{ticket_id}/vorschlaege")
    assert r.status_code == 200
    return [v["id"] for v in r.get_json()]


# --- Stichwortsuche: jedes Wort einzeln, bester Treffer zuerst (W8) ---

def test_jedes_wort_zaehlt_einzeln_und_der_beste_treffer_steht_oben(client):
    beide = _solved(client, "Quarzdrucker meldet im Fach einen Zinkstau", "Fach gereinigt")
    eins = _solved(client, "Quarzdrucker druckt blass", "Toner getauscht")
    keins = _solved(client, "Monitor flackert", "Kabel getauscht")
    ids = _ids(client, "Quarzdrucker Zinkstau")
    assert ids.index(beide["id"]) < ids.index(eins["id"])
    assert keins["id"] not in ids


def test_treffer_in_betreff_oder_loesung_zaehlt_mehr_als_im_text(client):
    schwach = _solved(client, "Bildschirm dunkel", "Helligkeit erhoeht",
                      message="Nebenbei ist auch der Rubinscanner laut")
    stark = _solved(client, "Rubinscanner zieht schief ein", "Walze gereinigt")
    _set(stark["id"], geloest_am="2026-01-01T08:00:00")  # aelter als 'schwach'
    ids = _ids(client, "Rubinscanner")
    assert ids.index(stark["id"]) < ids.index(schwach["id"])


def test_ticketnummer_trifft(client):
    t = _solved(client, "Saphirproblem", "behoben")
    assert _ids(client, f"#{t['nr']}") == [t["id"]]
    assert t["id"] in _ids(client, str(t["nr"]))


def test_schritte_und_kommentare_werden_durchsucht(client):
    t = _solved(client, "Topasgeraet startet nicht", "Netzteil getauscht")
    r = client.patch(f"/api/tickets/{t['id']}", json={
        "schritte": [{"id": "s1", "text": "Opalsicherung geprueft", "done": True}],
        "kommentare": [{"id": "k1", "text": "Jadekabel war lose", "extern": False}]})
    assert r.status_code == 200
    assert t["id"] in _ids(client, "Opalsicherung")
    assert t["id"] in _ids(client, "Jadekabel")


def test_fuellwoerter_zaehlen_nur_wenn_sonst_nichts_bleibt(client):
    t = _solved(client, "Achatserver nicht erreichbar", "Dienst gestartet")
    anderes = _solved(client, "Smaragdtelefon stumm", "war nicht eingesteckt")
    ids = _ids(client, "der Achatserver ist nicht da")
    assert t["id"] in ids
    assert anderes["id"] not in ids
    assert anderes["id"] in _ids(client, "nicht")


# --- Begrenzung der Antwort (W9) ---

def test_antwort_ist_auf_50_treffer_begrenzt_und_nennt_die_gesamtzahl(client, monkeypatch):
    archiv = [{"id": f"limit-{i}", "nr": 100000 + i, "status": "Erledigt",
               "fehler": "Granitlimit", "nachricht": "x" * 1500,
               "loesung": "y" * 800, "nutzer": "Max",
               "datum": "2025-01-01T10:00:00"} for i in range(10000)]
    monkeypatch.setattr(db, "get_archive_tickets", lambda: archiv)
    r = client.get("/api/wissen", query_string={"q": "Granitlimit"})
    assert len(r.get_json()) == 50
    assert r.headers["X-Total-Count"] == "10000"
    assert len(r.data) < 200_000


def test_archiv_wird_nicht_unter_dem_datenlock_gelesen(client, monkeypatch):
    real, held = db.get_archive_tickets, []

    def spy():
        free = core._data_lock.acquire(blocking=False)
        if free:
            core._data_lock.release()
        held.append(not free)
        return real()

    monkeypatch.setattr(db, "get_archive_tickets", spy)
    assert client.get("/api/wissen").status_code == 200
    assert held == [False]


# --- Vorschlaege: aehnliche geloeste Tickets zu einem Ticket ---

def test_vorschlaege_zeigen_ein_aehnliches_geloestes_ticket(client):
    geloest = _solved(client, "Beryllplotter druckt Streifen", "Duesen gereinigt")
    offen = _open(client, "Der Beryllplotter druckt nicht mehr")
    assert _suggested(client, offen["id"])[0] == geloest["id"]


def test_ticket_ohne_verwandte_bekommt_keinen_vorschlag(client):
    offen = _open(client, "Xylofonkalibrierung zzgl. Wolframjustage")
    assert _suggested(client, offen["id"]) == []


def test_hoechstens_drei_vorschlaege(client):
    for i in range(4):
        _solved(client, f"Kobaltlaptop Fall {i}", "Akku getauscht")
    offen = _open(client, "Kobaltlaptop startet nicht")
    assert len(_suggested(client, offen["id"])) == 3


def test_ein_eintrag_schlaegt_sich_nicht_selbst_vor(client):
    t = _solved(client, "Lapislazulirouter ohne Netz", "Port getauscht")
    assert t["id"] not in _suggested(client, t["id"])


def test_aufgabe_bekommt_keine_vorschlaege(client):
    _solved(client, "Amethystdrucker druckt schief", "Treiber neu installiert")
    body = {"user": "Max", "message": "Amethystdrucker druckt schief"}
    fehler = client.post("/api/tickets", json={**body, "typ": "Fehler"}).get_json()
    aufgabe = client.post("/api/tickets", json={**body, "typ": "Aufgabe"}).get_json()
    assert _suggested(client, fehler["id"]) != []
    assert _suggested(client, aufgabe["id"]) == []


def test_vorschlaege_unbekanntes_ticket_404(client):
    assert client.get("/api/tickets/gibt-es-nicht/vorschlaege").status_code == 404


def test_vorschlaege_nur_fuer_das_team(client, prod_mode):
    t = _open(client, "Zugriffstest Vorschlaege")
    prod_mode(team=["team@aucom.com"])
    path = f"/api/tickets/{t['id']}/vorschlaege"
    assert client.get(path).status_code == 401
    assert client.get(path, headers={PRINCIPAL: "melder@aucom.com"}).status_code == 403
    assert client.get(path, headers={PRINCIPAL: "team@aucom.com"}).status_code == 200
