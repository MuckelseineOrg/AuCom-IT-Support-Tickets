"""Tests fuer das Onboarding-Modul, Phase 1: Formulardefinition (Default-Seed
aus dem fruehereren MS-Form) und Einreichung ueber POST /api/onboarding
inklusive konditionaler Pflichtfelder."""
import pytest

import dev
import boarding


@pytest.fixture(autouse=True)
def _reset_onboarding_form():
    """Formulardefinition vor jedem Test auf den Default zuruecksetzen
    (kv wird von den Editor-Tests geaendert und liegt in der geteilten Test-DB)."""
    dev.db.set_kv("onboarding_form", None)
    yield
    dev.db.set_kv("onboarding_form", None)


def _valid_answers(**overrides):
    a = {
        "vorname": "Max", "nachname": "Muster", "geburtsdatum": "1990-01-01",
        "startdatum": "2026-09-01", "job_titel": "Engineer",
        "abteilung": "Marketing", "vorgesetzter": "Chef",
        "epicor_ref": "mmuster", "teams": "Team A",
        "notebook": ["Normales office Notebook"], "zubehoer": ["Maus"],
        "headset": "Nein", "arbeitsplatz": "Bestehend",
        "m365_lizenz": "Exchange Online (Nur Mailing)",
        "sonstige_infos": "-",
    }
    a.update(overrides)
    return a


def _post(client, answers):
    return client.post("/api/onboarding", json={"antworten": answers})


def test_form_seeded_with_defaults():
    form = boarding.get_onboarding_form()
    ids = [f["id"] for f in form]
    assert "vorname" in ids and "headset_typ" in ids
    assert not any("vpn" in f["id"].lower() for f in form)  # Feld 16 raus


def test_submit_valid(client):
    r = _post(client, _valid_answers())
    assert r.status_code == 201, r.get_data(as_text=True)
    body = r.get_json()
    assert body["ok"] and body["nr"] >= 1
    entry = next(o for o in dev.db.get_onboardings() if o["id"] == body["id"])
    assert entry["status"] == "Neu"
    assert entry["antworten"]["vorname"] == "Max"
    assert "eingereicht_von" in entry


def test_submit_missing_required(client):
    a = _valid_answers()
    del a["vorname"]
    assert _post(client, a).status_code == 400


def test_conditional_field_skipped_when_condition_unmet(client):
    assert _post(client, _valid_answers(headset="Nein")).status_code == 201


def test_conditional_field_required_when_condition_met(client):
    assert _post(client, _valid_answers(headset="Ja")).status_code == 400


def test_conditional_field_accepted_when_provided(client):
    assert _post(client, _valid_answers(
        headset="Ja", headset_typ="In Ear - Kabellos")).status_code == 201


def test_invalid_choice_rejected(client):
    assert _post(client, _valid_answers(abteilung="Quatsch")).status_code == 400


def test_invalid_date_rejected(client):
    assert _post(client, _valid_answers(startdatum="2026-99-99")).status_code == 400


def test_mehrfachauswahl_must_be_list(client):
    assert _post(client, _valid_answers(zubehoer="Maus")).status_code == 400


# --- Phase 2: Uebersicht + Status ---

def test_list_returns_submissions(client):
    _post(client, _valid_answers(vorname="Lisa"))
    r = client.get("/api/onboarding")
    assert r.status_code == 200
    assert any(o["antworten"]["vorname"] == "Lisa" for o in r.get_json())


def test_patch_unknown_404(client):
    assert client.patch("/api/onboarding/nope", json={"tasks": []}).status_code == 404


# --- Checkliste zum Abarbeiten, wie beim Offboarding ---

MINI_VORLAGE = [
    {"bucket": "Benutzer Zugänge", "titel": "Konto anlegen",
     "arbeitsschritte": "• Entra\n• Epicor", "notiz": "Ref. laut Formular"},
    {"bucket": "", "titel": "Übergabe", "arbeitsschritte": "", "notiz": ""},
]


def _with_vorlage(client):
    assert client.put("/api/onboarding/vorlage", json={"tasks": MINI_VORLAGE}).status_code == 200
    return _post(client, _valid_answers()).get_json()["id"]


def _entry(client, nid):
    return next(o for o in client.get("/api/onboarding").get_json() if o["id"] == nid)


def test_neues_onboarding_bekommt_aufgaben_aus_der_vorlage(client):
    o = _entry(client, _with_vorlage(client))
    assert [t["titel"] for t in o["tasks"]] == ["Konto anlegen", "Übergabe"]
    assert o["tasks"][0]["schritte"] == [False, False]
    assert o["tasks"][0]["notiz"] == "Ref. laut Formular"
    assert o["status"] == "Neu"


