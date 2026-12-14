"""Tests fuer den automatischen Betreff (W10). Der Betreff ist der Titel des
Wissenseintrags: erste Zeile der Nachricht, auf 60 Zeichen gekuerzt, eine
reine Grusszeile wird uebersprungen."""
import pytest

import tickets

LANG = "Der Etikettendrucker im Lager druckt seit heute Morgen nur noch leere Etiketten"


@pytest.mark.parametrize("message, subject", [
    # die fuenf Beispiele aus dem Audit
    ("Hallo! Mein Outlook startet nicht mehr.",
     "Hallo! Mein Outlook startet nicht mehr."),
    ("Guten Morgen. Der Drucker im 2. OG druckt nicht",
     "Guten Morgen. Der Drucker im 2. OG druckt nicht"),
    ("z.B. beim Start von Epicor kommt eine Fehlermeldung",
     "z.B. beim Start von Epicor kommt eine Fehlermeldung"),
    ("192.168.1.20 ist nicht erreichbar", "192.168.1.20 ist nicht erreichbar"),
    ("Hi Moritz, mein PC (Nr. 12) stürzt ständig ab",
     "Hi Moritz, mein PC (Nr. 12) stürzt ständig ab"),
    # nur die erste Zeile, Leerraum zusammengefasst
    ("Erste Zeile\nZweite Zeile", "Erste Zeile"),
    ("\n\n  viele    Leerzeichen   hier  \nmehr", "viele Leerzeichen hier"),
    # reine Grusszeile zaehlt nicht als Betreff
    ("Hallo zusammen,\n\nder Beamer im Besprechungsraum bleibt dunkel.\nDanke",
     "der Beamer im Besprechungsraum bleibt dunkel."),
    ("Guten Morgen\nVPN verbindet nicht", "VPN verbindet nicht"),
    ("Liebes IT-Team,\nbitte Adobe installieren", "bitte Adobe installieren"),
    ("Hallo", "Hallo"),
    # Kuerzung
    (LANG, LANG[:60].rstrip() + "…"),
    ("", ""),
])
def test_betreff_ist_die_erste_zeile(message, subject):
    assert tickets.first_sentence(message) == subject


def test_leerer_betreff_wird_abgelehnt(client):
    t = client.post("/api/tickets", json={"user": "Max", "fehler": "Bleibt",
                                          "message": "Nachricht"}).get_json()
    for leer in ("", "   "):
        r = client.patch(f"/api/tickets/{t['id']}", json={"fehler": leer})
        assert r.status_code == 400
    board = {x["id"]: x for day in client.get("/api/tickets").get_json().values()
             for x in day}
    assert board[t["id"]]["fehler"] == "Bleibt"


def test_bildmarke_zaehlt_nicht_als_text(client):
    # A screenshot placed before the text: the subject is the first line of
    # text, the mark stays in the message for the pages.
    t = client.post("/api/mitarbeiter/tickets", json={
        "message": "[Bild 1]\nOutlook startet nicht [Bild 2]"}).get_json()
    board = {x["id"]: x for day in client.get("/api/tickets").get_json().values()
             for x in day}
    stored = board[t["id"]]
    assert stored["fehler"] == "Outlook startet nicht"
    assert stored["nachricht"] == "[Bild 1]\nOutlook startet nicht [Bild 2]"
    assert "bild" not in [k.casefold() for k in stored["keywords"]]
