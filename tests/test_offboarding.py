"""Tests fuer das Offboarding-Modul: Persistenz, Kern (Fall + Auto-Status),
Vorlagen-Editor und Retention/Archiv."""
from datetime import datetime, timedelta

import pytest

import db
import dev
import boarding
import jobs
import core


# --- Phase 1: Persistenz ---

def test_offboarding_roundtrip_and_counter():
    n1 = db.next_offboarding_nr()
    n2 = db.next_offboarding_nr()
    assert n2 == n1 + 1
    db.save_offboardings([{"id": "off-1", "nr": n1, "name": "Max", "status": "Offen"}])
    got = db.get_offboardings()
    assert any(o["id"] == "off-1" and o["name"] == "Max" for o in got)


def test_copy_records_to_archive_idempotent():
    rec = {"id": "off-arch-1", "nr": 1, "name": "Erika", "status": "Erledigt"}
    assert db.copy_offboardings_to_archive([rec]) == 1
    assert db.copy_offboardings_to_archive([rec]) == 1  # kein Duplikat
    archived = db.get_archive_offboardings()
    assert sum(1 for x in archived if x["id"] == "off-arch-1") == 1


# --- Phase 2: Kern (Fall + Auto-Status) ---

def _new_case(client, name="Max Muster", austritt="2026-08-01"):
    return client.post("/api/offboarding",
                       json={"name": name, "austrittsdatum": austritt, "notiz": ""})


def test_create_case_seeds_tasks_from_template(client):
    r = _new_case(client)
    assert r.status_code == 201, r.get_data(as_text=True)
    body = r.get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert entry["name"] == "Max Muster"
    assert entry["status"] == "Offen"
    assert entry["geloest_am"] is None
    assert len(entry["tasks"]) == len(boarding.get_offboarding_vorlage())
    assert entry["tasks"][0]["erledigt"] is False
    assert "ansprechpartner" not in entry["tasks"][0]
    assert "deadline" not in entry["tasks"][0]


def test_create_requires_name(client):
    assert client.post("/api/offboarding", json={"name": "  "}).status_code == 400


def test_create_rejects_bad_date(client):
    assert _new_case(client, austritt="2026-99-99").status_code == 400


def test_status_auto_from_progress(client):
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    tasks = entry["tasks"]
    # eine Task erledigt -> In Bearbeitung
    tasks[0]["erledigt"] = True
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None
    # alle Tasks erledigt -> Erledigt + geloest_am
    for t in tasks:
        t["erledigt"] = True
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "Erledigt"
    assert r.get_json()["geloest_am"]
    # Haken zurueck -> reopen, geloest_am geloescht
    tasks[0]["erledigt"] = False
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None


def test_patch_keeps_titel_fixed_edits_details(client):
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    tasks = entry["tasks"]
    orig_titel = tasks[0]["titel"]
    tasks[0]["titel"] = "GEHACKT"
    tasks[0]["notiz"] = "Notiz gesetzt"
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": tasks})
    t0 = r.get_json()["tasks"][0]
    assert t0["titel"] == orig_titel          # Titel bleibt aus Snapshot
    assert t0["notiz"] == "Notiz gesetzt"     # Detail uebernommen


def test_austrittsdatum_laesst_sich_nachtraeglich_aendern(client):
    body = _new_case(client, name="Datum Korrektur", austritt="2026-08-01").get_json()
    r = client.patch(f"/api/offboarding/{body['id']}", json={"austrittsdatum": "2026-09-15"})
    assert r.status_code == 200
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert entry["austrittsdatum"] == "2026-09-15"
    assert entry["name"] == "Datum Korrektur"


def test_ungueltiges_austrittsdatum_aendert_nichts(client):
    body = _new_case(client, austritt="2026-08-01").get_json()
    r = client.patch(f"/api/offboarding/{body['id']}", json={"austrittsdatum": "15.09.2026"})
    assert r.status_code == 400
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert entry["austrittsdatum"] == "2026-08-01"


def _audit_details(case_id):
    return [e["details"] for e in dev.db.get_audit()
            if e.get("ticket_id") == case_id and e["aktion"] == "Offboarding geändert"]


