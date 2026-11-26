"""Tests fuer erledigte Aufgaben: Tickets der Art 'Aufgabe' brauchen fuer
'Erledigt' keinen Loesungstext und stehen in einer eigenen Ansicht
(/aufgaben), getrennt von der Wissensdatenbank (geloeste Fehler)."""


def _create(client, typ, **kw):
    body = {"user": "Max", "message": "Testnachricht", "typ": typ}
    body.update(kw)
    r = client.post("/api/tickets", json=body)
    assert r.status_code == 201
    return r.get_json()


def _ids(client, url):
    return {t["id"] for t in client.get(url).get_json()}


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

    aufgaben, wissen = _ids(client, "/api/aufgaben"), _ids(client, "/api/wissen")
    assert {ohne["id"], mit["id"]} <= aufgaben and fehler["id"] not in aufgaben
    assert fehler["id"] in wissen and not {ohne["id"], mit["id"]} & wissen


def test_aufgaben_suche_findet_ueber_betreff(client):
    a = _create(client, "Aufgabe", fehler="Beamer Zebrastreifen einrichten")
    b = _create(client, "Aufgabe", fehler="Konto anlegen")
    for t in (a, b):
        client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    assert _ids(client, "/api/aufgaben?q=zebrastreifen") == {a["id"]}


def test_offene_aufgabe_steht_nicht_unter_aufgaben(client):
    t = _create(client, "Aufgabe")
    assert t["id"] not in _ids(client, "/api/aufgaben")


def test_erledigte_aufgabe_ohne_loesung_wird_nicht_zum_fehler(client):
    t = _create(client, "Aufgabe")
    client.patch(f"/api/tickets/{t['id']}", json={"status": "Erledigt"})
    r = client.patch(f"/api/tickets/{t['id']}", json={"typ": "Fehler"})
    assert r.status_code == 400


def test_aufgaben_seite_hat_eigenen_titel_und_endpunkt(client):
    html = client.get("/aufgaben").get_data(as_text=True)
    assert "<h1>Erledigte Aufgaben</h1>" in html
    assert '"/api/aufgaben"' in html and '"/api/wissen"' not in html
    wissen = client.get("/wissen").get_data(as_text=True)
    assert "<h1>Wissensdatenbank</h1>" in wissen
    assert '"/api/wissen"' in wissen and '"/api/aufgaben"' not in wissen
