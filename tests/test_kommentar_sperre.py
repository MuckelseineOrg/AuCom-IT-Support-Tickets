"""Tests fuer das intern/extern-Feld und die append-only Kommentar-Sperre."""
import dev
import tickets as tickets_mod
import core
import db


def _ticket_with_comment(text="alt", extern=False):
    with core.app.test_request_context():
        t = tickets_mod.add_ticket("Max", "Nachricht")
    with core._data_lock:
        tickets = db.get_tickets()
        me = next(x for x in tickets if x["id"] == t["id"])
        me["kommentare"] = [{"id": "c1", "text": text, "bilder": [],
                             "zeit": "2026-01-01T10:00:00", "autor": "Team",
                             "extern": extern}]
        db.save_tickets(tickets)
    return t


def test_normalize_setzt_extern_false_auf_bestand():
    t = {"kommentare": [{"id": "c1", "text": "x", "zeit": "z", "autor": "a"}]}
    tickets_mod.normalize_ticket(t)
    assert t["kommentare"][0]["extern"] is False


def test_bestehender_kommentar_text_unveraenderlich(client):
    t = _ticket_with_comment(text="original")
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "c1", "text": "MANIPULIERT", "bilder": []}]})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    assert ticket["kommentare"][0]["text"] == "original"


def test_bestehender_kommentar_nicht_loeschbar(client):
    t = _ticket_with_comment()
    # Kommentar im PATCH weglassen -> darf nicht verschwinden
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": []})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    assert any(c["id"] == "c1" for c in ticket["kommentare"])


def test_neuer_kommentar_wird_angehaengt_mit_extern(client):
    t = _ticket_with_comment()
    client.patch(f"/api/tickets/{t['id']}", json={"kommentare": [
        {"id": "c1", "text": "alt", "bilder": []},
        {"id": "c2", "text": "neu extern", "bilder": [], "extern": True}]})
    got = client.get("/api/tickets?bucket=alle").get_json()
    ticket = next(x for lst in got.values() for x in lst if x["id"] == t["id"])
    neu = next(c for c in ticket["kommentare"] if c["id"] == "c2")
    assert neu["text"] == "neu extern"
    assert neu["extern"] is True
