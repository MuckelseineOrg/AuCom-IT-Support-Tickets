"""Vertragstests fuer die Wissensdatenbank.

Halten das Verhalten fest, das ein Umbau nicht brechen darf: Zugriffsschutz,
Auswahlregel (Erledigt + Loesung), Suche, Sortierung, Live-vor-Archiv und der
Weg ueber den 90-Tage-Sweep. Ergaenzt tests/test_wissen.py.
"""
from datetime import datetime, timedelta

import pytest

import db
import dev
import jobs
import core

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
TEAM = "team@aucom.com"
MELDER = "melder@aucom.com"


def _solved(client, message, loesung, **extra):
    """Erledigtes Ticket mit Loesung (Dev-Modus)."""
    r = client.post("/api/tickets", json={"user": "Max", "message": message, **extra})
    assert r.status_code == 201
    t = r.get_json()
    r = client.patch(f"/api/tickets/{t['id']}",
                     json={"status": "Erledigt", "loesung": loesung})
    assert r.status_code == 200
    return r.get_json()


def _set(ticket_id, **fields):
    with core._data_lock:
        tickets = db.get_tickets()
        next(x for x in tickets if x["id"] == ticket_id).update(fields)
        db.save_tickets(tickets)


def _hits(client, q=""):
    return client.get("/api/wissen", query_string={"q": q}).get_json()


# --- Zugriffsschutz (Prod-Modus) ---

@pytest.mark.parametrize("path", ["/api/wissen", "/api/bilder/x",
                                  "/api/archiv/bilder/x"])
def test_wissen_und_bilder_nur_fuer_das_team(client, prod_mode, path):
    prod_mode(team=[TEAM])
    assert client.get(path).status_code == 401
    assert client.get(path, headers={PRINCIPAL: MELDER}).status_code == 403
    # Team kommt durch (unbekannte Bild-ID -> 404, aber nicht 401/403)
    assert client.get(path, headers={PRINCIPAL: TEAM}).status_code in (200, 404)


# --- Auswahlregel: Erledigt + Loesung ---

def test_nicht_loesbar_mit_loesung_ist_kein_eintrag(client):
    t = client.post("/api/tickets",
                    json={"user": "Max", "message": "Vertrag Altgeraet"}).get_json()
    client.patch(f"/api/tickets/{t['id']}",
                 json={"loesung": "Hersteller liefert nicht mehr",
                       "status": "Nicht lösbar"})
    assert all(h["id"] != t["id"] for h in _hits(client))


def test_erledigt_ohne_loesung_ist_kein_eintrag(client):
    """Altbestand: vor v1.0.0 erledigte Tickets haben keine Loesung."""
    t = _solved(client, "Vertrag Altbestand", "wird gleich entfernt")
    _set(t["id"], loesung="")
    assert all(h["id"] != t["id"] for h in _hits(client))


# --- Suche ---

@pytest.mark.parametrize("q", ["vertragsbetreff", "VERTRAGSNACHRICHT",
                               "vertragsloesung"])
def test_suche_trifft_betreff_nachricht_und_loesung(client, q):
    t = _solved(client, "Vertragsnachricht im Text", "Vertragsloesung gefunden",
                fehler="Vertragsbetreff")
    assert any(h["id"] == t["id"] for h in _hits(client, q))


@pytest.mark.parametrize("q", ["läuft", "laeuft", "LÄUFT"])
def test_suche_faltet_umlaute_und_grossschreibung(client, q):
    t = _solved(client, "Vertrag Umlaut", "Dienst läuft wieder")
    assert any(h["id"] == t["id"] for h in _hits(client, q))


def test_leere_suche_liefert_alle_eintraege(client):
    t = _solved(client, "Vertrag leere Suche", "Kabel getauscht")
    assert any(h["id"] == t["id"] for h in _hits(client))


# --- Sortierung und Live-vor-Archiv ---

