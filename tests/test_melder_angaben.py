"""Gerätename und Einschränkung, die der Melder im Formular angibt: beides
optional, die Einschränkung ist nur eine Angabe - eingestuft wird im Team
(prioritaet bleibt die automatische Einstufung)."""
import tickets


def _board(client):
    return {x["id"]: x for day in client.get("/api/tickets").get_json().values()
            for x in day}


def test_angaben_landen_am_ticket(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Drucker reagiert nicht",
        "geraet": "NB-AC-0815",
        "einschraenkung": "Die Arbeit steht still",
    })
    assert r.status_code == 201
    t = _board(client)[r.get_json()["id"]]
    assert t["geraet"] == "NB-AC-0815"
    assert t["einschraenkung"] == "Die Arbeit steht still"


def test_ohne_angaben_leer(client):
    r = client.post("/api/mitarbeiter/tickets", json={"message": "Nur Text"})
    assert r.status_code == 201
    t = _board(client)[r.get_json()["id"]]
    assert t["geraet"] == ""
    assert t["einschraenkung"] == ""


def test_einschraenkung_setzt_die_startprioritaet(client):
    for antwort, prio in tickets.IMPAIRMENT_PRIORITY.items():
        if prio is None:
            continue  # "Nein": der Text entscheidet, siehe unten
        r = client.post("/api/mitarbeiter/tickets", json={
            "message": "Es hakt", "einschraenkung": antwort})
        assert _board(client)[r.get_json()["id"]]["prioritaet"] == prio


def test_notfall_im_text_schlaegt_die_auswahl(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Notfall, die Produktion steht", "einschraenkung": "Nein"})
    assert _board(client)[r.get_json()["id"]]["prioritaet"] == "Dringend"


def test_bei_nein_entscheidet_der_text(client):
    """B07 (Entscheidung Moritz): „Nein“ ist vorausgewählt und sagt wenig,
    die Startpriorität kommt dann aus der Textklassifizierung."""
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Das ist dringend und eilig", "einschraenkung": "Nein"})
    assert _board(client)[r.get_json()["id"]]["prioritaet"] == "Hoch"
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Bitte neue Maus, nicht eilig", "einschraenkung": "Nein"})
    assert _board(client)[r.get_json()["id"]]["prioritaet"] == "Niedrig"
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Kurze Frage zum Drucker", "einschraenkung": "Nein"})
    assert _board(client)[r.get_json()["id"]]["prioritaet"] == tickets.DEFAULT_PRIORITY


def test_ohne_einschraenkung_stuft_der_text_ein(client):
    r = client.post("/api/mitarbeiter/tickets", json={"message": "Notfall, es brennt"})
    assert _board(client)[r.get_json()["id"]]["prioritaet"] == "Dringend"


def test_art_aus_dem_formular_setzt_den_typ(client):
    # "Anfrage" im Formular ist intern der Typ "Aufgabe".
    for typ in ("Fehler", "Aufgabe"):
        r = client.post("/api/mitarbeiter/tickets", json={
            "message": "Bitte neuen Monitor bestellen?" if typ == "Fehler"
                       else "Outlook stürzt ab", "typ": typ})
        assert r.status_code == 201
        assert _board(client)[r.get_json()["id"]]["typ"] == typ


def test_unbekannte_art_abgelehnt(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Test", "typ": "Anfrage"})
    assert r.status_code == 400


def test_unbekannte_einschraenkung_abgelehnt(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Test", "einschraenkung": "Dringend"})
    assert r.status_code == 400