def test_geaendertes_austrittsdatum_steht_im_protokoll(client):
    body = _new_case(client, name="Protokoll Datum", austritt="2026-08-01").get_json()
    client.patch(f"/api/offboarding/{body['id']}", json={"austrittsdatum": "2026-09-15"})
    assert any("Austritt 01.08.2026 → 15.09.2026" in d for d in _audit_details(body["id"]))


def test_protokoll_nennt_das_austrittsdatum_nur_bei_aenderung(client):
    body = _new_case(client, name="Protokoll Gleich", austritt="2026-08-01").get_json()
    client.patch(f"/api/offboarding/{body['id']}", json={"austrittsdatum": "2026-08-01"})
    details = _audit_details(body["id"])
    assert details and not any("Austritt" in d for d in details)


def test_patch_unknown_case_404(client):
    assert client.patch("/api/offboarding/nope", json={"tasks": []}).status_code == 404


def test_list_returns_cases(client):
    _new_case(client, name="Erika Beispiel")
    r = client.get("/api/offboarding")
    assert r.status_code == 200
    assert any(o["name"] == "Erika Beispiel" for o in r.get_json())


# --- Phase 3: Vorlagen-Editor ---

@pytest.fixture(autouse=True)
def _reset_offboarding_vorlage():
    dev.db.set_kv("offboarding_vorlage", None)
    yield
    dev.db.set_kv("offboarding_vorlage", None)


MINI_VORLAGE = [{"bucket": "Lizenzen", "titel": "Test-Task",
                 "arbeitsschritte": "• Schritt", "notiz": ""}]


def test_vorlage_get_returns_default(client):
    r = client.get("/api/offboarding/vorlage")
    assert r.status_code == 200
    assert any(t["titel"] == "Mail an Vorgesetzten" for t in r.get_json())


def test_vorlage_save_valid(client):
    r = client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE})
    assert r.status_code == 200
    assert boarding.get_offboarding_vorlage()[0]["titel"] == "Test-Task"


def test_saved_vorlage_drives_new_case(client):
    client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE})
    body = _new_case(client).get_json()
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    assert len(entry["tasks"]) == 1
    assert entry["tasks"][0]["titel"] == "Test-Task"


def test_vorlage_empty_rejected(client):
    assert client.put("/api/offboarding/vorlage", json={"tasks": []}).status_code == 400


def test_vorlage_task_without_titel_rejected(client):
    bad = [{"bucket": "", "titel": "  ", "arbeitsschritte": "", "notiz": ""}]
    assert client.put("/api/offboarding/vorlage", json={"tasks": bad}).status_code == 400


def test_vorlage_put_requires_admin(client, prod_mode):
    prod_mode(admins=["admin@aucom.com"], team=["team@aucom.com"])
    P = "X-MS-CLIENT-PRINCIPAL-NAME"
    # Team member (non-admin) is denied
    r = client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE},
                   headers={P: "team@aucom.com"})
    assert r.status_code == 403
    # Admin is allowed
    r = client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE},
                   headers={P: "admin@aucom.com"})
    assert r.status_code == 200


# --- Rolle Personalabteilung (HR_USERS): Faelle und Vorlage ---

P = "X-MS-CLIENT-PRINCIPAL-NAME"
HR = {P: "personal@aucom.com"}


@pytest.fixture()
def prod(prod_mode):
    prod_mode(admins=["admin@aucom.com"], team=["team@aucom.com"],
              heads=["leitung@aucom.com", "beides@aucom.com"],
              hr=["personal@aucom.com", "beides@aucom.com"])


def test_personalabteilung_verwaltet_faelle_und_vorlage(client, prod):
    r = client.post("/api/offboarding", json={"name": "Max Muster"}, headers=HR)
    assert r.status_code == 201, r.get_data(as_text=True)
    case = f"/api/offboarding/{r.get_json()['id']}"
    assert client.get("/api/offboarding", headers=HR).status_code == 200
    assert client.get("/api/offboarding/archiv", headers=HR).status_code == 200
    assert client.patch(case, json={"notiz": "x"}, headers=HR).status_code == 200
    assert client.get("/api/offboarding/vorlage", headers=HR).status_code == 200
    assert client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE},
                      headers=HR).status_code == 200


