"""Tests fuer die automatische Prioritaets-Einschaetzung (v0.11.0).

Regelbasiert: Fehler mit Schwere-Stichwort -> "Hoch", sonst "Mittel";
Aufgaben immer "Mittel". Nur bei Erstellung; manuelle Uebersteuerung bleibt.
"""
import dev
import tickets


# --- classify_priority (Einheit) ---

def test_fehler_mit_schwerewort_wird_hoch():
    assert tickets.classify_priority("Totaler Ausfall im Rechenzentrum", "Fehler") == "Hoch"


def test_fehler_ohne_schwerewort_bleibt_mittel():
    assert tickets.classify_priority("Bildschirm flackert manchmal", "Fehler") == "Mittel"


def test_aufgabe_bleibt_mittel_trotz_schwerewort():
    assert tickets.classify_priority("Bitte dringend neuen Zugang einrichten", "Aufgabe") == "Mittel"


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


def test_neue_aufgabe_bleibt_mittel(client):
    r = client.post("/api/tickets",
                    json={"user": "Max", "message": "Bitte dringend Zugang einrichten",
                          "typ": "Aufgabe"})
    assert r.status_code == 201
    assert r.get_json()["prioritaet"] == "Mittel"
