"""Tests fuer das Offboarding-Modul: Persistenz, Kern (Fall + Auto-Status),
Vorlagen-Editor und Retention/Archiv."""
from datetime import datetime, timedelta

import pytest

import auth
import db
import dev
import boarding
import jobs
import core
import notify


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

def _new_case(client, name="Max Muster", austritt="2026-08-01", letzter=""):
    return client.post("/api/offboarding",
                       json={"name": name, "austrittsdatum": austritt,
                             "letzter_arbeitstag": letzter, "notiz": ""})


def _entry(case_id):
    return next(o for o in dev.db.get_offboardings() if o["id"] == case_id)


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
    assert _new_case(client, letzter="24.07.2026").status_code == 400


def test_create_requires_austrittsdatum(client):
    # Fixed after creation, so it cannot be added later.
    assert _new_case(client, austritt="").status_code == 400
    assert client.post("/api/offboarding", json={"name": "Max Muster"}).status_code == 400


def test_letzter_arbeitstag_ist_beim_anlegen_freiwillig(client):
    assert _entry(_new_case(client).get_json()["id"])["letzter_arbeitstag"] == ""
    body = _new_case(client, letzter="2026-07-24").get_json()
    assert _entry(body["id"])["letzter_arbeitstag"] == "2026-07-24"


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


SCHRITTE_VORLAGE = [{"bucket": "Lizenzen", "titel": "Lizenzen entziehen",
                     "arbeitsschritte": "• Acrobat Pro\n• ChatGPT\n\n- Claude", "notiz": ""}]


def test_arbeitsschritte_werden_einzeln_abgehakt(client):
    client.put("/api/offboarding/vorlage", json={"tasks": SCHRITTE_VORLAGE})
    body = _new_case(client).get_json()
    case = f"/api/offboarding/{body['id']}"
    assert _entry(body["id"])["tasks"][0]["schritte"] == [False, False, False]
    r = client.patch(case, json={"tasks": [{"schritte": [True, None, True]}]})
    t0 = r.get_json()["tasks"][0]
    assert t0["schritte"] == [True, False, True]
    assert t0["erledigt"] is False
    assert r.get_json()["status"] == "Offen"
    # letzter Schritt -> Oberpunkt automatisch erledigt
    r = client.patch(case, json={"tasks": [{"schritte": [None, True, None]}]})
    assert r.get_json()["tasks"][0]["erledigt"] is True
    assert r.get_json()["status"] == "Erledigt"
    # ein Schritt zurueck -> Oberpunkt wieder offen
    r = client.patch(case, json={"tasks": [{"schritte": [False, None, None]}]})
    assert r.get_json()["tasks"][0]["erledigt"] is False


def test_oberpunkt_hakt_alle_schritte(client):
    client.put("/api/offboarding/vorlage", json={"tasks": SCHRITTE_VORLAGE})
    body = _new_case(client).get_json()
    case = f"/api/offboarding/{body['id']}"
    r = client.patch(case, json={"tasks": [{"erledigt": True}]})
    assert r.get_json()["tasks"][0]["schritte"] == [True, True, True]
    r = client.patch(case, json={"tasks": [{"erledigt": False}]})
    assert r.get_json()["tasks"][0]["schritte"] == [False, False, False]


def test_schritte_mit_falscher_laenge_ergeben_400(client):
    client.put("/api/offboarding/vorlage", json={"tasks": SCHRITTE_VORLAGE})
    body = _new_case(client).get_json()
    r = client.patch(f"/api/offboarding/{body['id']}",
                     json={"tasks": [{"schritte": [True]}]})
    assert r.status_code == 400


def test_alter_fall_ohne_schritte_leitet_sie_aus_erledigt_ab(client):
    client.put("/api/offboarding/vorlage", json={"tasks": SCHRITTE_VORLAGE})
    body = _new_case(client).get_json()
    items = dev.db.get_offboardings()
    old = next(o for o in items if o["id"] == body["id"])
    del old["tasks"][0]["schritte"]
    old["tasks"][0]["erledigt"] = True
    dev.db.save_offboardings(items)
    r = client.patch(f"/api/offboarding/{body['id']}",
                     json={"tasks": [{"schritte": [False, None, None]}]})
    assert r.get_json()["tasks"][0]["schritte"] == [False, True, True]