@pytest.mark.parametrize("path", ["/api/tickets", "/api/onboarding", "/api/audit",
                                  "/api/backup", "/api/onboarding/form"])
def test_personalabteilung_bleibt_auf_offboarding_beschraenkt(client, prod, path):
    assert client.get(path, headers=HR).status_code == 403


@pytest.mark.parametrize("upn", ["melder@aucom.com", "leitung@aucom.com"])
def test_offboarding_bleibt_fuer_andere_rollen_gesperrt(client, prod, upn):
    assert client.get("/api/offboarding", headers={P: upn}).status_code == 403
    assert client.put("/api/offboarding/vorlage", json={"tasks": MINI_VORLAGE},
                      headers={P: upn}).status_code == 403


def test_offboarding_ohne_identitaet_ergibt_401(client, prod):
    assert client.get("/api/offboarding").status_code == 401


def test_rollen_addieren_sich(client, prod):
    """One account in HR_USERS and DEPARTMENT_HEAD_USERS gets both."""
    both = {P: "beides@aucom.com"}
    assert client.get("/api/offboarding", headers=both).status_code == 200
    assert client.get("/onboarding/neu", headers=both).status_code == 200
    assert client.get("/api/tickets", headers=both).status_code == 403
    html = client.get("/", headers=both).get_data(as_text=True)
    assert 'href="/onboarding/neu"' in html and 'href="/offboarding"' in html


@pytest.mark.parametrize("upn, sichtbar", [
    ("personal@aucom.com", True), ("beides@aucom.com", True),
    ("team@aucom.com", True), ("admin@aucom.com", True),
    ("leitung@aucom.com", False), ("melder@aucom.com", False)])
def test_startseite_zeigt_offboarding_den_berechtigten(client, prod, upn, sichtbar):
    html = client.get("/", headers={P: upn}).get_data(as_text=True)
    assert ('href="/offboarding"' in html) == sichtbar


def test_offboarding_seite_passt_navigation_an_die_rolle_an(client, prod):
    hr = client.get("/offboarding", headers=HR).get_data(as_text=True)
    assert 'href="/dashboard"' not in hr
    assert 'href="/offboarding/vorlage"' in hr
    team = client.get("/offboarding", headers={P: "team@aucom.com"}).get_data(as_text=True)
    assert 'href="/dashboard"' in team
    assert 'href="/offboarding/vorlage"' not in team


# --- Phase 4: Retention / Archiv ---

def test_onboarding_geloest_am_set_and_cleared(client):
    # Onboarding anlegen (Default-Form) und auf Erledigt/zurueck schalten
    ans = {"vorname": "A", "nachname": "B", "geburtsdatum": "1990-01-01",
           "startdatum": "2026-09-01", "job_titel": "Eng", "abteilung": "Marketing",
           "vorgesetzter": "C", "epicor_ref": "ab", "teams": "T",
           "notebook": ["Sonstiges"], "zubehoer": ["Maus"], "headset": "Nein",
           "arbeitsplatz": "Bestehend", "m365_lizenz": "Exchange Online (Nur Mailing)",
           "sonstige_infos": "-"}
    nid = client.post("/api/onboarding", json={"antworten": ans}).get_json()["id"]
    r = client.patch(f"/api/onboarding/{nid}", json={"status": "Erledigt"})
    assert r.get_json()["geloest_am"]
    r = client.patch(f"/api/onboarding/{nid}", json={"status": "Neu"})
    assert r.get_json()["geloest_am"] is None


def _resolve_offboarding_days_ago(case_id, days):
    old = (datetime.now() - timedelta(days=days)).isoformat()
    with core._data_lock:
        items = db.get_offboardings()
        me = next(o for o in items if o["id"] == case_id)
        for t in me["tasks"]:
            t["erledigt"] = True
        me["status"] = "Erledigt"
        me["geloest_am"] = old
        db.save_offboardings(items)


