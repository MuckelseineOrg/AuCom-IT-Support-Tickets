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
    # Die Einstufung bleibt die des Systems, nicht die des Melders.
    assert t["prioritaet"] == tickets.classify_priority(
        f"{t['fehler']}\n{t['nachricht']}", t["typ"])


def test_ohne_angaben_leer(client):
    r = client.post("/api/mitarbeiter/tickets", json={"message": "Nur Text"})
    assert r.status_code == 201
    t = _board(client)[r.get_json()["id"]]
    assert t["geraet"] == ""
    assert t["einschraenkung"] == ""


def test_unbekannte_einschraenkung_abgelehnt(client):
    r = client.post("/api/mitarbeiter/tickets", json={
        "message": "Test", "einschraenkung": "Dringend"})
    assert r.status_code == 400