def test_austrittsdatum_steht_nach_dem_anlegen_fest(client):
    body = _new_case(client, name="Datum Fest", austritt="2026-08-01").get_json()
    case = f"/api/offboarding/{body['id']}"
    assert client.patch(case, json={"austrittsdatum": "2026-09-15"}).status_code == 400
    assert client.patch(case, json={"austrittsdatum": ""}).status_code == 400
    assert _entry(body["id"])["austrittsdatum"] == "2026-08-01"
    # Sending the unchanged date along is no change.
    assert client.patch(case, json={"austrittsdatum": "2026-08-01"}).status_code == 200


def test_letzter_arbeitstag_laesst_sich_aendern_und_leeren(client):
    body = _new_case(client, name="Datum Korrektur", letzter="2026-07-24").get_json()
    case = f"/api/offboarding/{body['id']}"
    assert client.patch(case, json={"letzter_arbeitstag": "2026-07-17"}).status_code == 200
    entry = _entry(body["id"])
    assert entry["letzter_arbeitstag"] == "2026-07-17"
    assert entry["name"] == "Datum Korrektur" and entry["austrittsdatum"] == "2026-08-01"
    assert client.patch(case, json={"letzter_arbeitstag": ""}).status_code == 200
    assert _entry(body["id"])["letzter_arbeitstag"] == ""


def test_ungueltiger_letzter_arbeitstag_aendert_nichts(client):
    body = _new_case(client, letzter="2026-07-24").get_json()
    r = client.patch(f"/api/offboarding/{body['id']}", json={"letzter_arbeitstag": "17.07.2026"})
    assert r.status_code == 400
    assert _entry(body["id"])["letzter_arbeitstag"] == "2026-07-24"


def _audit_details(case_id):
    return [e["details"] for e in dev.db.get_audit()
            if e.get("ticket_id") == case_id and e["aktion"] == "Offboarding geändert"]


def test_geaenderter_letzter_arbeitstag_steht_im_protokoll(client):
    body = _new_case(client, name="Protokoll Datum").get_json()
    case = f"/api/offboarding/{body['id']}"
    client.patch(case, json={"letzter_arbeitstag": "2026-07-24"})
    client.patch(case, json={"letzter_arbeitstag": "2026-07-17"})
    details = _audit_details(body["id"])
    assert any("letzter Arbeitstag – → 24.07.2026" in d for d in details)
    assert any("letzter Arbeitstag 24.07.2026 → 17.07.2026" in d for d in details)


def test_protokoll_nennt_den_letzten_arbeitstag_nur_bei_aenderung(client):
    body = _new_case(client, name="Protokoll Gleich", letzter="2026-07-24").get_json()
    client.patch(f"/api/offboarding/{body['id']}",
                 json={"letzter_arbeitstag": "2026-07-24", "notiz": "geändert"})
    details = _audit_details(body["id"])
    assert details and not any("Arbeitstag" in d for d in details)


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
    r = client.post("/api/offboarding", headers=HR,
                    json={"name": "Max Muster", "austrittsdatum": "2026-08-01"})
    assert r.status_code == 201, r.get_data(as_text=True)
    case = f"/api/offboarding/{r.get_json()['id']}"
    assert client.patch(case, json={"letzter_arbeitstag": "2026-07-24"},
                        headers=HR).status_code == 200
    assert client.patch(case, json={"letzter_arbeitstag": "2026-07-17"},
                        headers={P: "team@aucom.com"}).status_code == 200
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
    n = len(boarding.get_onboarding_vorlage())
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [{"erledigt": True}] * n})
    assert r.get_json()["geloest_am"]
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [{"erledigt": False}] * n})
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
                                  {"name": "Max", "austrittsdatum": "2026-08-01",
                                   "letzter_arbeitstag": 5},
                                  {"name": "Max", "austrittsdatum": "2026-08-01", "notiz": 5}])
def test_offboarding_anlegen_mit_falschem_typ_ergibt_400(client, body):
    assert client.post("/api/offboarding", json=body).status_code == 400


@pytest.mark.parametrize("body", [{"name": 5}, {"austrittsdatum": 5},
                                  {"letzter_arbeitstag": 5}, {"notiz": 5}])
