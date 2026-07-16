"""Tests fuer das Onboarding-Modul, Phase 1: Formulardefinition (Default-Seed
aus dem fruehereren MS-Form) und Einreichung ueber POST /api/onboarding
inklusive konditionaler Pflichtfelder."""
import dev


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
    form = dev.get_onboarding_form()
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


def test_status_change(client):
    nid = _post(client, _valid_answers()).get_json()["id"]
    r = client.patch(f"/api/onboarding/{nid}", json={"status": "Erledigt"})
    assert r.status_code == 200
    assert r.get_json()["status"] == "Erledigt"


def test_status_invalid_rejected(client):
    nid = _post(client, _valid_answers()).get_json()["id"]
    assert client.patch(f"/api/onboarding/{nid}", json={"status": "Quatsch"}).status_code == 400


def test_patch_unknown_404(client):
    assert client.patch("/api/onboarding/nope", json={"status": "Neu"}).status_code == 404
