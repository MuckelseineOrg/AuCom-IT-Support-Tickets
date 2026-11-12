"""Tests fuer die Detail-Felder des Ticket-Dialogs: Schritte, Ruecksprache
und die Strukturpruefung des PATCH-Bodys (validate_detail_fields).

Diese Logik war bisher am wenigsten abgedeckt und wird beim Umbau als
erstes angefasst.
"""
import pytest

import dev
import tickets


@pytest.fixture()
def ticket(client):
    r = client.post("/api/tickets", json={"user": "Max", "message": "Detailtest"})
    assert r.status_code == 201
    return r.get_json()


def _patch(client, ticket, **body):
    return client.patch(f"/api/tickets/{ticket['id']}", json=body)


# --- Schritte ---

def test_schritt_zeitstempel_gesetzt_gehalten_und_geloescht(client, ticket):
    step = {"id": "s1", "text": "Router pruefen", "done": True}
    first = _patch(client, ticket, schritte=[step]).get_json()["schritte"][0]
    assert first["erledigt_zeit"]

    again = _patch(client, ticket, schritte=[step]).get_json()["schritte"][0]
    assert again["erledigt_zeit"] == first["erledigt_zeit"]  # bleibt stehen

    offen = _patch(client, ticket,
                   schritte=[{**step, "done": False}]).get_json()["schritte"][0]
    assert offen["erledigt_zeit"] is None


def test_schritte_ohne_text_fallen_weg_und_text_wird_getrimmt(client, ticket):
    steps = _patch(client, ticket, schritte=[
        {"id": "a", "text": "   ", "done": False},
        {"id": "b", "text": "  Kabel tauschen  ", "done": False},
    ]).get_json()["schritte"]
    assert [s["text"] for s in steps] == ["Kabel tauschen"]


def test_unsichere_schritt_id_wird_ersetzt(client, ticket):
    steps = _patch(client, ticket, schritte=[
        {"id": "x');alert(1)//", "text": "Test", "done": False},
    ]).get_json()["schritte"]
    assert tickets._SAFE_ID_RE.match(steps[0]["id"])
    assert steps[0]["id"] != "x');alert(1)//"


@pytest.mark.parametrize("schritte", [
    "kein-array",
    [{"id": "s", "text": "x", "done": False}] * (tickets.MAX_STEPS + 1),
    ["kein-objekt"],
    [{"id": "s", "text": 5}],
    [{"id": "s", "text": "x" * (tickets.MAX_STEP_LEN + 1)}],
])
def test_ungueltige_schritte_werden_abgelehnt(client, ticket, schritte):
    assert _patch(client, ticket, schritte=schritte).status_code == 400


# --- Ruecksprache ---

def test_ruecksprache_zeit_und_autor_gesetzt_gehalten_und_geloescht(client, ticket):
    rs = _patch(client, ticket,
                ruecksprache={"done": True, "notiz": "angerufen"}).get_json()["ruecksprache"]
    assert rs["done"] is True and rs["zeit"] and rs["autor"] == "lokal"
    assert rs["notiz"] == "angerufen"

    later = _patch(client, ticket,
                   ruecksprache={"done": True, "notiz": "zweiter Anruf"}).get_json()["ruecksprache"]
    assert later["zeit"] == rs["zeit"]  # Zeitstempel bleibt, Notiz aendert sich
    assert later["notiz"] == "zweiter Anruf"

    off = _patch(client, ticket,
                 ruecksprache={"done": False, "notiz": ""}).get_json()["ruecksprache"]
    assert off == {"done": False, "notiz": "", "zeit": None, "autor": None}


@pytest.mark.parametrize("rs", [
    "kein-objekt",
    {"done": True, "notiz": 5},
    {"done": True, "notiz": "x" * (tickets.MAX_NOTE_LEN + 1)},
])
def test_ungueltige_ruecksprache_wird_abgelehnt(client, ticket, rs):
    assert _patch(client, ticket, ruecksprache=rs).status_code == 400


# --- Kommentare und Loesung: Strukturpruefung ---

@pytest.mark.parametrize("kommentare", [
    "kein-array",
    [{"id": "c", "text": "x"}] * (tickets.MAX_COMMENTS + 1),
    ["kein-objekt"],
    [{"id": "c", "text": 5}],
    [{"id": "c", "text": "x" * (tickets.MAX_COMMENT_LEN + 1)}],
    [{"id": "c", "text": "x", "bilder": "kein-array"}],
    [{"id": "c", "text": "x", "bilder": ["a"] * (tickets.MAX_IMAGES_PER_COMMENT + 1)}],
    [{"id": "c", "text": "x", "bilder": [5]}],
])
def test_ungueltige_kommentare_werden_abgelehnt(client, ticket, kommentare):
    assert _patch(client, ticket, kommentare=kommentare).status_code == 400


def test_loesung_muss_text_sein(client, ticket):
    assert _patch(client, ticket, loesung=5).status_code == 400


# --- Kopf-Felder: Ablehnungen in update_ticket ---

@pytest.mark.parametrize("body", [
    {"typ": "Unsinn"},
    {"prioritaet": "Sofort"},
    {"bearbeiter": "Niemand Bekanntes"},
    {"fehler": 5},
    {"nachricht": 5},
    {"deadline": 5},
])
def test_ungueltige_kopf_felder_werden_abgelehnt(client, ticket, body):
    assert _patch(client, ticket, **body).status_code == 400


def test_patch_ohne_json_objekt_wird_abgelehnt(client, ticket):
    r = client.patch(f"/api/tickets/{ticket['id']}", json=["kein", "objekt"])
    assert r.status_code == 400


def test_patch_auf_unbekanntes_ticket_ergibt_404(client):
    r = client.patch("/api/tickets/gibt-es-nicht", json={"prioritaet": "Hoch"})
    assert r.status_code == 404
