"""Tests fuer die automatische Prioritaets-Einschaetzung.

Regelbasiert, vier Stufen: ausdrueckliche Aussagen des Melders gelten fuer
Fehler und Aufgaben ("nicht eilig" -> "Niedrig", "dringend" -> "Hoch",
"Notfall" -> "Dringend"), Stoerungswoerter stufen nur Fehler auf "Hoch".
Nur bei Erstellung; manuelle Uebersteuerung bleibt.
"""
import pytest

import tickets


# --- classify_priority (Einheit) ---

def test_fehler_mit_schwerewort_wird_hoch():
    assert tickets.classify_priority("Ausfall im Rechenzentrum", "Fehler") == "Hoch"


def test_fehler_ohne_schwerewort_bleibt_mittel():
    assert tickets.classify_priority("Bildschirm flackert manchmal", "Fehler") == "Mittel"


def test_aufgabe_bleibt_mittel_trotz_stoerungswort():
    assert tickets.classify_priority("Zugang geht nicht, bitte neu einrichten", "Aufgabe") == "Mittel"


def test_aufgabe_mit_ausdruecklicher_dringlichkeit_wird_hoch():
    assert tickets.classify_priority("Bitte dringend neuen Zugang einrichten", "Aufgabe") == "Hoch"


# Die Meldungen aus der Produktion, die auf "Mittel" statt "Niedrig" landeten.
@pytest.mark.parametrize("typ", ["Fehler", "Aufgabe"])
@pytest.mark.parametrize("text", [
    "Auch hier: Keine Dringlichkeit, aber bei Zeit freue ich mich wenn ihr das löst. :)",
    "Das ist überhaupt nicht eilig",
    "ich hätte gerne das x weg in meiner statutsleiste. es wird angezeigt syncprobleme, "
    "aber hintergrund ist, dass ich keinen zugriff mehr auf diese dateien habe. "
    "und das ist auch korrekt.\n\nWirklich gar keine dringlichkeit.",
    "Nicht dringend", "ist nicht so dringend", "Nichts Dringendes", "kein Notfall",
    "Das eilt nicht", "Bitte bei Gelegenheit ansehen", "wenn ihr mal Zeit habt",
    "eher unwichtig", "hat keine große Eile", "ist nicht schlimm", "das kann warten",
    "niedrige Priorität", "ganz ohne Zeitdruck", "kein Stress", "nicht ganz so eilig",
    "muss nicht sofort sein", "nur eine Kleinigkeit",
])
def test_ausdruecklich_nicht_eilig_wird_niedrig(text, typ):
    assert tickets.classify_priority(text, typ) == "Niedrig"


def test_nicht_eilig_schlaegt_stoerungswort():
    assert tickets.classify_priority("Drucker geht nicht mehr, ist aber nicht eilig", "Fehler") == "Niedrig"


@pytest.mark.parametrize("text", [
    "Es eilt, der Kunde wartet", "Das ist zeitkritisch", "bitte schnellstmöglich",
    "brauche das heute noch", "hohe Priorität", "Ich kann nicht arbeiten",
])
def test_ausdruecklich_eilig_wird_hoch(text):
    assert tickets.classify_priority(text, "Aufgabe") == "Hoch"


@pytest.mark.parametrize("text", [
    "Notfall: Produktion steht", "Niemand kann sich anmelden", "Totalausfall im Lager",
    "Bitte sofort Hilfe", "sehr dringend", "Nichts geht mehr",
])
def test_notfall_wird_dringend(text):
    assert tickets.classify_priority(text, "Aufgabe") == "Dringend"


@pytest.mark.parametrize("text", [
    "Notfalls rufe ich an",                              # "notfalls" ist kein Notfall
    "Sehr dringend. Die zweite Sache ist nicht eilig.",  # Widerspruch: Team entscheidet
    "Bei Zeiterfassung fehlt mir ein Menü",              # "bei Zeit" steckt nur im Wort
    "Guten Morgen, die Maus ist etwas hakelig",
])
def test_ohne_klare_aussage_bleibt_mittel(text):
    assert tickets.classify_priority(text, "Aufgabe") == "Mittel"


# --- Anlage (Integration, Dev-Modus = volle Rechte) ---

def test_neues_fehlerticket_mit_schwerewort_ist_hoch(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "message": "Server komplett Ausfall",
                          "typ": "Fehler"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Hoch"


def test_neues_fehlerticket_ohne_schwerewort_ist_mittel(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "message": "Maus ist etwas hakelig",
                          "typ": "Fehler"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Mittel"


def test_neue_aufgabe_ohne_aussage_bleibt_mittel(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "message": "Bitte Zugang einrichten",
                          "typ": "Aufgabe"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Mittel"


def test_neues_ticket_nicht_eilig_ist_niedrig(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "message": "Maus ist etwas hakelig, überhaupt nicht eilig"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Niedrig"


def test_dringlichkeit_im_betreff_zaehlt(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "fehler": "DRINGEND Zugang",
                          "message": "Bitte einrichten", "typ": "Aufgabe"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Hoch"


# Ein "nicht", das zur Stoerung gehoert, verneint die Dringlichkeit nicht.
def test_nicht_aus_der_stoerung_ist_keine_verneinung():
    assert tickets.classify_priority("Outlook geht nicht dringend Hilfe", "Fehler") == "Hoch"
    assert tickets.classify_priority("Drucker druckt nicht\nDringend bitte", "Fehler") == "Hoch"