def test_offboarding_aendern_mit_falschem_typ_ergibt_400(client, body):
    oid = _new_case(client, name="Typ Test").get_json()["id"]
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


# --- Erinnerung vor dem letzten Arbeitstag ---

def _fake_teams(monkeypatch, ok=True):
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(notify, "_post_teams",
                        lambda url, payload: sent.append(payload) or ok)
    return sent


def _in_days(n):
    return (core.berlin_now().date() + timedelta(days=n)).isoformat()


def _de(n):
    return (core.berlin_now().date() + timedelta(days=n)).strftime("%d.%m.%Y")


def _case_due_in(client, days):
    """New case whose last working day is `days` away -> (id, nr). Create it
    BEFORE the Teams mock: the card for the new case must not count."""
    body = _new_case(client, name="Erika Erinnerung", letzter=_in_days(days)).get_json()
    return body["id"], body["nr"]


def _card(payload):
    return payload["attachments"][0]["content"]


def _reminders(sent, nr):
    """Titles of the reminder cards for one case; the test database is shared."""
    titles = [_card(p)["body"][0]["text"] for p in sent]
    return [t for t in titles if t.startswith(f"Offboarding #{nr}:")]


def test_erinnerung_eine_woche_vor_dem_letzten_arbeitstag(client, monkeypatch):
    _, nr = _case_due_in(client, 7)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == [f"Offboarding #{nr}: letzter Arbeitstag am {_de(7)} (in 7 Tagen)"]
    jobs.notify_offboarding_last_day()          # second run: nothing new
    assert len(_reminders(sent, nr)) == 1


def test_erinnerung_einen_tag_vor_dem_letzten_arbeitstag(client, monkeypatch):
    _, nr = _case_due_in(client, 1)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == [f"Offboarding #{nr}: letzter Arbeitstag am {_de(1)} (morgen)"]


def test_nach_der_wochen_erinnerung_folgt_die_tages_erinnerung(client, monkeypatch):
    case_id, nr = _case_due_in(client, 1)
    with core._data_lock:
        items = db.get_offboardings()
        next(o for o in items if o["id"] == case_id)["erinnert"] = {"woche": _in_days(1)}
        db.save_offboardings(items)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == [f"Offboarding #{nr}: letzter Arbeitstag am {_de(1)} (morgen)"]
    assert _entry(case_id)["erinnert"] == {"woche": _in_days(1), "tag": _in_days(1)}


@pytest.mark.parametrize("days", [8, -1])
def test_keine_erinnerung_ausserhalb_der_fristen(client, monkeypatch, days):
    _, nr = _case_due_in(client, days)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == []


def test_verpasste_erinnerung_wird_nachgeholt(client, monkeypatch):
    """The job runs on the first request of a day. A day without a request
    (weekend) must not swallow the reminder."""
    _, nr = _case_due_in(client, 5)
    _, nr_heute = _case_due_in(client, 0)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == [f"Offboarding #{nr}: letzter Arbeitstag am {_de(5)} (in 5 Tagen)"]
    assert _reminders(sent, nr_heute) == [f"Offboarding #{nr_heute}: letzter Arbeitstag am {_de(0)} (heute)"]


def test_fall_ohne_letzten_arbeitstag_bekommt_keine_erinnerung(client, monkeypatch):
    nr = _new_case(client).get_json()["nr"]
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == []


def test_erledigter_fall_bekommt_keine_erinnerung(client, monkeypatch):
    case_id, nr = _case_due_in(client, 7)
    _resolve_offboarding_days_ago(case_id, 0)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == []


def test_geaenderter_letzter_arbeitstag_erinnert_neu(client, monkeypatch):
    case_id, nr = _case_due_in(client, 7)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    client.patch(f"/api/offboarding/{case_id}", json={"letzter_arbeitstag": _in_days(6)})
    jobs.notify_offboarding_last_day()
    assert _reminders(sent, nr) == [f"Offboarding #{nr}: letzter Arbeitstag am {_de(7)} (in 7 Tagen)",
                                    f"Offboarding #{nr}: letzter Arbeitstag am {_de(6)} (in 6 Tagen)"]


def test_fehlgeschlagene_offboarding_erinnerung_wird_wiederholt(client, monkeypatch):
    case_id, nr = _case_due_in(client, 7)
    _fake_teams(monkeypatch, ok=False)
    jobs.notify_offboarding_last_day()
    assert "erinnert" not in _entry(case_id)
    sent = _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    assert len(_reminders(sent, nr)) == 1