def test_neueste_loesung_zuerst(client):
    alt = _solved(client, "Vertrag Sortierung alt", "sortiertest alt")
    neu = _solved(client, "Vertrag Sortierung neu", "sortiertest neu")
    _set(alt["id"], geloest_am="2026-01-01T08:00:00")
    _set(neu["id"], geloest_am="2026-02-01T08:00:00")
    ids = [h["id"] for h in _hits(client, "sortiertest")]
    assert ids.index(neu["id"]) < ids.index(alt["id"])


def test_live_ticket_gewinnt_gegen_archivkopie(client):
    t = _solved(client, "Vertrag Dedup", "deduptest live")
    db.copy_to_archive([t])
    hits = [h for h in _hits(client, "deduptest") if h["id"] == t["id"]]
    assert len(hits) == 1
    assert hits[0]["archiviert"] is False


# --- Weg ueber den Sweep ins Langzeitarchiv ---

def test_eintrag_ueberlebt_den_sweep_samt_bild(client):
    t = _solved(client, "Vertrag Sweep", "sweeptest loesung")
    db.insert_attachment({"id": "vertrag-att", "ticket_id": t["id"],
                          "kommentar_id": None, "filename": "s.png",
                          "mime": "image/png", "size": 3,
                          "zeit": datetime.now().isoformat(), "data": b"abc"})
    alt = (datetime.now() - timedelta(days=jobs.SWEEP_AFTER_DAYS + 1)).isoformat()
    _set(t["id"], geloest_am=alt, bilder=["vertrag-att"])

    jobs.run_sweep()

    hit = next(h for h in _hits(client, "sweeptest") if h["id"] == t["id"])
    assert hit["archiviert"] is True
    assert hit["loesung"] == "sweeptest loesung"
    assert hit["bilder"] == ["vertrag-att"]
    assert client.get("/api/archiv/bilder/vertrag-att").status_code == 200
    assert client.get("/api/bilder/vertrag-att").status_code == 404


# --- Regel "Erledigt hat eine Loesung" gilt am Endzustand (W1, W2) ---

def test_loesung_eines_erledigten_tickets_laesst_sich_nicht_leeren(client):
    t = _solved(client, "Regel leeren", "leerentest treiber neu installiert")
    r = client.patch(f"/api/tickets/{t['id']}", json={"loesung": "   "})
    assert r.status_code == 400
    assert any(h["id"] == t["id"] for h in _hits(client, "leerentest"))


def test_alter_dialogstand_ueberschreibt_die_loesung_nicht(client):
    """Ein Dialog, der vor dem Loesen geoeffnet wurde, sendet loesung=''."""
    t = _solved(client, "Regel alter Dialog", "dialogtest zertifikat erneuert")
    stale = {"fehler": t["fehler"], "deadline": "", "mitbearbeiter": [],
             "loesung": "", "ruecksprache": {"done": False, "notiz": ""},
             "schritte": [], "kommentare": []}
    assert client.patch(f"/api/tickets/{t['id']}", json=stale).status_code == 400
    hit = next(h for h in _hits(client, "dialogtest") if h["id"] == t["id"])
    assert hit["loesung"] == "dialogtest zertifikat erneuert"


def test_loesung_leeren_geht_zusammen_mit_wiedereroeffnen(client):
    t = _solved(client, "Regel wieder oeffnen", "wird verworfen")
    r = client.patch(f"/api/tickets/{t['id']}", json={"loesung": "", "status": "Offen"})
    assert r.status_code == 200
    assert r.get_json()["loesung"] == ""


def test_altbestand_ohne_loesung_bleibt_bearbeitbar(client):
    """Vor v1.0.0 erledigte Tickets ohne Loesung: andere Felder aenderbar."""
    t = _solved(client, "Regel Altbestand", "wird gleich entfernt")
    _set(t["id"], loesung="")
    r = client.patch(f"/api/tickets/{t['id']}", json={"prioritaet": "Hoch"})
    assert r.status_code == 200