def test_status_ergibt_sich_aus_den_haken(client):
    nid = _with_vorlage(client)
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [{"schritte": [True, None]}, None]})
    assert r.status_code == 200
    assert r.get_json()["status"] == "Neu"  # no task fully done yet
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [{"schritte": [None, True]}, None]})
    assert r.get_json()["tasks"][0]["erledigt"] is True
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [None, {"erledigt": True}]})
    assert r.get_json()["status"] == "Erledigt"
    assert r.get_json()["geloest_am"]
    r = client.patch(f"/api/onboarding/{nid}", json={"tasks": [None, {"erledigt": False}]})
    assert r.get_json()["status"] == "In Bearbeitung"
    assert r.get_json()["geloest_am"] is None


def test_status_laesst_sich_nicht_mehr_direkt_setzen(client):
    nid = _with_vorlage(client)
    assert client.patch(f"/api/onboarding/{nid}", json={"status": "Erledigt"}).status_code == 400
    assert _entry(client, nid)["status"] == "Neu"


def test_notiz_und_haken_landen_im_protokoll(client):
    nid = _with_vorlage(client)
    client.patch(f"/api/onboarding/{nid}",
                 json={"tasks": [{"schritte": [True, None], "notiz": "geheim"}, None]})
    details = [e["details"] for e in dev.db.get_audit()
               if e.get("ticket_id") == nid and e["aktion"] == "Onboarding geändert"]
    assert details and "„Konto anlegen“: „Entra“ erledigt" in details[-1]
    assert "Notiz an „Konto anlegen“ geändert" in details[-1]
    assert "geheim" not in details[-1]


def test_unpassende_aufgabenliste_400(client):
    nid = _with_vorlage(client)
    assert client.patch(f"/api/onboarding/{nid}", json={"tasks": [None]}).status_code == 400
    assert client.patch(f"/api/onboarding/{nid}",
                        json={"tasks": [{"schritte": [True]}, None]}).status_code == 400


def test_onboarding_vorlage_nur_fuer_admins(client, prod_mode):
    prod_mode(admins=["admin@aucom.com"], team=["team@aucom.com"])
    P = "X-MS-CLIENT-PRINCIPAL-NAME"
    assert client.get("/api/onboarding/vorlage", headers={P: "admin@aucom.com"}).status_code == 200
    assert client.put("/api/onboarding/vorlage", json={"tasks": MINI_VORLAGE},
                      headers={P: "team@aucom.com"}).status_code == 403
    assert client.get("/onboarding/vorlage", headers={P: "team@aucom.com"}).status_code == 302


def test_vorlage_ungueltig_400(client):
    assert client.put("/api/onboarding/vorlage", json={"tasks": []}).status_code == 400
    assert client.put("/api/onboarding/vorlage",
                      json={"tasks": [{"titel": ""}]}).status_code == 400


def test_bestehende_onboardings_bekommen_aufgaben(client):
    client.put("/api/onboarding/vorlage", json={"tasks": MINI_VORLAGE})
    with dev.core._data_lock:
        items = dev.db.get_onboardings()
        items += [{"id": "alt-offen", "nr": 901, "status": "In Bearbeitung", "antworten": {}},
                  {"id": "alt-fertig", "nr": 902, "status": "Erledigt", "antworten": {},
                   "geloest_am": "2026-12-01T08:00:00+00:00"}]
        dev.db.save_onboardings(items)
    assert boarding.migrate_onboarding_tasks() == 2
    offen, fertig = _entry(client, "alt-offen"), _entry(client, "alt-fertig")
    assert offen["status"] == "In Bearbeitung"  # kept until the first tick
    assert not any(t["erledigt"] for t in offen["tasks"])
    assert fertig["status"] == "Erledigt"
    assert all(t["erledigt"] for t in fertig["tasks"])
    assert fertig["tasks"][0]["schritte"] == [True, True]
    assert boarding.migrate_onboarding_tasks() == 0  # second run changes nothing


# --- Phase 3: Admin-Form-Editor ---

MINI_FORM = [{"id": "name", "label": "Name", "typ": "text", "pflicht": True,
              "hinweis": "", "optionen": [], "bedingung": None}]


def _bad(client, felder):
    return client.put("/api/onboarding/form", json={"felder": felder}).status_code


def test_form_get(client):
    r = client.get("/api/onboarding/form")
    assert r.status_code == 200
    assert any(f["id"] == "vorname" for f in r.get_json())


def test_save_valid_form(client):
    r = client.put("/api/onboarding/form", json={"felder": MINI_FORM})
    assert r.status_code == 200
    assert boarding.get_onboarding_form()[0]["id"] == "name"


def test_saved_form_drives_submission(client):
    client.put("/api/onboarding/form", json={"felder": MINI_FORM})
    assert client.post("/api/onboarding", json={"antworten": {"name": "Max"}}).status_code == 201
    assert client.post("/api/onboarding", json={"antworten": {}}).status_code == 400