def test_erinnerung_erwaehnt_team_und_admins(client, monkeypatch):
    _, nr = _case_due_in(client, 7)
    sent = _fake_teams(monkeypatch)
    monkeypatch.setattr(auth, "ASSIGNEES", ["Alex Beispiel", "Moritz Fleuter"])
    monkeypatch.setattr(auth, "ASSIGNEE_UPN_BY_NAME",
                        {"alex beispiel": "alex.beispiel@aucom.com",
                         "moritz fleuter": "moritz.fleuter@aucom.com"})
    jobs.notify_offboarding_last_day("http://support.test/")
    card = next(_card(p) for p in sent
                if _card(p)["body"][0]["text"].startswith(f"Offboarding #{nr}:"))
    assert {e["mentioned"]["id"] for e in card["msteams"]["entities"]} == {
        "alex.beispiel@aucom.com", "moritz.fleuter@aucom.com"}
    facts = next(b for b in card["body"] if b["type"] == "FactSet")["facts"]
    assert {"title": "Person", "value": "Erika Erinnerung"} in facts
    assert {"title": "Letzter Arbeitstag",
            "value": (core.berlin_now().date() + timedelta(days=7)).strftime("%d.%m.%Y")} in facts
    assert {"title": "Austritt", "value": "01.08.2026"} in facts
    assert card["actions"][0]["url"] == "http://support.test/offboarding"


def test_ohne_webhook_keine_offboarding_erinnerung(client, monkeypatch):
    case_id, _ = _case_due_in(client, 7)
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "")
    assert jobs.notify_offboarding_last_day() == []
    assert "erinnert" not in _entry(case_id)


def test_erinnerung_steht_im_protokoll(client, monkeypatch):
    _, nr = _case_due_in(client, 7)
    _fake_teams(monkeypatch)
    jobs.notify_offboarding_last_day()
    newest = client.get("/api/audit",
                        query_string={"aktion": "Offboarding-Erinnerung"}).get_json()[0]
    assert f"#{nr}" in newest["details"] and newest["benutzer"] == "System"


def test_tagesjob_schickt_die_offboarding_erinnerung(monkeypatch):
    calls = []
    monkeypatch.setattr(jobs, "notify_offboarding_last_day",
                        lambda base_url: calls.append(base_url))
    monkeypatch.setattr(jobs, "run_backup", lambda day: None)
    jobs._run_daily_jobs("http://support.test/", "2000-01-01", ["offboarding"])
    assert calls == ["http://support.test/"]


# --- Nachvollziehbares Protokoll (B05) ---

def test_protokoll_nennt_haken_und_bearbeiter_ohne_notiztext(client, monkeypatch):
    monkeypatch.setattr(dev.notify, "notify_boarding_assigned", lambda *a, **k: None)
    body = _new_case(client, name="Protokoll Haken").get_json()
    case = f"/api/offboarding/{body['id']}"
    entry = next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])
    n = len(entry["tasks"])
    tasks = [None] * n
    tasks[1] = {"erledigt": True}                                 # ganze Aufgabe
    tasks[2] = {"schritte": [True, None], "notiz": "Passwort ist geheim123"}
    client.patch(case, json={"tasks": tasks, "bearbeiter": "Moritz"})
    details = _audit_details(body["id"])[-1]
    assert f"„{entry['tasks'][1]['titel']}“ erledigt" in details
    assert "„Postfach umwandeln“ erledigt" in details
    assert f"Notiz an „{entry['tasks'][2]['titel']}“ geändert" in details
    assert "Bearbeiter: Moritz" in details and "Status: In Bearbeitung" in details
    assert "geheim123" not in details


def test_ohne_aenderung_kein_protokolleintrag(client):
    body = _new_case(client, name="Protokoll Nichts").get_json()
    vorher = len(_audit_details(body["id"]))
    n = len(body.get("tasks") or next(o for o in dev.db.get_offboardings() if o["id"] == body["id"])["tasks"])
    r = client.patch(f"/api/offboarding/{body['id']}", json={"tasks": [None] * n})
    assert r.status_code == 200
    assert len(_audit_details(body["id"])) == vorher