def test_sweep_moves_old_resolved_offboarding(client):
    old_id = _new_case(client).get_json()["id"]
    _resolve_offboarding_days_ago(old_id, 91)
    fresh_id = _new_case(client).get_json()["id"]  # bleibt Offen

    jobs.run_sweep()

    live_ids = {o["id"] for o in db.get_offboardings()}
    assert old_id not in live_ids
    assert fresh_id in live_ids
    assert any(o["id"] == old_id for o in db.get_archive_offboardings())


# --- Phase 5: Dashboard ---

def test_dashboard_has_offboarding_tile_not_type_counters(client):
    html = client.get("/dashboard").get_data(as_text=True)
    assert 'id="count-offboarding"' in html
    assert 'id="count-onboarding"' in html
    assert 'id="count-fehler"' not in html
    assert 'id="count-aufgabe"' not in html


# --- Phase 6: Langzeitarchiv-Ansicht ---

def test_archive_api_lists_swept_offboarding(client):
    old_id = _new_case(client).get_json()["id"]
    _resolve_offboarding_days_ago(old_id, 91)
    jobs.run_sweep()
    r = client.get("/api/offboarding/archiv")
    assert r.status_code == 200
    assert any(o["id"] == old_id for o in r.get_json())


# --- Falsche JSON-Typen ergeben 400 statt 500 (D9) ---

import pytest


@pytest.mark.parametrize("body", [{"name": 5}, {"name": ["x"]},
                                  {"name": "Max", "austrittsdatum": 5},
                                  {"name": "Max", "notiz": 5}])
def test_offboarding_anlegen_mit_falschem_typ_ergibt_400(client, body):
    assert client.post("/api/offboarding", json=body).status_code == 400


@pytest.mark.parametrize("body", [{"name": 5}, {"austrittsdatum": 5}, {"notiz": 5}])
def test_offboarding_aendern_mit_falschem_typ_ergibt_400(client, body):
    oid = client.post("/api/offboarding", json={"name": "Typ Test"}).get_json()["id"]
    assert client.patch(f"/api/offboarding/{oid}", json=body).status_code == 400


# --- Nur geaenderte Aufgaben speichern (F4) ---

def _tasks(case_id):
    return next(o for o in dev.db.get_offboardings() if o["id"] == case_id)["tasks"]


def test_unveraenderte_aufgaben_bleiben_unberuehrt(client):
    body = _new_case(client).get_json()
    vorher = _tasks(body["id"])
    assert any(t["notiz"] for t in vorher)          # Vorlage bringt Notizen mit
    aenderung = [None] * len(vorher)
    aenderung[0] = {"erledigt": True}
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": aenderung})
    assert r.status_code == 200
    nachher = _tasks(body["id"])
    assert nachher[0]["erledigt"] is True
    assert nachher[0]["notiz"] == vorher[0]["notiz"]  # nicht mitgesendet, bleibt
    assert nachher[1:] == vorher[1:]


def test_zwei_bearbeiter_ueberschreiben_sich_nicht(client):
    """A hakt Aufgabe 0 ab, B (mit aelterem Stand) schreibt eine Notiz an
    Aufgabe 1. Beide Aenderungen muessen stehen bleiben."""
    body = _new_case(client).get_json()
    n = len(_tasks(body["id"]))
    von_a = [{"erledigt": True}] + [None] * (n - 1)
    von_b = [None, {"notiz": "Postfach umgewandelt"}] + [None] * (n - 2)
    assert client.patch(f"/api/offboarding/{body['id']}", json={"tasks": von_a}).status_code == 200
    assert client.patch(f"/api/offboarding/{body['id']}", json={"tasks": von_b}).status_code == 200
    tasks = _tasks(body["id"])
    assert tasks[0]["erledigt"] is True
    assert tasks[1]["notiz"] == "Postfach umgewandelt"


def test_aufgabenliste_falscher_laenge_bleibt_abgelehnt(client):
    body = _new_case(client).get_json()
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": [None]})
    assert r.status_code == 400