def test_save_invalid_type(client):
    assert _bad(client, [{"id": "x", "label": "X", "typ": "zauber",
                          "pflicht": True, "optionen": [], "bedingung": None}]) == 400


def test_save_choice_without_options(client):
    assert _bad(client, [{"id": "x", "label": "X", "typ": "einfachauswahl",
                          "pflicht": True, "optionen": [], "bedingung": None}]) == 400


def test_save_duplicate_id(client):
    assert _bad(client, [
        {"id": "x", "label": "A", "typ": "text", "pflicht": True, "optionen": [], "bedingung": None},
        {"id": "x", "label": "B", "typ": "text", "pflicht": True, "optionen": [], "bedingung": None},
    ]) == 400


def test_save_bad_condition(client):
    assert _bad(client, [{"id": "x", "label": "X", "typ": "text", "pflicht": True,
                          "optionen": [], "bedingung": {"feld": "gibtsnicht", "wert": "Ja"}}]) == 400


def test_save_empty_form_rejected(client):
    assert _bad(client, []) == 400


# --- Rollen-Gating: Einreichen nur Abteilungsleiter/Team/Admin ---

PRINCIPAL = "X-MS-CLIENT-PRINCIPAL-NAME"
DEPT_UPN = "dept.head@aucom.com"
TEAM_UPN = "team.member@aucom.com"
REG_UPN = "random.user@aucom.com"


@pytest.fixture()
def prod(prod_mode):
    prod_mode(team=[TEAM_UPN], heads=[DEPT_UPN])


def test_department_head_may_submit(client, prod):
    r = client.post("/api/onboarding", json={"antworten": _valid_answers()},
                    headers={PRINCIPAL: DEPT_UPN})
    assert r.status_code == 201, r.get_data(as_text=True)


def test_team_may_submit(client, prod):
    r = client.post("/api/onboarding", json={"antworten": _valid_answers()},
                    headers={PRINCIPAL: TEAM_UPN})
    assert r.status_code == 201


def test_regular_user_may_not_submit(client, prod):
    r = client.post("/api/onboarding", json={"antworten": _valid_answers()},
                    headers={PRINCIPAL: REG_UPN})
    assert r.status_code == 403


# --- Eingaben begrenzen (D9) ---

def test_mehrfachauswahl_lehnt_doppelte_werte_ab(client):
    form = boarding.get_onboarding_form()
    feld = next(f for f in form if f["typ"] == "mehrfachauswahl")
    antworten = {feld["id"]: [feld["optionen"][0]] * 3}
    fehler = boarding.validate_onboarding_answers([feld], antworten)
    assert fehler and "Auswahl" in fehler


def test_feld_id_mit_zeilenumbruch_wird_abgelehnt():
    feld = {"id": "abc\n", "label": "X", "typ": "text", "pflicht": False}
    assert boarding.validate_form_definition([feld]) is not None


# --- Feldliste je Einreichung (F5) ---

def test_einreichung_speichert_ihre_felder(client):
    """Nach einer Formularaenderung bleibt eine alte Einreichung vollstaendig
    lesbar: sie bringt Bezeichnung und Typ ihrer Felder selbst mit."""
    eingereicht = _post(client, _valid_answers(job_titel="Schweisser")).get_json()
    client.put("/api/onboarding/form", json={"felder": MINI_FORM})  # job_titel ist weg

    eintrag = next(o for o in client.get("/api/onboarding").get_json()
                   if o["id"] == eingereicht["id"])
    assert eintrag["antworten"]["job_titel"] == "Schweisser"
    felder = {f["id"]: f for f in eintrag["felder"]}
    assert felder["job_titel"]["label"]
    assert felder["startdatum"]["typ"] == "datum"
    assert set(eintrag["antworten"]) <= set(felder)


# --- Bedingungen einheitlich (R20) ---

def _feld(fid, typ="text", optionen=None, bedingung=None, pflicht=True):
    return {"id": fid, "label": fid, "typ": typ, "pflicht": pflicht,
            "optionen": optionen or [], "bedingung": bedingung}


def test_editor_lehnt_zyklische_bedingungen_ab(client):
    felder = [_feld("a", bedingung={"feld": "b", "wert": "x"}),
              _feld("b", bedingung={"feld": "a", "wert": "y"})]
    r = client.put("/api/onboarding/form", json={"felder": felder})
    assert r.status_code == 400 and "Kreis" in r.get_json()["error"]


