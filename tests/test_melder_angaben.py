"""Gerätename und Dringlichkeit, die der Melder im Formular angibt: beides
optional, die Dringlichkeit ist nur eine Angabe - eingestuft wird im Team
(prioritaet bleibt die automatische Einstufung)."""
import tickets


def _board(client):
    return {x["id"]: x for day in client.get("/api/tickets").get_json().values()
            for x in day}


def test_angaben_landen_am_ticket(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Drucker reagiert nicht",
        "geraet": "NB-AC-0815",
        "dringlichkeit_melder": "Dringend",
    })
    assert r.status_code == 201
    t = _board(client)[r.get_json()["id"]]
    assert t["geraet"] == "NB-AC-0815"
    assert t["dringlichkeit_melder"] == "Dringend"
    # Die Einstufung bleibt die des Systems, nicht die des Melders.
    assert t["prioritaet"] == tickets.classify_priority(
        f"{t['fehler']}\n{t['nachricht']}", t["typ"])


def test_ohne_angaben_leer(client):
    r = client.post("/api/mitarbeiter/tickets", json={"message": "Nur Text"})
    assert r.status_code == 201
    t = _board(client)[r.get_json()["id"]]
    assert t["geraet"] == ""
    assert t["dringlichkeit_melder"] == ""


def test_unbekannte_dringlichkeit_abgelehnt(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Test", "dringlichkeit_melder": "Sofort"})
    assert r.status_code == 400