def test_bedingung_an_mehrfachauswahl(client):
    """Ein Feld hinter einer Mehrfachauswahl gilt, sobald der Wert angehakt ist."""
    felder = [_feld("zubehoer", "mehrfachauswahl", ["Maus", "Sonstiges"]),
              _feld("was", bedingung={"feld": "zubehoer", "wert": "Sonstiges"})]
    assert client.put("/api/onboarding/form", json={"felder": felder}).status_code == 200
    r = _post(client, {"zubehoer": ["Maus", "Sonstiges"]})
    assert r.status_code == 400 and "was" in r.get_json()["error"]   # Pflicht, sichtbar
    r = _post(client, {"zubehoer": ["Maus", "Sonstiges"], "was": "Dockingstation"})
    assert r.status_code == 201
    entry = next(o for o in dev.db.get_onboardings() if o["id"] == r.get_json()["id"])
    assert entry["antworten"]["was"] == "Dockingstation"
    assert _post(client, {"zubehoer": ["Maus"]}).status_code == 201  # verborgen


def test_feld_hinter_verborgenem_ausloeser_gilt_nicht(client):
    felder = [_feld("headset", "einfachauswahl", ["Ja", "Nein"]),
              _feld("typ", "einfachauswahl", ["Kabel", "Funk"],
                    bedingung={"feld": "headset", "wert": "Ja"}),
              _feld("akku", bedingung={"feld": "typ", "wert": "Funk"})]
    assert client.put("/api/onboarding/form", json={"felder": felder}).status_code == 200
    # "typ" ist verborgen (Headset Nein): sein mitgeschickter Wert zieht "akku" nicht nach
    r = _post(client, {"headset": "Nein", "typ": "Funk"})
    assert r.status_code == 201
    entry = next(o for o in dev.db.get_onboardings() if o["id"] == r.get_json()["id"])
    assert entry["antworten"] == {"headset": "Nein"}


# --- Erinnerung vor dem Startdatum (30, 14 und 7 Tage vorher) ---

def _start_in(client, days):
    """New onboarding whose start date is `days` away -> nr. Create it
    BEFORE the Teams mock: the card for the new case must not count."""
    from datetime import timedelta
    start = (dev.core.berlin_now().date() + timedelta(days=days)).isoformat()
    r = _post(client, _valid_answers(vorname="Olga", nachname=f"Start{days}", startdatum=start))
    assert r.status_code == 201
    return r.get_json()


def _onboarding_reminders(monkeypatch, nr, runs=1):
    import jobs
    import notify
    sent = []
    monkeypatch.setattr(notify, "TEAMS_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(notify, "_post_teams", lambda url, payload: sent.append(payload) or True)
    for _ in range(runs):
        jobs.notify_onboarding_start()
    titles = [p["attachments"][0]["content"]["body"][0]["text"] for p in sent]
    return [t for t in titles if t.startswith(f"Onboarding #{nr}:")]


def _de(days):
    from datetime import timedelta
    return (dev.core.berlin_now().date() + timedelta(days=days)).strftime("%d.%m.%Y")


@pytest.mark.parametrize("days, when", [
    (30, "in 30 Tagen"), (20, "in 20 Tagen"), (14, "in 14 Tagen"),
    (7, "in 7 Tagen"), (1, "morgen"), (0, "heute")])
def test_onboarding_erinnerung_im_zeitfenster_einmal(client, monkeypatch, days, when):
    nr = _start_in(client, days)["nr"]
    assert _onboarding_reminders(monkeypatch, nr, runs=2) == [
        f"Onboarding #{nr}: Start am {_de(days)} ({when})"]


@pytest.mark.parametrize("days", [31, -1])
def test_onboarding_keine_erinnerung_ausserhalb_der_fristen(client, monkeypatch, days):
    nr = _start_in(client, days)["nr"]
    assert _onboarding_reminders(monkeypatch, nr) == []


def test_onboarding_naechstes_zeitfenster_erinnert_erneut(client, monkeypatch):
    body = _start_in(client, 7)
    with dev.core._data_lock:
        items = dev.db.get_onboardings()
        o = next(x for x in items if x["id"] == body["id"])
        o["erinnert"] = {"30": o["antworten"]["startdatum"], "14": o["antworten"]["startdatum"]}
        dev.db.save_onboardings(items)
    assert _onboarding_reminders(monkeypatch, body["nr"]) == [
        f"Onboarding #{body['nr']}: Start am {_de(7)} (in 7 Tagen)"]
    o = next(x for x in dev.db.get_onboardings() if x["id"] == body["id"])
    assert set(o["erinnert"]) == {"30", "14", "7"}


def test_erledigtes_onboarding_bekommt_keine_erinnerung(client, monkeypatch):
    body = _start_in(client, 7)
    with dev.core._data_lock:
        items = dev.db.get_onboardings()
        next(x for x in items if x["id"] == body["id"])["status"] = "Erledigt"
        dev.db.save_onboardings(items)
    assert _onboarding_reminders(monkeypatch, body["nr"]) == []
